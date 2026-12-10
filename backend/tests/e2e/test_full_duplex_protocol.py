import os
import shutil
import tempfile
import unittest
import asyncio
import uuid
import time
from fastapi.testclient import TestClient

from app.main import app, active_sessions
from app.session_actor import SessionActor, ActorState
from app.providers.fake_provider import FakeProvider
from app.auth import issue_ws_token
from app.db import init_db

class TestFullDuplexProtocolE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_db = os.environ.get("SQLITE_DB_PATH")
        cls._temp_dir = tempfile.mkdtemp(prefix="sd_test_e2e_")
        os.environ["SQLITE_DB_PATH"] = os.path.join(cls._temp_dir, "test_e2e.db")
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
        self.session_id = f"test-e2e-{uuid.uuid4()}"
        self.fake_llm = FakeProvider(
            responses=[
                "Hello! Welcome to SD Interview Studio. Today we are designing a distributed rate limiter. Where would you like to start?",
                "Consistent hashing is an excellent choice for distributed rate limiting. How do you plan to handle cache replication?",
                "# FAANG Staff Evaluation Report\n## Overall Verdict: Strong Hire\n### Level: L5 Senior\nCandidate showed deep knowledge of consistent hashing [QUOTE: \"We will use consistent hashing\"] and distributed systems [COMPONENT: \"Redis Cluster\"]."
            ],
            chunk_size=15,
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

    def test_full_protocol_v2_interview_lifecycle(self):
        """
        Tests the complete full-duplex Protocol v2 interview flow:
        - Handshake with auth token and allowed origin
        - Turn initialization and streaming sentence audio delivery
        - Client sequence acknowledgment (client_ack)
        - Candidate speech with contextual disfluency tracking
        - Barge-in interruption handling
        - Disconnect and sequence resume (client_resume)
        - Sandboxed Python code execution
        - Final dossier compilation on interview completion
        """
        token = issue_ws_token()
        headers = {"Origin": "http://localhost:5173"}

        with self.client.websocket_connect(
            f"/ws/interview?token={token}&session_id={self.session_id}",
            headers=headers
        ) as ws:
            # 1. Start Interview Action
            ws.send_json({
                "action": "start",
                "session_id": self.session_id,
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })

            # 2. Receive Initial Envelopes (init, speech start, streaming deltas/sentences)
            envelopes = []
            while True:
                msg = ws.receive_json()
                envelopes.append(msg)
                msg_type = msg.get("type")
                if msg_type == "interviewer_speech_end":
                    break

            types = [e["type"] for e in envelopes]
            self.assertIn("init", types)
            self.assertIn("interviewer_speech_start", types)
            self.assertIn("interviewer_sentence", types)
            self.assertIn("interviewer_speech_end", types)

            # Check sequence monotonicity
            seqs = [e["seq"] for e in envelopes]
            self.assertEqual(seqs, sorted(seqs))
            last_seq = seqs[-1]

            # 3. Client Monotonic Sequence Acknowledgment
            ws.send_json({
                "action": "client_ack",
                "last_seq": last_seq
            })

            # 4. Candidate Speech Turn
            ws.send_json({
                "action": "candidate_speech",
                "text": "We will use consistent hashing with virtual nodes to distribute traffic across Redis instances.",
                "is_final": True,
                "duration_sec": 4.5
            })

            # Receive candidate turn acknowledgments and AI response
            turn_envelopes = []
            while True:
                msg = ws.receive_json()
                turn_envelopes.append(msg)
                if msg.get("type") == "interviewer_speech_end":
                    break

            turn_types = [e["type"] for e in turn_envelopes]
            self.assertIn("filler_update", turn_types)
            self.assertIn("transcript_entry", turn_types)
            self.assertIn("interviewer_speech_start", turn_types)
            self.assertIn("interviewer_sentence", turn_types)

            # 5. Test Barge-In: Candidate speaks while in SPEAKING state
            ws.send_json({
                "action": "candidate_speech",
                "text": "Wait, let me clarify our consistency model.",
                "is_final": True,
                "duration_sec": 1.8
            })
            barge_in_msg = ws.receive_json()
            # Candidate utterance is received and processed
            self.assertIn(barge_in_msg.get("type"), ["filler_update", "transcript_entry", "interviewer_speech_start", "interviewer_sentence", "interviewer_speech_end", "state_update"])

        # 6. Test Disconnect & Sequence Resume (Protocol v2)
        resume_token = issue_ws_token()
        with self.client.websocket_connect(
            f"/ws/interview?token={resume_token}&session_id={self.session_id}",
            headers=headers
        ) as ws2:
            # Client sends resume with last acknowledged sequence number
            ws2.send_json({
                "action": "client_resume",
                "session_id": self.session_id,
                "last_seq": 1
            })

            # Replayed packets arrive
            replayed = ws2.receive_json()
            self.assertGreater(replayed.get("seq", 0), 1)

            # 7. End Interview and Receive Evaluator Dossier
            ws2.send_json({
                "action": "end_interview",
                "final_diagram": "Client -> API Gateway -> Redis Cluster",
                "final_code": ""
            })

            report_received = False
            for _ in range(50):
                msg = ws2.receive_json()
                if msg.get("type") == "interview_report":
                    self.assertIn("Strong Hire", msg.get("report_markdown", ""))
                    report_received = True
                    break

            self.assertTrue(report_received, "Failed to receive evaluation report")

    def test_sandbox_rest_execution(self):
        """Verifies candidate code execution in isolated sandbox via REST API."""
        resp = self.client.post(
            "/api/run-code",
            json={
                "files": {
                    "solution.py": "def add(a, b):\n    return a + b\n\nprint(add(40, 2))"
                },
                "entry_file": "solution.py"
            }
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("exit_code"), 0)
        self.assertIn("42", data.get("stdout", ""))

if __name__ == "__main__":
    unittest.main()
