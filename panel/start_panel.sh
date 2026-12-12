#!/usr/bin/env sh
# Starts the SO-101 control panel (Linux / macOS). Uses ../.venv if it exists.
cd "$(dirname "$0")"
PY=python3
[ -x ../.venv/bin/python ] && PY=../.venv/bin/python
exec "$PY" server.py
