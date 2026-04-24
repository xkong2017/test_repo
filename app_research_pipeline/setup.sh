#!/usr/bin/env bash
# ============================================================
# iOS App Research Pipeline — Setup Script
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"

echo "=== iOS App Research Pipeline Setup ==="
echo "Repo root: $REPO_DIR"

# --- Python version check ---
PYTHON=$(command -v python3 || command -v python || echo "")
if [ -z "$PYTHON" ]; then
  echo "ERROR: Python 3.10+ is required but not found." >&2
  exit 1
fi

PY_VER=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Python version: $PY_VER"

# --- Virtual environment ---
VENV_DIR="$REPO_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment at $VENV_DIR ..."
  "$PYTHON" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
echo "Activated venv: $VENV_DIR"

# --- Dependencies ---
echo "Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r "$SCRIPT_DIR/requirements.txt" -q
pip install markdown -q  # for HTML report generation

echo ""
echo "Dependencies installed."

# --- Directory creation ---
mkdir -p "$SCRIPT_DIR/data" "$SCRIPT_DIR/logs" "$SCRIPT_DIR/reports"
echo "Data/logs/reports directories ready."

# --- Config check ---
CONFIG="$SCRIPT_DIR/config.yaml"
if [ ! -f "$CONFIG" ]; then
  echo "ERROR: config.yaml not found at $CONFIG" >&2
  exit 1
fi

echo ""
echo "=== Configuration Checklist ==="
echo "1. Edit $CONFIG"
echo "   - Set  llm.base_url  to your vLLM server (default: http://localhost:8000/v1)"
echo "   - Set  llm.model     to your loaded model name"
echo "   - Optionally set  sources.reddit.praw.*  for higher Reddit rate limits"
echo "   - Optionally set  sources.producthunt.api_token  for Product Hunt GraphQL"
echo "   - Set  pipeline.run_time  (default: 06:00) for daily schedule"
echo ""

# --- Systemd service (optional) ---
read -rp "Install systemd service for automatic daily runs? [y/N] " INSTALL_SERVICE
if [[ "${INSTALL_SERVICE,,}" == "y" ]]; then
  SERVICE_FILE="/etc/systemd/system/ios-research-pipeline.service"
  echo "Writing $SERVICE_FILE (requires sudo)..."
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=iOS App Research Pipeline
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$SCRIPT_DIR
ExecStart=$VENV_DIR/bin/python -m app_research_pipeline.scheduler
Restart=on-failure
RestartSec=60
StandardOutput=journal
StandardError=journal
Environment=PYTHONPATH=$REPO_DIR

[Install]
WantedBy=multi-user.target
EOF
  sudo systemctl daemon-reload
  sudo systemctl enable ios-research-pipeline
  sudo systemctl start ios-research-pipeline
  echo "Service installed and started. Check with: sudo systemctl status ios-research-pipeline"
else
  echo ""
  echo "=== Manual Run Commands ==="
  echo ""
  echo "  # Run pipeline once (from repo root):"
  echo "  source .venv/bin/activate"
  echo "  cd $REPO_DIR"
  echo "  PYTHONPATH=. python -m app_research_pipeline.pipeline"
  echo ""
  echo "  # Start daily scheduler (runs in foreground):"
  echo "  PYTHONPATH=. python -m app_research_pipeline.scheduler"
  echo ""
  echo "  # Run immediately AND keep scheduling:"
  echo "  PYTHONPATH=. python -m app_research_pipeline.scheduler --now"
  echo ""
fi

echo ""
echo "=== Setup Complete ==="
echo "Reports will be saved to: $SCRIPT_DIR/reports/"
echo "Database:                  $SCRIPT_DIR/data/research.db"
echo "Logs:                      $SCRIPT_DIR/logs/pipeline.log"
echo ""
