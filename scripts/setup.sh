#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install --only-binary=:all: -r requirements.txt
[ -f .env ] || cp .env.example .env
python3 main.py doctor
echo "Done. Next: source .venv/bin/activate && python3 main.py serve"
