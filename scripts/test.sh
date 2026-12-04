#!/usr/bin/env bash
# Run all checks: backend lint + tests, frontend typecheck + tests.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd backend && ../.venv/bin/ruff check . && ../.venv/bin/ruff format --check . && ../.venv/bin/pytest -q)
(cd frontend && npm run typecheck && npm test)
