import json
import logging
import os
import re
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import DEFAULT_MODEL, GEMINI_MODEL, CORS_ORIGINS, ALLOWED_ORIGINS, ALLOWED_ORIGIN_REGEX
from .auth import issue_ws_token, verify_and_consume_ws_token, is_allowed_origin
from .code_runner import PythonCodeRunner
from .problems import HLD_PROBLEMS, LLD_PROBLEMS
from .db import init_db, checkpoint_wal, SessionRepository
from .session_actor import SessionActor, ActorState

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("server")

session_repo = SessionRepository()

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    for actor in list(active_sessions.values()):
        try:
            await actor.terminate()
        except Exception:
            pass
    active_sessions.clear()
    try:
        await checkpoint_wal()
    except Exception as e:
        logger.warning(f"Failed to checkpoint SQLite WAL on shutdown: {e}")

app = FastAPI(title="SD Interview Simulator API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

code_runner = PythonCodeRunner()

# REST Endpoints
@app.get("/api/health")
async def health():
    selected = os.getenv("LLM_PROVIDER", "").lower()
    if selected == "fake" or os.getenv("USE_FAKE_LLM") in ("1", "true"):
        provider, model = "fake", "fake"
    elif selected == "gemini" or (os.getenv("GEMINI_API_KEY") and selected != "agy"):
        provider, model = "gemini", GEMINI_MODEL
    else:
        provider, model = "agy", DEFAULT_MODEL
    return {
        "status": "ok",
        "provider": provider,
        "model": model,
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
    }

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

@app.get("/api/sessions")
async def list_sessions_endpoint(limit: int = 50):
    sessions = await session_repo.list_sessions(limit=limit)
    return {"sessions": [s.to_dict() for s in sessions]}

@app.get("/api/sessions/{session_id}")
async def get_session_endpoint(session_id: str):
    session = await session_repo.get_session(session_id)
    if not session:
        return {"error": "Session not found"}
    turns = await session_repo.get_turns(session_id)
    evaluation = await session_repo.get_evaluation(session_id)
    return {
        "session": session.to_dict(),
        "turns": [t.to_dict() for t in turns],
        "evaluation": evaluation
    }

@app.get("/api/sessions/{session_id}/report")
async def get_session_report_endpoint(session_id: str):
    evaluation = await session_repo.get_evaluation(session_id)
    if not evaluation:
        return {"error": "Evaluation report not found"}
    return evaluation

@app.post("/api/auth/ws-token")
async def get_ws_token_endpoint():
    token = issue_ws_token()
    return {"token": token}


class TtsRequest(BaseModel):
    text: str
    voice: str = "en-US-AndrewNeural"


@app.post("/api/tts")
async def synthesize_tts_endpoint(req: TtsRequest):
    """
    Synthesizes interviewer speech to MP3 audio via edge-tts so audio playback
    works reliably across Brave, Firefox, Chrome, and Linux without OS voice dependencies.
    """
    clean_text = re.sub(r"[*_#`\[\]()]", " ", req.text or "")
    clean_text = re.sub(r"https?://\S+", "link", clean_text)
    clean_text = re.sub(r"\s+", " ", clean_text).strip()
    if not clean_text:
        return Response(status_code=204)

    try:
        import edge_tts
        communicate = edge_tts.Communicate(clean_text, voice=req.voice, rate="+5%")
        audio_chunks = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                audio_chunks.append(chunk["data"])
        audio_bytes = b"".join(audio_chunks)
        if not audio_bytes:
            return Response(status_code=503)
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as e:
        logger.warning(f"TTS synthesis failed: {e}")
        return Response(status_code=503)

# Active interview actors keyed by session_id
active_sessions: Dict[str, SessionActor] = {}

# WebSocket Endpoint
@app.websocket("/ws/interview")
async def interview_websocket(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if origin and not is_allowed_origin(origin, ALLOWED_ORIGINS, ALLOWED_ORIGIN_REGEX):
        logger.warning(f"Rejected WebSocket connection from unauthorized origin: {origin}")
        await websocket.close(code=1008, reason="Origin not allowed")
        return

    token = websocket.query_params.get("token")
    if not verify_and_consume_ws_token(token):
        logger.warning("Rejected WebSocket connection: missing or invalid auth token")
        await websocket.close(code=1008, reason="Invalid or missing authentication token")
        return

    await websocket.accept()
    actor: Optional[SessionActor] = None

    try:
        while True:
            raw_message = await websocket.receive_text()
            data = json.loads(raw_message)

            if actor is None:
                # Resolve or create actor
                session_id = data.get("session_id") or websocket.query_params.get("session_id")
                if session_id and session_id in active_sessions:
                    actor = active_sessions[session_id]
                    if actor._loop_task is None or actor._loop_task.done():
                        actor.start()
                else:
                    session_id = session_id or str(uuid.uuid4())
                    track = data.get("track", "hld")
                    problem_id = data.get("problem_id", "")
                    difficulty = data.get("difficulty", "senior")

                    restored_session = None
                    restored_turns = []
                    if data.get("action") == "client_resume":
                        try:
                            restored_session = await session_repo.get_session(session_id)
                            if restored_session:
                                track = restored_session.track
                                problem_id = restored_session.problem_id
                                difficulty = restored_session.difficulty
                                restored_turns = await session_repo.get_turns(session_id)
                        except Exception as e:
                            logger.warning(f"Failed to rehydrate session {session_id}: {e}")

                    actor = SessionActor(
                        session_id=session_id,
                        track=track,
                        problem_id=problem_id,
                        difficulty=difficulty,
                    )
                    if data.get("action") == "client_resume":
                        actor.current_seq = int(data.get("last_seq", 0))
                        actor.state = ActorState.LISTENING
                        for turn in restored_turns:
                            actor.coordinator.add_transcript_entry(
                                turn.role, turn.text, turn.metadata
                            )
                            actor.context_manager.add_turn(turn.role, turn.text)

                    active_sessions[session_id] = actor
                    actor.start()

                actor.attach_websocket(websocket)

            # Delegate client action directly into single-owner actor inbox
            await actor.inbox.put(data)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for actor {actor.session_id if actor else 'unknown'}")
        if actor:
            actor.detach_websocket()
            if actor.state == ActorState.ENDED:
                active_sessions.pop(actor.session_id, None)
                await actor.terminate()
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        if actor:
            actor.detach_websocket()

# Mount frontend dist if built
frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="static")
else:
    @app.get("/")
    async def root():
        return {"service": "sd-interview-backend", "status": "ok", "health": "/api/health"}

