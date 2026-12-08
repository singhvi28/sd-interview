import asyncio
import json
import logging
from typing import Dict, Any, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import DEFAULT_MODEL, CORS_ORIGINS
from .agy_manager import AgySession
from .filler_tracker import FillerWordTracker
from .code_runner import PythonCodeRunner
from .conversation import InterviewCoordinator
from .report_generator import InterviewReportGenerator
from .problems import (
    HLD_PROBLEMS, get_hld_problem, build_hld_interviewer_prompt,
    LLD_PROBLEMS, get_lld_problem, build_lld_interviewer_prompt
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("server")

app = FastAPI(title="SD Interview Simulator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

code_runner = PythonCodeRunner()

# REST Endpoints
@app.get("/api/health")
async def health():
    return {"status": "ok", "model": DEFAULT_MODEL}

@app.get("/api/problems")
async def get_problems():
    return {
        "hld": HLD_PROBLEMS,
        "lld": LLD_PROBLEMS
    }

class RunCodeRequest(BaseModel):
    files: Dict[str, str]
    entry_file: str = "solution.py"

@app.post("/api/run-code")
async def run_code_endpoint(req: RunCodeRequest):
    result = await code_runner.run_code(req.files, req.entry_file)
    return result

class RunTestsRequest(BaseModel):
    files: Dict[str, str]
    test_file: str = "test_solution.py"

@app.post("/api/run-tests")
async def run_tests_endpoint(req: RunTestsRequest):
    result = await code_runner.run_tests(req.files, req.test_file)
    return result

# Active interview session state
class SessionState:
    def __init__(self, track: str, problem: Dict[str, Any], difficulty: str):
        self.track = track
        self.problem = problem
        self.difficulty = difficulty
        self.agy = AgySession(model=DEFAULT_MODEL)
        self.filler_tracker = FillerWordTracker()
        self.coordinator = InterviewCoordinator(self.agy, self.filler_tracker)
        self.report_gen = InterviewReportGenerator(self.agy)
        self.is_running = True

# WebSocket Endpoint
@app.websocket("/ws/interview")
async def interview_websocket(websocket: WebSocket):
    await websocket.accept()
    session: Optional[SessionState] = None

    try:
        while True:
            raw_message = await websocket.receive_text()
            data = json.loads(raw_message)
            action = data.get("action")

            if action == "start":
                track = data.get("track", "hld").lower()
                problem_id = data.get("problem_id", "")
                difficulty = data.get("difficulty", "senior")

                if track == "hld":
                    problem = get_hld_problem(problem_id)
                    initial_prompt = build_hld_interviewer_prompt(problem, difficulty)
                else:
                    problem = get_lld_problem(problem_id)
                    initial_prompt = build_lld_interviewer_prompt(problem, difficulty)

                session = SessionState(track, problem, difficulty)
                await session.agy.start()

                await websocket.send_json({
                    "type": "init",
                    "track": track,
                    "problem": problem,
                    "difficulty": difficulty
                })

                # Request initial greeting from agy
                await websocket.send_json({"type": "interviewer_speech_start"})
                greeting_chunks = []
                async for chunk in session.agy.send_turn(initial_prompt):
                    if chunk.get("type") == "delta":
                        text_delta = chunk.get("text", "")
                        greeting_chunks.append(text_delta)
                        await websocket.send_json({
                            "type": "interviewer_delta",
                            "delta": text_delta
                        })
                    elif chunk.get("type") == "result":
                        full_greeting = "".join(greeting_chunks)
                        session.coordinator.add_transcript_entry("interviewer", full_greeting)
                        await websocket.send_json({
                            "type": "interviewer_speech_end",
                            "full_text": full_greeting
                        })

            elif action == "thinking_mode_toggle":
                if session:
                    enabled = bool(data.get("enabled", False))
                    session.coordinator.is_thinking_mode = enabled
                    await websocket.send_json({
                        "type": "state_update",
                        "is_thinking_mode": enabled
                    })

            elif action == "mute_toggle":
                if session:
                    muted = bool(data.get("enabled", False))
                    session.coordinator.is_muted = muted
                    await websocket.send_json({
                        "type": "state_update",
                        "is_muted": muted
                    })

            elif action == "candidate_speech":
                if not session:
                    continue

                text = data.get("text", "").strip()
                is_final = data.get("is_final", False)
                diagram_summary = data.get("diagram_summary", "")
                code_context = data.get("code_context", "")

                if not text:
                    continue

                # Process filler words on candidate's utterance
                session.filler_tracker.process_utterance(text)
                metrics = session.filler_tracker.get_metrics()
                await websocket.send_json({
                    "type": "filler_update",
                    "metrics": metrics
                })

                if is_final:
                    # Log to transcript
                    entry = session.coordinator.add_transcript_entry("candidate", text)
                    await websocket.send_json({
                        "type": "transcript_entry",
                        "entry": entry
                    })

                    # Intent gatekeeping (Prevents AI from interrupting if thinking or trailing off)
                    if session.coordinator.should_suppress_ai_turn(text):
                        logger.info(f"AI response suppressed (Candidate in thinking mode or trailing off): {text}")
                        continue

                    # Send to agy CLI
                    prompt_to_agy = session.coordinator.format_candidate_prompt_with_context(
                        text,
                        diagram_summary=diagram_summary,
                        code_context=code_context
                    )

                    await websocket.send_json({"type": "interviewer_speech_start"})
                    chunks = []
                    suppressed = False

                    async for chunk in session.agy.send_turn(prompt_to_agy):
                        if chunk.get("type") == "delta":
                            delta = chunk.get("text", "")
                            chunks.append(delta)
                            # If model outputs [NO_RESPONSE] token, suppress output
                            combined = "".join(chunks)
                            if "[NO_RESPONSE]" in combined:
                                suppressed = True
                                break
                            await websocket.send_json({
                                "type": "interviewer_delta",
                                "delta": delta
                            })
                        elif chunk.get("type") == "result":
                            full_response = "".join(chunks).strip()
                            if suppressed or full_response == "[NO_RESPONSE]":
                                logger.info("Model decided [NO_RESPONSE]. Audio output suppressed.")
                                await websocket.send_json({
                                    "type": "interviewer_speech_suppressed"
                                })
                            else:
                                session.coordinator.add_transcript_entry("interviewer", full_response)
                                await websocket.send_json({
                                    "type": "interviewer_speech_end",
                                    "full_text": full_response
                                })

            elif action == "end_interview":
                if not session:
                    continue

                final_diagram = data.get("final_diagram", "")
                final_code = data.get("final_code", "")
                test_results = data.get("test_results", "")

                await websocket.send_json({
                    "type": "report_generating",
                    "message": "Analyzing performance against rubric and generating evaluation report..."
                })

                report_md = await session.report_gen.generate_report(
                    track=session.track,
                    problem=session.problem,
                    difficulty=session.difficulty,
                    transcript=session.coordinator.transcript,
                    filler_metrics=session.filler_tracker.get_metrics(),
                    final_diagram_summary=final_diagram,
                    final_code=final_code,
                    test_results=test_results
                )

                await websocket.send_json({
                    "type": "interview_report",
                    "report_markdown": report_md,
                    "metrics": session.filler_tracker.get_metrics()
                })

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected.")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
    finally:
        if session:
            await session.agy.terminate()

# Mount frontend dist if built
import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="static")

