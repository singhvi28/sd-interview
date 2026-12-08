#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "=========================================================="
echo "   🎙️  SD Interview Studio - HLD & LLD Practice Suite"
echo "        Powered by agy CLI & Google Gemini 3.8 Flash"
echo "=========================================================="
echo ""

# Check agy CLI
if ! command -v agy &> /dev/null; then
    echo "⚠️ Warning: 'agy' command not found in PATH. Using /home/singhvi28/.local/bin/agy"
    export AGY_BIN="/home/singhvi28/.local/bin/agy"
else
    export AGY_BIN="$(which agy)"
fi

export PYTHON_BIN="/usr/bin/python3"
export PYTHONPATH="$DIR/backend"

if [ "$1" == "--dev" ]; then
    echo "Starting in Development Mode (Vite dev server + FastAPI)..."
    python3 backend/run.py &
    BACKEND_PID=$!
    cd frontend && npm run dev
    kill $BACKEND_PID 2>/dev/null || true
else
    echo "Starting Production Server on http://localhost:8000..."
    exec python3 backend/run.py
fi
