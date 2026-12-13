import os
import asyncio
import shutil
import tempfile
import unittest
from unittest.mock import AsyncMock
from app.db import init_db
from app.session_actor import SessionActor, ActorState
from app.providers.fake_provider import FakeProvider


async def _drain_actor(actor: SessionActor, wait_turn: bool = False) -> None:
    await asyncio.wait_for(actor.inbox.join(), timeout=2.0)
    if wait_turn:
        await asyncio.wait_for(actor.wait_current_turn(), timeout=2.0)


class TestSessionActor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_fake = os.environ.get("USE_FAKE_LLM")
        cls._prev_db = os.environ.get("SQLITE_DB_PATH")
        cls._temp_dir = tempfile.mkdtemp(prefix="sd_test_actor_")
        os.environ["USE_FAKE_LLM"] = "1"
        os.environ["SQLITE_DB_PATH"] = os.path.join(cls._temp_dir, "test_actor.db")
        asyncio.run(init_db())

    @classmethod
    def tearDownClass(cls):
        if cls._prev_fake is not None:
            os.environ["USE_FAKE_LLM"] = cls._prev_fake
        else:
            os.environ.pop("USE_FAKE_LLM", None)
        if cls._prev_db is not None:
            os.environ["SQLITE_DB_PATH"] = cls._prev_db
        else:
            os.environ.pop("SQLITE_DB_PATH", None)
        shutil.rmtree(cls._temp_dir, ignore_errors=True)

    def test_state_machine_and_ring_buffer(self):
        async def run_test():
            actor = SessionActor(
                session_id="test_sess_01",
                track="hld",
                problem_id="rate_limiter",
                difficulty="senior",
                ring_buffer_capacity=10
            )

            # Initially idle
            self.assertEqual(actor.state, ActorState.IDLE)
            self.assertEqual(actor.current_seq, 0)
            self.assertEqual(len(actor.ring_buffer), 0)

            # Send manual envelope
            env1 = await actor.send_envelope("ping", foo="bar")
            self.assertEqual(env1["seq"], 1)
            self.assertEqual(env1["type"], "ping")
            self.assertEqual(env1["foo"], "bar")
            self.assertEqual(len(actor.ring_buffer), 1)

            # Transition to LISTENING
            await actor.transition_to(ActorState.LISTENING)
            self.assertEqual(actor.state, ActorState.LISTENING)
            self.assertEqual(actor.current_seq, 2)
            last_env = actor.ring_buffer[-1]
            self.assertEqual(last_env["type"], "state_update")
            self.assertEqual(last_env["state"], "listening")

            # Check replay
            missed = actor.get_events_since(1)
            self.assertEqual(len(missed), 1)
            self.assertEqual(missed[0]["seq"], 2)

            all_events = actor.get_events_since(0)
            self.assertEqual(len(all_events), 2)

            # Test ring buffer overflow with maxlen=10
            for i in range(15):
                await actor.send_envelope("bulk_test", idx=i)

            self.assertEqual(len(actor.ring_buffer), 10)
            self.assertEqual(actor.ring_buffer[0]["idx"], 5)
            self.assertEqual(actor.ring_buffer[-1]["idx"], 14)

            await actor.terminate()

        asyncio.run(run_test())

    def test_actor_inbox_processing(self):
        async def run_test():
            actor = SessionActor(
                session_id="test_sess_02",
                track="hld",
                problem_id="rate_limiter"
            )
            # Mock WebSocket
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            # Enqueue thinking mode toggle
            await actor.inbox.put({"action": "thinking_mode_toggle", "enabled": True})
            await _drain_actor(actor)
            self.assertTrue(actor.is_thinking_mode)

            # Enqueue mute toggle
            await actor.inbox.put({"action": "mute_toggle", "enabled": True})
            await _drain_actor(actor)
            self.assertTrue(actor.is_muted)

            # Enqueue client_resume
            await actor.inbox.put({"action": "client_resume", "last_seq": 0})
            await _drain_actor(actor)

            # Verify websocket calls occurred
            self.assertTrue(mock_ws.send_json.call_count >= 2)

            await actor.terminate()

        asyncio.run(run_test())

    def test_candidate_speech_suppression_in_thinking_mode(self):
        async def run_test():
            actor = SessionActor(
                session_id="test_sess_03",
                track="hld",
                problem_id="rate_limiter"
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            # Turn on thinking mode
            await actor.inbox.put({"action": "thinking_mode_toggle", "enabled": True})
            await _drain_actor(actor)
            self.assertEqual(actor.state, ActorState.THINKING)

            # Candidate speaks while thinking mode is on
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "Hmm, maybe we can use Redis sorted sets...",
                "is_final": True
            })
            await _drain_actor(actor)

            # Actor state should remain in THINKING (suppressed from calling AI)
            self.assertEqual(actor.state, ActorState.THINKING)
            self.assertEqual(len(actor.coordinator.transcript), 1)

            # Turn off thinking mode
            await actor.inbox.put({"action": "thinking_mode_toggle", "enabled": False})
            await _drain_actor(actor)
            self.assertEqual(actor.state, ActorState.LISTENING)

            await actor.terminate()

        asyncio.run(run_test())

    def test_no_response_lookahead_buffering_no_flicker(self):
        """
        Tests that when the model emits [NO_RESPONSE] across multiple deltas,
        no partial tokens ('[', '[NO_') are ever emitted over WebSocket,
        preventing visible UI text flicker.
        """
        async def run_test():
            fake_llm = FakeProvider(responses=["[NO_RESPONSE]"], chunk_size=3, delay_seconds=0.001)
            actor = SessionActor(
                session_id="test_no_flicker",
                track="hld",
                problem_id="rate_limiter",
                llm_provider=fake_llm
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "Tell me about rate limiting.",
                "is_final": True
            })
            await _drain_actor(actor, wait_turn=True)

            # Inspect all envelopes sent to mock_ws
            sent_types = [call.args[0]["type"] for call in mock_ws.send_json.call_args_list]

            # 1. Delta envelopes must NOT have been sent
            self.assertNotIn("interviewer_delta", sent_types)
            self.assertNotIn("interviewer_sentence", sent_types)

            # 2. Suppression envelope MUST be sent
            self.assertIn("interviewer_speech_suppressed", sent_types)
            self.assertEqual(actor.state, ActorState.LISTENING)

            await actor.terminate()

        asyncio.run(run_test())

    def test_in_flight_generation_cancellation_on_barge_in(self):
        """
        Tests that if the candidate speaks while an LLM turn is actively generating,
        the in-flight generation task is cancelled immediately and the new speech is processed.
        """
        async def run_test():
            turn1_started = asyncio.Event()
            turn1_block = asyncio.Event()

            class BlockingProvider(FakeProvider):
                async def send_turn(self, prompt, system_prompt=None, image_bytes=None, image_mime_type="image/png"):
                    if self.turn_count == 0:
                        self.turn_count += 1
                        turn1_started.set()
                        await turn1_block.wait()
                    async for chunk in super().send_turn(prompt, system_prompt, image_bytes, image_mime_type):
                        yield chunk

            fake_llm = BlockingProvider(
                responses=["Got it, let's pivot to the new topic."],
                chunk_size=15,
                delay_seconds=0.0
            )
            actor = SessionActor(
                session_id="test_barge_in",
                track="hld",
                problem_id="rate_limiter",
                llm_provider=fake_llm
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            # 1. First candidate turn triggers generation and blocks deterministically in-flight
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "What do you think of this approach?",
                "is_final": True
            })
            await _drain_actor(actor)
            await asyncio.wait_for(turn1_started.wait(), timeout=2.0)

            # Assert actor entered GENERATING
            self.assertEqual(actor.state, ActorState.GENERATING)
            self.assertIsNotNone(actor._current_gen_task)
            self.assertFalse(actor._current_gen_task.done())

            # 2. Candidate barges in while generation is active
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "Wait, let me interrupt and change the topic completely.",
                "is_final": True
            })
            await _drain_actor(actor, wait_turn=True)

            # Verify the candidate transcript recorded both utterances
            roles = [t["role"] for t in actor.coordinator.transcript]
            self.assertEqual(roles.count("candidate"), 2)

            await actor.terminate()

        asyncio.run(run_test())

    def test_system_prompt_persisted_across_turns_and_multimodal_png_snapshot(self):
        """
        Verifies that stateless providers (like GeminiProvider) receive the full
        problem system_prompt on Turn 1 and every subsequent turn, that candidate
        text is not duplicated, and that periodic PNG whiteboard snapshots are
        forwarded as multimodal image_bytes.
        """
        import base64

        async def run_test():
            fake_llm = FakeProvider(
                responses=[
                    "Welcome! Let's design a distributed rate limiter.",
                    "Good start. How will Redis handle 500k QPS?"
                ],
                chunk_size=25,
                delay_seconds=0.0
            )
            actor = SessionActor(
                session_id="test_sys_prompt_persist",
                track="hld",
                problem_id="rate_limiter",
                difficulty="senior",
                llm_provider=fake_llm
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            await actor.inbox.put({
                "action": "start",
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            await _drain_actor(actor)

            # Simulate periodic PNG whiteboard snapshot sent from frontend
            fake_png = b"\x89PNG\r\n\x1a\nfake-whiteboard-bytes"
            await actor.inbox.put({
                "action": "diagram_snapshot",
                "diagram_summary": "API Gateway -> Redis",
                "diagram_image_base64": base64.b64encode(fake_png).decode("ascii")
            })
            await _drain_actor(actor)

            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "I will put a Redis cluster behind the API Gateway.",
                "is_final": True,
                "diagram_summary": "API Gateway -> Redis"
            })
            await _drain_actor(actor, wait_turn=True)

            self.assertEqual(len(fake_llm.sent_turns), 2)
            # Both turns must include the problem system_prompt
            for turn in fake_llm.sent_turns:
                self.assertIsNotNone(turn["system_prompt"])
                self.assertIn("Distributed Rate Limiter", turn["system_prompt"])

            # Turn 2 must include the multimodal PNG snapshot and not duplicate candidate text
            turn2 = fake_llm.sent_turns[1]
            self.assertTrue(turn2["has_image"])
            self.assertEqual(turn2["image_bytes_len"], len(fake_png))
            self.assertEqual(
                turn2["prompt"].count("I will put a Redis cluster behind the API Gateway."),
                1
            )

            await actor.terminate()

        asyncio.run(run_test())

    def test_provider_error_emits_error_envelope(self):
        """
        Verifies that LLM provider exceptions emit an explicit 'error' envelope
        and return the actor to LISTENING instead of hanging the client.
        """
        class FailingProvider(FakeProvider):
            async def send_turn(self, prompt, system_prompt=None):
                raise RuntimeError("Invalid GEMINI_API_KEY")
                yield  # pragma: no cover

        async def run_test():
            actor = SessionActor(
                session_id="test_error_envelope",
                track="hld",
                problem_id="rate_limiter",
                llm_provider=FailingProvider()
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            await actor.inbox.put({
                "action": "start",
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            await _drain_actor(actor)

            sent_events = [call.args[0] for call in mock_ws.send_json.call_args_list]
            error_events = [e for e in sent_events if e.get("type") == "error"]
            self.assertEqual(len(error_events), 1)
            self.assertIn("Invalid GEMINI_API_KEY", error_events[0]["message"])
            self.assertEqual(actor.state, ActorState.LISTENING)

            await actor.terminate()

        asyncio.run(run_test())

    def test_no_response_emits_suppression_once(self):
        async def run_test():
            fake_llm = FakeProvider(responses=["[NO_RESPONSE]"], chunk_size=20, delay_seconds=0.0)
            actor = SessionActor(
                session_id="test_single_suppress",
                track="hld",
                problem_id="rate_limiter",
                llm_provider=fake_llm
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.start()

            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "Let me calculate the QPS.",
                "is_final": True
            })
            await _drain_actor(actor, wait_turn=True)

            sent_types = [call.args[0]["type"] for call in mock_ws.send_json.call_args_list]
            self.assertEqual(sent_types.count("interviewer_speech_suppressed"), 1)

            await actor.terminate()

        asyncio.run(run_test())

    def test_candidate_audio_transcribes_and_bypasses_mute(self):
        import base64

        async def run_test():
            fake_llm = FakeProvider(
                responses=["Great explanation of sharding. How do you handle hot keys?"],
                chunk_size=30,
                delay_seconds=0.0
            )
            actor = SessionActor(
                session_id="test_audio_flow",
                track="hld",
                problem_id="chat_system",
                llm_provider=fake_llm
            )
            mock_ws = AsyncMock()
            actor.attach_websocket(mock_ws)
            actor.is_muted = True  # Even if muted, explicit audio/text should not be dropped
            actor.start()

            fake_webm = b"\x1a\x45\xdf\xa3fake-webm-audio"
            await actor.inbox.put({
                "action": "candidate_audio",
                "audio_base64": base64.b64encode(fake_webm).decode("ascii"),
                "audio_mime_type": "audio/webm;codecs=opus",
                "duration_sec": 3.5,
                "diagram_summary": "Client -> Gateway"
            })
            await _drain_actor(actor, wait_turn=True)

            candidate_entries = [t for t in actor.coordinator.transcript if t["role"] == "candidate"]
            self.assertEqual(len(candidate_entries), 1)
            self.assertEqual(candidate_entries[0]["text"], "Simulated transcribed candidate speech.")
            self.assertEqual(len(fake_llm.sent_turns), 1)

            await actor.terminate()

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
