import os
import sys
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BASE_DIR.parent


def _load_dotenv_file(path: Path) -> None:
    """Zero-dependency .env loader (does not override already-set environment variables)."""
    if not path.is_file():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


# Load .env from repo root and backend/ before reading config variables
_load_dotenv_file(WORKSPACE_DIR / ".env")
_load_dotenv_file(BASE_DIR / ".env")

# AgY CLI & LLM configuration
AGY_BIN = os.getenv("AGY_BIN", "/home/singhvi28/.local/bin/agy")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-3.8-flash-high")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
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
