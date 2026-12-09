import base64
import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from typing import Dict, List, Optional

logger = logging.getLogger("auth")

# Process-local replay guard for single-use token semantics on single-node deployments
_consumed_tokens: Dict[str, float] = {}
_PROCESS_FALLBACK_SECRET = secrets.token_bytes(32)


def _get_signing_key() -> bytes:
    explicit_secret = os.getenv("AUTH_SECRET") or os.getenv("WS_TOKEN_SECRET")
    if explicit_secret:
        return hashlib.sha256(explicit_secret.encode("utf-8")).digest()
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        return hmac.new(
            b"sd-interview-ws-token-v1",
            gemini_key.encode("utf-8"),
            hashlib.sha256,
        ).digest()
    return _PROCESS_FALLBACK_SECRET


def issue_ws_token(ttl_seconds: float = 60.0) -> str:
    """
    Generates an ephemeral HMAC-signed token for WebSocket authentication.
    Verifies across serverless instances sharing AUTH_SECRET/GEMINI_API_KEY while
    enforcing single-use consumption per instance.
    """
    exp = round(time.time() + ttl_seconds, 3)
    jti = secrets.token_urlsafe(12)
    payload_raw = f"{exp}:{jti}".encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_raw).decode("ascii").rstrip("=")
    sig_bytes = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig_bytes).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def verify_and_consume_ws_token(token: Optional[str]) -> bool:
    """
    Verifies an ephemeral HMAC-signed token and records its nonce as consumed.
    Returns True if valid and unconsumed on this instance, False otherwise.
    """
    if not token or "." not in token:
        return False

    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig_bytes = hmac.new(
            _get_signing_key(),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        expected_sig_b64 = base64.urlsafe_b64encode(expected_sig_bytes).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_sig_b64):
            return False

        padded = payload_b64 + ("=" * (-len(payload_b64) % 4))
        payload = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        exp_str, jti = payload.split(":", 1)
        exp = float(exp_str)
    except Exception:
        return False

    now = time.time()
    expired = [k for k, t_exp in _consumed_tokens.items() if t_exp < now]
    for k in expired:
        _consumed_tokens.pop(k, None)

    if exp < now:
        return False

    if jti in _consumed_tokens:
        return False

    _consumed_tokens[jti] = exp
    return True


def is_allowed_origin(
    origin: Optional[str],
    allowed_origins: List[str],
    allowed_origin_regex: Optional[str] = None,
) -> bool:
    """
    Validates the WebSocket Origin header against configured allowed origins
    to prevent Cross-Site WebSocket Hijacking (CSWSH).
    """
    if "*" in allowed_origins:
        return True

    if not origin:
        # Programmatic clients / CLI tools without browser Origin header
        return True

    clean_origin = origin.rstrip("/")
    for allowed in allowed_origins:
        if clean_origin == allowed.rstrip("/"):
            return True

    if allowed_origin_regex:
        try:
            if re.fullmatch(allowed_origin_regex, clean_origin):
                return True
        except re.error:
            logger.warning("Invalid ALLOWED_ORIGIN_REGEX configured")

    return False
