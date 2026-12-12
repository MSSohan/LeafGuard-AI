#!/usr/bin/env bash
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && source .venv/bin/activate
python training/prepare_dataset.py "$@" && python training/train_model.py
