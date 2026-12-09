import os
import sys
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BASE_DIR.parent

# AgY CLI & LLM configuration
AGY_BIN = os.getenv("AGY_BIN", "/home/singhvi28/.local/bin/agy")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-3.8-flash-high")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
DEFAULT_EFFORT = "medium"

# Python execution binary (prefer system /usr/bin/python3 for bwrap compatibility, fall back to active interpreter)
_default_python_bin = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
PYTHON_BIN = os.getenv("PYTHON_BIN", _default_python_bin)

# Server configuration
# Security hardening: bind to localhost by default to prevent unauthorized network exposure
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

# Explicit allowed origins to defend against Cross-Site WebSocket Hijacking (CSWSH)
_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
env_origins = os.getenv("ALLOWED_ORIGINS")
if env_origins:
    ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in env_origins.split(",") if o.strip()]
else:
    ALLOWED_ORIGINS = _default_origins

ALLOWED_ORIGIN_REGEX = os.getenv("ALLOWED_ORIGIN_REGEX") or None

CORS_ORIGINS = ALLOWED_ORIGINS
