#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export HAUNTED_DRY_RUN_PRINT="${HAUNTED_DRY_RUN_PRINT:-true}"
export HAUNTED_MOCK_AI="${HAUNTED_MOCK_AI:-true}"
exec uvicorn app:app --host "${HAUNTED_HOST:-0.0.0.0}" --port "${HAUNTED_PORT:-8088}"
