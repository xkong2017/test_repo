#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo ""
echo "╔══════════════════════════════════════╗"
echo "║       🧠  CodeLearn AI               ║"
echo "║   Local Coding Study App             ║"
echo "╚══════════════════════════════════════╝"
echo ""

# ── Python check ──────────────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo "❌  Python 3 is required. Please install it and try again."
  exit 1
fi

# ── Ollama status ─────────────────────────────────────────────────────────────
if curl -s --max-time 2 http://localhost:11434/api/tags >/dev/null 2>&1; then
  echo "✅  Ollama is running"
else
  echo "⚠️   Ollama not detected at http://localhost:11434"
  echo "    → Install:  https://ollama.ai"
  echo "    → Start:    ollama serve"
  echo "    → Get model: ollama pull llama3.2"
  echo ""
  echo "    The app will still launch — you can add problems and take notes."
  echo "    AI features will be available once Ollama is running."
  echo ""
fi

# ── Virtual environment ───────────────────────────────────────────────────────
if [ ! -d "venv" ]; then
  echo "📦  Creating virtual environment..."
  python3 -m venv venv
fi

source venv/bin/activate

# ── Dependencies ──────────────────────────────────────────────────────────────
echo "📦  Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# ── Data directory ────────────────────────────────────────────────────────────
mkdir -p data

# ── Launch server ─────────────────────────────────────────────────────────────
echo ""
echo "🚀  Starting server..."
echo "    Open: http://localhost:8000"
echo ""
echo "    Press Ctrl+C to stop"
echo ""

cd backend
exec python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
