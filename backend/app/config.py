import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BASE_DIR.parent

# AgY CLI configuration
AGY_BIN = os.getenv("AGY_BIN", "/home/singhvi28/.local/bin/agy")
DEFAULT_MODEL = "gemini-3.8-flash-high"
DEFAULT_EFFORT = "medium"

# Python execution binary (global system installation)
PYTHON_BIN = os.getenv("PYTHON_BIN", "/usr/bin/python3")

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
    ALLOWED_ORIGINS = [o.strip() for o in env_origins.split(",") if o.strip()]
else:
    ALLOWED_ORIGINS = _default_origins

CORS_ORIGINS = ALLOWED_ORIGINS
