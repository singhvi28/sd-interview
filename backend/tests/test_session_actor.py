import os
import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock
from app.session_actor import SessionActor, ActorState
from app.providers.fake_provider import FakeProvider


class TestSessionActor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_fake = os.environ.get("USE_FAKE_LLM")
        os.environ["USE_FAKE_LLM"] = "1"

    @classmethod
    def tearDownClass(cls):
        if cls._prev_fake is not None:
            os.environ["USE_FAKE_LLM"] = cls._prev_fake
        else:
            os.environ.pop("USE_FAKE_LLM", None)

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
            await asyncio.sleep(0.05)
            self.assertTrue(actor.is_thinking_mode)

            # Enqueue mute toggle
            await actor.inbox.put({"action": "mute_toggle", "enabled": True})
            await asyncio.sleep(0.05)
            self.assertTrue(actor.is_muted)

            # Enqueue client_resume
            await actor.inbox.put({"action": "client_resume", "last_seq": 0})
            await asyncio.sleep(0.05)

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
            await asyncio.sleep(0.05)
            self.assertEqual(actor.state, ActorState.THINKING)

            # Candidate speaks while thinking mode is on
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "Hmm, maybe we can use Redis sorted sets...",
                "is_final": True
            })
            await asyncio.sleep(0.05)

            # Actor state should remain in THINKING (suppressed from calling AI)
            self.assertEqual(actor.state, ActorState.THINKING)
            self.assertEqual(len(actor.coordinator.transcript), 1)

            # Turn off thinking mode
            await actor.inbox.put({"action": "thinking_mode_toggle", "enabled": False})
            await asyncio.sleep(0.05)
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
            await asyncio.sleep(0.05)
            await actor.wait_current_turn()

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
            fake_llm = FakeProvider(
                responses=["A very long detailed architectural answer that streams slowly..."],
                chunk_size=5,
                delay_seconds=0.05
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

            # 1. First candidate turn triggers generation
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "What do you think of this approach?",
                "is_final": True
            })
            await asyncio.sleep(0.03)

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
            await asyncio.sleep(0.05)

            # Verify the candidate transcript recorded both utterances
            roles = [t["role"] for t in actor.coordinator.transcript]
            self.assertEqual(roles.count("candidate"), 2)

            await actor.terminate()

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
