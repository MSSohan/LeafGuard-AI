#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt
echo "Setup finished. Next: ./run_server.sh"
