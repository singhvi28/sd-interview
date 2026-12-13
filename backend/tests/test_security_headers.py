import asyncio
import os
import shutil
import tempfile
import unittest
from fastapi.testclient import TestClient
from app import auth
from app.main import app
from app.auth import issue_ws_token, verify_and_consume_ws_token, is_allowed_origin
from app.config import ALLOWED_ORIGINS, HOST
from app.db import init_db

class TestSecurityHeaders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_fake = os.environ.get("USE_FAKE_LLM")
        cls._prev_db = os.environ.get("SQLITE_DB_PATH")
        cls._temp_dir = tempfile.mkdtemp(prefix="sd_test_sec_")
        os.environ["USE_FAKE_LLM"] = "1"
        os.environ["SQLITE_DB_PATH"] = os.path.join(cls._temp_dir, "test_sec.db")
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

    def setUp(self):
        self.client = TestClient(app)

    def tearDown(self):
        from app.main import active_sessions
        for actor in list(active_sessions.values()):
            try:
                asyncio.run(actor.terminate())
            except Exception:
                pass
        active_sessions.clear()

    def test_default_host_binding(self):
        """Verify server binds to localhost/127.0.0.1 by default."""
        self.assertEqual(HOST, "127.0.0.1")

    def test_token_issuance_and_single_use(self):
        """Verify tokens are cryptographically random, ephemeral, and single-use."""
        # 1. Issue token via HTTP endpoint
        resp = self.client.post("/api/auth/ws-token")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        token = data.get("token")
        self.assertTrue(token and len(token) >= 32)

        # 2. First verification consumes the token
        self.assertTrue(verify_and_consume_ws_token(token))

        # 3. Second verification fails because token was single-use
        self.assertFalse(verify_and_consume_ws_token(token))

    def test_origin_validation_logic(self):
        """Verify origin validation prevents CSWSH."""
        self.assertTrue(is_allowed_origin("http://localhost:5173", ALLOWED_ORIGINS))
        self.assertTrue(is_allowed_origin("http://127.0.0.1:8000", ALLOWED_ORIGINS))
        self.assertTrue(is_allowed_origin("http://localhost:8000/", ALLOWED_ORIGINS))

        # Attackers
        self.assertFalse(is_allowed_origin("http://evil.com", ALLOWED_ORIGINS))
        self.assertFalse(is_allowed_origin("https://attacker.org", ALLOWED_ORIGINS))
        self.assertFalse(is_allowed_origin("http://localhost.evil.com", ALLOWED_ORIGINS))

        # Regex origin matching
        allowed = ["https://app.vercel.app"]
        regex = r"^https://app-git-[a-z0-9-]+-team\.vercel\.app$"
        self.assertTrue(is_allowed_origin("https://app.vercel.app", allowed, regex))
        self.assertTrue(is_allowed_origin("https://app-git-feat-ui-team.vercel.app", allowed, regex))
        self.assertFalse(is_allowed_origin("https://evil.com", allowed, regex))
        self.assertFalse(is_allowed_origin("https://app.vercel.app.evil.com", allowed, regex))

    def test_hmac_token_cross_instance_expired_and_tampered(self):
        """Verify HMAC tokens validate across instances and reject expired/tampered values."""
        prev_secret = os.environ.get("AUTH_SECRET")
        os.environ["AUTH_SECRET"] = "test-shared-secret"
        auth._consumed_tokens.clear()
        try:
            token = issue_ws_token(ttl_seconds=30.0)
            self.assertGreaterEqual(len(token), 32)
            self.assertIn(".", token)

            # Simulate another serverless instance validating the token (empty local replay set)
            auth._consumed_tokens.clear()
            self.assertTrue(verify_and_consume_ws_token(token))
            self.assertFalse(verify_and_consume_ws_token(token))

            expired = issue_ws_token(ttl_seconds=-5.0)
            self.assertFalse(verify_and_consume_ws_token(expired))

            valid = issue_ws_token(ttl_seconds=30.0)
            tampered = valid[:-4] + "AAAA"
            self.assertFalse(verify_and_consume_ws_token(tampered))
            self.assertFalse(verify_and_consume_ws_token("not-a-valid-token"))
        finally:
            auth._consumed_tokens.clear()
            if prev_secret is not None:
                os.environ["AUTH_SECRET"] = prev_secret
            else:
                os.environ.pop("AUTH_SECRET", None)

    def test_websocket_rejects_missing_token(self):
        """WebSocket connection without token must be rejected."""
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/interview") as ws:
                pass

    def test_websocket_rejects_invalid_token(self):
        """WebSocket connection with invalid token must be rejected."""
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/interview?token=fake_invalid_token") as ws:
                pass

    def test_websocket_rejects_unauthorized_origin(self):
        """WebSocket connection with evil Origin header must be rejected."""
        token = issue_ws_token()
        with self.assertRaises(Exception):
            with self.client.websocket_connect(
                f"/ws/interview?token={token}",
                headers={"Origin": "http://evil.com"}
            ) as ws:
                pass

    def test_websocket_accepts_valid_token_and_origin(self):
        """WebSocket connection with valid token and allowed Origin must succeed."""
        token = issue_ws_token()
        with self.client.websocket_connect(
            f"/ws/interview?token={token}",
            headers={"Origin": "http://localhost:5173"}
        ) as ws:
            # Send client ping / init action
            ws.send_json({
                "action": "start",
                "track": "hld",
                "problem_id": "rate_limiter",
                "difficulty": "senior"
            })
            # Verify we receive greeting / envelope
            msg = ws.receive_json()
            self.assertIn("type", msg)
            self.assertEqual(msg["type"], "init")

if __name__ == "__main__":
    unittest.main()
