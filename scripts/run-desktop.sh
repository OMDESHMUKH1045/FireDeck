#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../desktop"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m firedeck "$@"
