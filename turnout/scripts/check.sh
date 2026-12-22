#!/usr/bin/env bash
# Lint, types and tests, the way the team runs them before sharing a change.
#   scripts/check.sh          everything except the slow screen tests
#   scripts/check.sh --all    everything, including the screen tests (several minutes)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] && . .venv/bin/activate

echo "== Lint"
ruff check .
ruff format --check .
echo "== Types"
mypy turnout
echo "== Logic tests"
pytest -q --ignore=tests/ui
if [ "${1:-}" = "--all" ]; then
  echo "== Screen tests"
  QT_QPA_PLATFORM=offscreen pytest -q tests/ui
fi
echo "All checks passed."
