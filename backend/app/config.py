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
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
CORS_ORIGINS = ["*"]
