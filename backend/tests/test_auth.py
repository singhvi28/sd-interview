import os
import unittest
from app import auth


class TestAuthTokensAndOrigins(unittest.TestCase):
    def setUp(self):
        self._prev_auth_secret = os.environ.get("AUTH_SECRET")
        os.environ["AUTH_SECRET"] = "test-shared-secret"
        auth._consumed_tokens.clear()

    def tearDown(self):
        auth._consumed_tokens.clear()
        if self._prev_auth_secret is not None:
            os.environ["AUTH_SECRET"] = self._prev_auth_secret
        else:
            os.environ.pop("AUTH_SECRET", None)

    def test_hmac_token_cross_instance_and_single_use(self):
        token = auth.issue_ws_token(ttl_seconds=30.0)
        self.assertGreaterEqual(len(token), 32)
        self.assertIn(".", token)

        # Simulate another serverless instance validating the token (empty local replay set)
        auth._consumed_tokens.clear()
        self.assertTrue(auth.verify_and_consume_ws_token(token))

        # Second verification on same instance is rejected
        self.assertFalse(auth.verify_and_consume_ws_token(token))

    def test_rejects_expired_and_tampered_tokens(self):
        expired = auth.issue_ws_token(ttl_seconds=-5.0)
        self.assertFalse(auth.verify_and_consume_ws_token(expired))

        valid = auth.issue_ws_token(ttl_seconds=30.0)
        tampered = valid[:-4] + "AAAA"
        self.assertFalse(auth.verify_and_consume_ws_token(tampered))
        self.assertFalse(auth.verify_and_consume_ws_token("not-a-valid-token"))

    def test_origin_regex_matching(self):
        allowed = ["https://app.vercel.app"]
        regex = r"^https://app-git-[a-z0-9-]+-team\.vercel\.app$"

        self.assertTrue(auth.is_allowed_origin("https://app.vercel.app", allowed, regex))
        self.assertTrue(auth.is_allowed_origin("https://app-git-feat-ui-team.vercel.app", allowed, regex))
        self.assertFalse(auth.is_allowed_origin("https://evil.com", allowed, regex))
        self.assertFalse(auth.is_allowed_origin("https://app.vercel.app.evil.com", allowed, regex))


if __name__ == "__main__":
    unittest.main()
