import time
import secrets
import logging
from typing import Dict, List, Optional
from urllib.parse import urlparse

logger = logging.getLogger("auth")

# In-memory store for ephemeral single-use WebSocket tokens: token -> expiration_timestamp
_ws_tokens: Dict[str, float] = {}

def issue_ws_token(ttl_seconds: float = 60.0) -> str:
    """
    Generates an ephemeral, cryptographically secure single-use token for WebSocket authentication.
    Cleans up expired tokens on generation.
    """
    now = time.time()
    # Prune expired tokens
    expired_keys = [k for k, exp in _ws_tokens.items() if exp < now]
    for k in expired_keys:
        _ws_tokens.pop(k, None)

    token = secrets.token_urlsafe(32)
    _ws_tokens[token] = now + ttl_seconds
    return token

def verify_and_consume_ws_token(token: Optional[str]) -> bool:
    """
    Verifies and consumes a single-use token.
    Returns True if valid, False otherwise.
    """
    if not token:
        return False

    now = time.time()
    expiry = _ws_tokens.pop(token, None)
    if expiry is None:
        return False

    if expiry < now:
        return False

    return True

def is_allowed_origin(origin: Optional[str], allowed_origins: List[str]) -> bool:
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

    return False
