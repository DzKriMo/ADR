#!/usr/bin/env bash
# One-command offline reproducibility wrapper for Linux / macOS / Docker (zero API keys required).
# Usage: bash reproducibility/reproduce.sh [fast|verify-only|full] [--skip-reports]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="${1:-fast}"
shift || true

cd "${REPO_ROOT}"
python3 reproducibility/reproduce.py --mode "${MODE}" "$@"
