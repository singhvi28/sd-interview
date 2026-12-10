import os
import shutil
import tempfile
import unittest
import asyncio
import uuid
from fastapi.testclient import TestClient

from app.main import app, active_sessions
from app.session_actor import SessionActor, ActorState
from app.providers.fake_provider import FakeProvider
from app.auth import issue_ws_token
from app.db import init_db

class TestChaosConcurrencyE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_db = os.environ.get("SQLITE_DB_PATH")
        cls._temp_dir = tempfile.mkdtemp(prefix="sd_test_chaos_")
        os.environ["SQLITE_DB_PATH"] = os.path.join(cls._temp_dir, "test_chaos.db")
        asyncio.run(init_db())

    @classmethod
    def tearDownClass(cls):
        if cls._prev_db is not None:
            os.environ["SQLITE_DB_PATH"] = cls._prev_db
        else:
            os.environ.pop("SQLITE_DB_PATH", None)
        shutil.rmtree(cls._temp_dir, ignore_errors=True)

    def setUp(self):
        self.client = TestClient(app)
        self.session_id = f"test-chaos-{uuid.uuid4()}"
        self.fake_llm = FakeProvider(
            responses=[
                "Hello! Let's start.",
                "Yes, that architecture works.",
                "Here is the final report."
            ],
            chunk_size=10,
            delay_seconds=0.001
        )
        self.actor = SessionActor(
            session_id=self.session_id,
            track="hld",
            problem_id="rate_limiter",
            difficulty="senior",
            llm_provider=self.fake_llm
        )
        active_sessions[self.session_id] = self.actor

    def tearDown(self):
        if self.session_id in active_sessions:
            actor = active_sessions.pop(self.session_id)
            try:
                asyncio.run(actor.terminate())
            except Exception:
                pass

    def test_thinking_mode_turn_suppression_invariant(self):
        """
        Invariant: When Thinking Mode is enabled, candidate speech updates filler metrics
        and transcript, but NEVER triggers AI generation or transitions to GENERATING/SPEAKING.
        """
        token = issue_ws_token()
        headers = {"Origin": "http://localhost:5173"}

        with self.client.websocket_connect(
            f"/ws/interview?token={token}&session_id={self.session_id}",
            headers=headers
        ) as ws:
            # 1. Start interview
            ws.send_json({
                "action": "start",
                "session_id": self.session_id,
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            # Drain greeting until listening state
            while True:
                msg = ws.receive_json()
                if msg.get("type") == "state_update" and msg.get("state") == "listening":
                    break

            self.assertEqual(self.actor.state, ActorState.LISTENING)

            # 2. Enable Thinking Mode
            ws.send_json({
                "action": "thinking_mode_toggle",
                "enabled": True
            })
            # Read state update envelope
            state_msg = ws.receive_json()
            self.assertEqual(state_msg.get("type"), "state_update")
            self.assertTrue(self.actor.is_thinking_mode)

            # 3. Candidate sends multiple thinking utterances with disfluencies
            for i in range(5):
                ws.send_json({
                    "action": "candidate_speech",
                    "text": f"Um, basically thinking step {i}, like, if we shard by user ID, you know?",
                    "is_final": True,
                    "duration_sec": 3.0
                })

            # Read all envelopes emitted during thinking mode
            for _ in range(5):
                filler_msg = ws.receive_json()
                self.assertEqual(filler_msg.get("type"), "filler_update")
                entry_msg = ws.receive_json()
                self.assertEqual(entry_msg.get("type"), "transcript_entry")

            # Verify: Actor remains in THINKING mode and NEVER transitions to GENERATING or SPEAKING
            self.assertEqual(self.actor.state, ActorState.THINKING)
            self.assertTrue(self.actor.filler_tracker.total_fillers > 0)

            # 4. Disable Thinking Mode and ask a question
            ws.send_json({
                "action": "thinking_mode_toggle",
                "enabled": False
            })
            ws.receive_json()  # state update

            ws.send_json({
                "action": "candidate_speech",
                "text": "What do you think about our partitioning strategy?",
                "is_final": True,
                "duration_sec": 2.5
            })

            # Now AI generation DOES trigger!
            ai_envelopes = []
            while True:
                msg = ws.receive_json()
                ai_envelopes.append(msg.get("type"))
                if msg.get("type") == "interviewer_speech_end":
                    break

            self.assertIn("interviewer_speech_start", ai_envelopes)
            self.assertIn("interviewer_sentence", ai_envelopes)

    def test_mute_mode_speech_suppression(self):
        """
        Invariant: When Mute Mode is enabled, candidate speech is completely ignored
        without mutating state or invoking the LLM.
        """
        token = issue_ws_token()
        headers = {"Origin": "http://localhost:5173"}

        with self.client.websocket_connect(
            f"/ws/interview?token={token}&session_id={self.session_id}",
            headers=headers
        ) as ws:
            ws.send_json({
                "action": "start",
                "session_id": self.session_id,
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            while True:
                msg = ws.receive_json()
                if msg.get("type") == "state_update" and msg.get("state") == "listening":
                    break

            # Enable Mute
            ws.send_json({"action": "mute_toggle", "enabled": True})
            ws.receive_json()
            self.assertTrue(self.actor.is_muted)

            initial_turns = len(self.actor.coordinator.transcript)

            # Candidate speech while muted
            ws.send_json({
                "action": "candidate_speech",
                "text": "This should be suppressed because microphone is muted.",
                "is_final": True
            })

            # Unmute
            ws.send_json({"action": "mute_toggle", "enabled": False})
            ws.receive_json()
            self.assertFalse(self.actor.is_muted)

            # Transcript was not altered while muted
            self.assertEqual(len(self.actor.coordinator.transcript), initial_turns)

    def test_malformed_and_rapid_actions_robustness(self):
        """
        Invariant: Malformed, unknown, or unexpected payloads do not crash the actor loop.
        """
        token = issue_ws_token()
        headers = {"Origin": "http://localhost:5173"}

        with self.client.websocket_connect(
            f"/ws/interview?token={token}&session_id={self.session_id}",
            headers=headers
        ) as ws:
            # Send unknown action
            ws.send_json({"action": "unknown_chaos_action", "data": "payload"})
            # Send empty action
            ws.send_json({})
            # Send valid ping
            ws.send_json({"action": "client_ack", "last_seq": 999})

            # Actor state is still healthy and operational
            ws.send_json({
                "action": "start",
                "session_id": self.session_id,
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            msg = ws.receive_json()
            self.assertEqual(msg.get("type"), "init")

if __name__ == "__main__":
    unittest.main()
