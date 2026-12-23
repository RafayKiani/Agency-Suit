#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
[ -d .venv ] && source .venv/bin/activate
python3 main.py "$@"
