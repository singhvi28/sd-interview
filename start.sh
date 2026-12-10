#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "=========================================================="
echo "   🎙️  SD Interview Studio - HLD & LLD Practice Suite"
echo "        Powered by Google Gemini 3 Flash"
echo "=========================================================="
echo ""

# Load .env if present
if [ -f "$DIR/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "$DIR/.env"
    set +a
elif [ -f "$DIR/backend/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "$DIR/backend/.env"
    set +a
fi

if [ -n "${GEMINI_API_KEY:-}" ]; then
    echo "✅ GEMINI_API_KEY detected (using Gemini API: ${GEMINI_MODEL:-gemini-3-flash-preview})"
elif command -v agy &> /dev/null; then
    export AGY_BIN="$(which agy)"
    echo "ℹ️  No GEMINI_API_KEY set; falling back to agy CLI ($AGY_BIN)"
else
    echo "⚠️  No GEMINI_API_KEY set and 'agy' not found in PATH. Add GEMINI_API_KEY to .env before starting an interview."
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
