import asyncio
import collections
import logging
import time
from enum import Enum
from typing import Any, Dict, List, Optional
from fastapi import WebSocket

from .config import DEFAULT_MODEL
from .filler_tracker import FillerWordTracker
from .conversation import InterviewCoordinator
from .report_generator import InterviewReportGenerator
from .providers import get_provider, LLMProvider, RollingContextManager
from .db import SessionRepository, SessionRecord, TurnRecord
from .sentence_chunker import SentenceChunker
from .personas import get_persona, build_persona_prompt, Persona
from .problems import (
    get_hld_problem, build_hld_interviewer_prompt,
    get_lld_problem, build_lld_interviewer_prompt
)

logger = logging.getLogger("session_actor")


class ActorState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    GENERATING = "generating"
    SPEAKING = "speaking"
    ENDED = "ended"


class SessionActor:
    """
    Single-Owner Actor for an interview session.
    Consumes all client actions from an asyncio.Queue, eliminates race conditions,
    maintains a strict state machine, and retains a monotonic sequence ring buffer
    for reconnection resilience (WebSocket Protocol v2).
    """

    def __init__(
        self,
        session_id: str,
        track: str = "hld",
        problem_id: str = "",
        difficulty: str = "senior",
        persona_id: str = "chen",
        model: str = DEFAULT_MODEL,
        llm_provider: Optional[LLMProvider] = None,
        ring_buffer_capacity: int = 100
    ):
        self.session_id = session_id
        self.track = track.lower()
        self.problem_id = problem_id
        self.difficulty = difficulty
        self.persona = get_persona(persona_id)
        self.model = model

        # Problem metadata
        if self.track == "lld":
            self.problem = get_lld_problem(problem_id)
        else:
            self.problem = get_hld_problem(problem_id)

        # Sequence and Ring Buffer
        self.epoch = int(time.time() * 1000)
        self.current_seq = 0
        self.ring_buffer: collections.deque = collections.deque(maxlen=ring_buffer_capacity)

        # State Machine
        self.state = ActorState.IDLE
        self.is_thinking_mode = False
        self.is_muted = False

        # Concurrency & Inbox
        self._inbox: Optional[asyncio.Queue[Dict[str, Any]]] = None
        self._inbox_loop = None
        self.active_ws: Optional[WebSocket] = None
        self._ws_lock: Optional[asyncio.Lock] = None
        self._lock_loop = None
        self._loop_task: Optional[asyncio.Task] = None
        self._current_gen_task: Optional[asyncio.Task] = None
        self._is_terminated = False

        # Domain components & LLM Provider Gateway
        self.provider: LLMProvider = llm_provider or get_provider(model=self.model)
        self.context_manager = RollingContextManager(max_turns=20)
        self.filler_tracker = FillerWordTracker()
        self.coordinator = InterviewCoordinator(self.provider, self.filler_tracker)
        self.report_gen = InterviewReportGenerator(self.provider)
        self.repo = SessionRepository()

    @property
    def inbox(self) -> asyncio.Queue[Dict[str, Any]]:
        curr_loop = None
        try:
            curr_loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

        if self._inbox is None or (curr_loop is not None and self._inbox_loop != curr_loop):
            old_q = self._inbox
            self._inbox = asyncio.Queue()
            self._inbox_loop = curr_loop
            if old_q is not None:
                while not old_q.empty():
                    try:
                        self._inbox.put_nowait(old_q.get_nowait())
                    except Exception:
                        break
        return self._inbox

    @property
    def ws_lock(self) -> asyncio.Lock:
        curr_loop = None
        try:
            curr_loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

        if self._ws_lock is None or (curr_loop is not None and self._lock_loop != curr_loop):
            self._ws_lock = asyncio.Lock()
            self._lock_loop = curr_loop
        return self._ws_lock

    def attach_websocket(self, ws: WebSocket):
        self.active_ws = ws

    def detach_websocket(self):
        self.active_ws = None

    async def send_envelope(self, event_type: str, **payload) -> Dict[str, Any]:
        """
        Constructs and records a monotonic v2 protocol envelope.
        Transmits over active WebSocket if connected.
        """
        self.current_seq += 1
        envelope = {
            "seq": self.current_seq,
            "epoch": self.epoch,
            "session_id": self.session_id,
            "type": event_type,
            **payload
        }
        self.ring_buffer.append(envelope)

        if self.active_ws:
            async with self.ws_lock:
                try:
                    await self.active_ws.send_json(envelope)
                except Exception as e:
                    logger.warning(f"Failed to send envelope {self.current_seq} to ws: {e}")
                    self.active_ws = None

        return envelope

    def get_events_since(self, last_seq: int) -> List[Dict[str, Any]]:
        """Returns all buffered envelopes with seq > last_seq."""
        return [e for e in self.ring_buffer if e["seq"] > last_seq]

    async def replay_missed_events(self, last_seq: int):
        """Replays all missed envelopes to the newly attached WebSocket."""
        missed = self.get_events_since(last_seq)
        if not missed or not self.active_ws:
            return

        async with self.ws_lock:
            for envelope in missed:
                try:
                    await self.active_ws.send_json(envelope)
                except Exception as e:
                    logger.warning(f"Replay interrupted: {e}")
                    self.active_ws = None
                    break

    async def transition_to(self, new_state: ActorState):
        prev_state = self.state
        self.state = new_state
        logger.info(f"Actor [{self.session_id}] transition: {prev_state.value} -> {new_state.value}")
        await self.send_envelope(
            "state_update",
            state=self.state.value,
            previous_state=prev_state.value,
            is_thinking_mode=self.is_thinking_mode,
            is_muted=self.is_muted
        )

    def start(self):
        """Starts background actor loop."""
        if self._loop_task is None or self._loop_task.done():
            self._is_terminated = False
            self._loop_task = asyncio.create_task(self._run_loop())

    async def _run_loop(self):
        logger.info(f"SessionActor [{self.session_id}] loop started.")
        try:
            while not self._is_terminated:
                msg = await self.inbox.get()
                if msg is None:
                    break
                try:
                    await self._handle_message(msg)
                except Exception as e:
                    logger.error(f"Error handling message in actor [{self.session_id}]: {e}", exc_info=True)
                finally:
                    self.inbox.task_done()
        except asyncio.CancelledError:
            logger.info(f"SessionActor [{self.session_id}] loop cancelled.")
        finally:
            self._is_terminated = True

    async def _handle_message(self, data: Dict[str, Any]):
        action = data.get("action")

        if action == "client_resume":
            last_seq = int(data.get("last_seq", 0))
            await self.replay_missed_events(last_seq)
            return

        if action == "client_ack":
            # Can be used for flow control / ring buffer pruning if needed
            return

        if action == "start":
            await self._action_start(data)

        elif action == "thinking_mode_toggle":
            enabled = bool(data.get("enabled", False))
            self.is_thinking_mode = enabled
            self.coordinator.is_thinking_mode = enabled
            if enabled:
                await self._cancel_in_flight_generation(reason="thinking_mode")
            if enabled and self.state in (ActorState.IDLE, ActorState.LISTENING):
                await self.transition_to(ActorState.THINKING)
            elif not enabled and self.state == ActorState.THINKING:
                await self.transition_to(ActorState.LISTENING)
            else:
                await self.send_envelope(
                    "state_update",
                    state=self.state.value,
                    is_thinking_mode=self.is_thinking_mode,
                    is_muted=self.is_muted
                )

        elif action == "mute_toggle":
            enabled = bool(data.get("enabled", False))
            self.is_muted = enabled
            self.coordinator.is_muted = enabled
            await self.send_envelope(
                "state_update",
                state=self.state.value,
                is_thinking_mode=self.is_thinking_mode,
                is_muted=self.is_muted
            )

        elif action == "candidate_speech":
            await self._action_candidate_speech(data)

        elif action == "tts_interrupted":
            spoken_chars = int(data.get("spoken_chars", 0))
            if spoken_chars > 0:
                if self.coordinator.transcript:
                    for entry in reversed(self.coordinator.transcript):
                        if entry.get("role") == "interviewer":
                            if len(entry.get("text", "")) > spoken_chars:
                                entry["text"] = entry["text"][:spoken_chars] + "..."
                                logger.info(f"Interviewer speech truncated to {spoken_chars} chars on barge-in.")
                            break
                if self.context_manager.turns:
                    for turn in reversed(self.context_manager.turns):
                        if turn.get("role") == "interviewer":
                            if len(turn.get("text", "")) > spoken_chars:
                                turn["text"] = turn["text"][:spoken_chars] + "..."
                            break

        elif action == "end_interview":
            await self._cancel_in_flight_generation(reason="end_interview")
            await self._action_end_interview(data)

        elif action == "terminate":
            await self.terminate()

    async def _action_start(self, data: Dict[str, Any]):
        self.track = data.get("track", self.track).lower()
        self.problem_id = data.get("problem_id", self.problem_id)
        self.difficulty = data.get("difficulty", self.difficulty)
        self.persona = get_persona(data.get("persona_id", self.persona.id))

        if self.track == "lld":
            self.problem = get_lld_problem(self.problem_id)
            initial_prompt = build_lld_interviewer_prompt(self.problem, self.difficulty)
        else:
            self.problem = get_hld_problem(self.problem_id)
            initial_prompt = build_hld_interviewer_prompt(self.problem, self.difficulty)

        # Inject persona personality and priorities into initial interviewer prompt
        initial_prompt = build_persona_prompt(self.persona, initial_prompt)

        if self.provider:
            await self.provider.start()

        try:
            await self.repo.create_or_update_session(SessionRecord(
                id=self.session_id,
                track=self.track,
                problem_id=self.problem_id,
                difficulty=self.difficulty,
                status="active"
            ))
        except Exception as e:
            logger.warning(f"Failed to persist session {self.session_id}: {e}")

        await self.send_envelope(
            "init",
            track=self.track,
            problem=self.problem,
            difficulty=self.difficulty
        )

        await self.transition_to(ActorState.GENERATING)
        await self.send_envelope("interviewer_speech_start")

        greeting_chunks = []
        chunker = SentenceChunker()
        sentence_idx = 0

        if self.provider:
            async for chunk in self.provider.send_turn(initial_prompt):
                if chunk.get("type") == "delta":
                    text_delta = chunk.get("text", "")
                    greeting_chunks.append(text_delta)
                    completed_sentences = chunker.add_delta(text_delta)
                    for sent in completed_sentences:
                        sentence_idx += 1
                        await self.send_envelope(
                            "interviewer_sentence",
                            sentence_index=sentence_idx,
                            text=sent
                        )
                    await self.send_envelope("interviewer_delta", delta=text_delta)
                elif chunk.get("type") == "result":
                    flushed = chunker.flush()
                    if flushed:
                        sentence_idx += 1
                        await self.send_envelope(
                            "interviewer_sentence",
                            sentence_index=sentence_idx,
                            text=flushed
                        )
                    full_greeting = "".join(greeting_chunks)
                    entry = self.coordinator.add_transcript_entry("interviewer", full_greeting)
                    self.context_manager.add_turn("interviewer", full_greeting)
                    try:
                        await self.repo.add_turn(TurnRecord(
                            session_id=self.session_id,
                            role="interviewer",
                            text=full_greeting,
                            timestamp=entry["timestamp"]
                        ))
                    except Exception as e:
                        logger.warning(f"Failed to persist turn: {e}")
                    await self.transition_to(ActorState.SPEAKING)
                    await self.send_envelope("interviewer_speech_end", full_text=full_greeting)

        await self.transition_to(ActorState.LISTENING)

    async def _cancel_in_flight_generation(self, reason: str = "barge_in"):
        if self._current_gen_task and not self._current_gen_task.done():
            self._current_gen_task.cancel()
            try:
                await self._current_gen_task
            except asyncio.CancelledError:
                pass
            self._current_gen_task = None
            logger.info(f"In-flight generation cancelled: {reason}")
            await self.send_envelope("interviewer_speech_suppressed", reason=reason)
            if self.state in (ActorState.GENERATING, ActorState.SPEAKING):
                await self.transition_to(ActorState.LISTENING)

    async def wait_current_turn(self):
        """Helper to await completion of current asynchronous generation turn."""
        if self._current_gen_task and not self._current_gen_task.done():
            try:
                await self._current_gen_task
            except asyncio.CancelledError:
                pass

    async def _action_candidate_speech(self, data: Dict[str, Any]):
        if self.is_muted:
            logger.info("Candidate speech ignored because microphone is muted.")
            return

        text = data.get("text", "").strip()
        is_final = data.get("is_final", False)
        diagram_summary = data.get("diagram_summary", "")
        code_context = data.get("code_context", "")
        duration_sec = data.get("duration_sec")

        if not text:
            return

        # Barge-in: cancel in-flight turn if candidate begins speaking
        if self._current_gen_task and not self._current_gen_task.done():
            await self._cancel_in_flight_generation(reason="candidate_barge_in")

        self.filler_tracker.process_utterance(text, duration_sec=duration_sec)
        metrics = self.filler_tracker.get_metrics()
        await self.send_envelope("filler_update", metrics=metrics)

        if not is_final:
            return

        entry = self.coordinator.add_transcript_entry("candidate", text)
        self.context_manager.add_turn("candidate", text)
        try:
            await self.repo.add_turn(TurnRecord(
                session_id=self.session_id,
                role="candidate",
                text=text,
                timestamp=entry["timestamp"]
            ))
            if code_context:
                await self.repo.save_code_snapshot(self.session_id, {"solution.py": code_context})
            if diagram_summary:
                await self.repo.save_diagram_snapshot(self.session_id, elements=[], summary=diagram_summary)
        except Exception as e:
            logger.warning(f"Failed to persist candidate turn: {e}")

        await self.send_envelope("transcript_entry", entry=entry)

        if self.coordinator.should_suppress_ai_turn(text):
            logger.info(f"AI response suppressed for turn: {text}")
            if self.is_thinking_mode:
                if self.state != ActorState.THINKING:
                    await self.transition_to(ActorState.THINKING)
            return

        prompt_to_llm = self.context_manager.assemble_prompt(
            text,
            diagram_summary=diagram_summary,
            code_context=code_context
        )

        self._current_gen_task = asyncio.create_task(
            self._generate_interviewer_turn(prompt_to_llm)
        )

    async def _generate_interviewer_turn(self, prompt_to_llm: str):
        try:
            await self.transition_to(ActorState.GENERATING)
            await self.send_envelope("interviewer_speech_start")

            chunks = []
            suppressed = False
            chunker = SentenceChunker()
            sentence_idx = 0
            buffered_prefix = ""
            prefix_decided = False
            no_resp_tag = "[NO_RESPONSE]"

            if self.provider:
                async for chunk in self.provider.send_turn(prompt_to_llm):
                    if chunk.get("type") == "delta":
                        delta = chunk.get("text", "")
                        chunks.append(delta)

                        if not prefix_decided:
                            buffered_prefix += delta
                            stripped = buffered_prefix.lstrip()
                            if no_resp_tag.startswith(stripped):
                                if stripped == no_resp_tag:
                                    suppressed = True
                                    prefix_decided = True
                                    break
                                continue
                            else:
                                prefix_decided = True
                                if no_resp_tag in buffered_prefix:
                                    suppressed = True
                                    break
                                completed = chunker.add_delta(buffered_prefix)
                                for sent in completed:
                                    sentence_idx += 1
                                    await self.send_envelope(
                                        "interviewer_sentence",
                                        sentence_index=sentence_idx,
                                        text=sent
                                    )
                                await self.send_envelope("interviewer_delta", delta=buffered_prefix)
                                continue

                        combined = "".join(chunks)
                        if no_resp_tag in combined:
                            suppressed = True
                            break
                        completed = chunker.add_delta(delta)
                        for sent in completed:
                            sentence_idx += 1
                            await self.send_envelope(
                                "interviewer_sentence",
                                sentence_index=sentence_idx,
                                text=sent
                            )
                        await self.send_envelope("interviewer_delta", delta=delta)

                    elif chunk.get("type") == "result":
                        if not prefix_decided and buffered_prefix:
                            if buffered_prefix.strip() == no_resp_tag or no_resp_tag in buffered_prefix:
                                suppressed = True
                            else:
                                completed = chunker.add_delta(buffered_prefix)
                                for sent in completed:
                                    sentence_idx += 1
                                    await self.send_envelope(
                                        "interviewer_sentence",
                                        sentence_index=sentence_idx,
                                        text=sent
                                    )
                                await self.send_envelope("interviewer_delta", delta=buffered_prefix)

                        flushed = chunker.flush()
                        if flushed and not suppressed:
                            sentence_idx += 1
                            await self.send_envelope(
                                "interviewer_sentence",
                                sentence_index=sentence_idx,
                                text=flushed
                            )
                        full_response = "".join(chunks).strip()
                        if suppressed or full_response == no_resp_tag:
                            logger.info("Model emitted [NO_RESPONSE]. Audio suppressed.")
                            await self.send_envelope("interviewer_speech_suppressed")
                            await self.transition_to(ActorState.LISTENING)
                        else:
                            entry = self.coordinator.add_transcript_entry("interviewer", full_response)
                            self.context_manager.add_turn("interviewer", full_response)
                            try:
                                await self.repo.add_turn(TurnRecord(
                                    session_id=self.session_id,
                                    role="interviewer",
                                    text=full_response,
                                    timestamp=entry["timestamp"]
                                ))
                            except Exception as e:
                                logger.warning(f"Failed to persist interviewer turn: {e}")
                            await self.transition_to(ActorState.SPEAKING)
                            await self.send_envelope("interviewer_speech_end", full_text=full_response)
                            await self.transition_to(ActorState.LISTENING)

                if suppressed:
                    logger.info("Model emitted [NO_RESPONSE]. Audio suppressed.")
                    await self.send_envelope("interviewer_speech_suppressed")
                    await self.transition_to(ActorState.LISTENING)
            else:
                await self.transition_to(ActorState.LISTENING)
        except asyncio.CancelledError:
            logger.info(f"Generation task cancelled for actor [{self.session_id}]")
            raise
        except Exception as e:
            logger.error(f"Error during interviewer turn generation: {e}", exc_info=True)
            await self.transition_to(ActorState.LISTENING)

    async def _action_end_interview(self, data: Dict[str, Any]):
        await self.transition_to(ActorState.GENERATING)
        final_diagram = data.get("final_diagram", "")
        final_code = data.get("final_code", "")
        test_results = data.get("test_results", "")

        await self.send_envelope(
            "report_generating",
            message="Analyzing performance against rubric and generating evaluation report..."
        )

        report_md = await self.report_gen.generate_report(
            track=self.track,
            problem=self.problem,
            difficulty=self.difficulty,
            transcript=self.coordinator.transcript,
            filler_metrics=self.filler_tracker.get_metrics(),
            final_diagram_summary=final_diagram,
            final_code=final_code,
            test_results=test_results,
            persona_id=self.persona.id
        )

        try:
            await self.repo.save_evaluation(
                session_id=self.session_id,
                report_markdown=report_md,
                metrics=self.filler_tracker.get_metrics()
            )
        except Exception as e:
            logger.warning(f"Failed to persist evaluation: {e}")

        await self.send_envelope(
            "interview_report",
            report_markdown=report_md,
            metrics=self.filler_tracker.get_metrics()
        )
        await self.transition_to(ActorState.ENDED)

    async def terminate(self):
        self._is_terminated = True
        if self._current_gen_task and not self._current_gen_task.done():
            self._current_gen_task.cancel()
            try:
                await self._current_gen_task
            except asyncio.CancelledError:
                pass
            self._current_gen_task = None
        if self.provider:
            await self.provider.terminate()
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        self.detach_websocket()
