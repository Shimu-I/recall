#!/usr/bin/env bash
# One-time setup: Python venv + backend deps + frontend deps.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
(cd frontend && npm install)
echo "Setup complete. Run ./scripts/dev.sh to start Recall."
