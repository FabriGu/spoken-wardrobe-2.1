#!/bin/sh
# Full suite: Python unit + end-to-end (real models, ~1-3 min) + viewer JS math. Exit 0 = green.
# FAST=1 demo/test.sh skips the end-to-end test.
set -e
cd "$(dirname "$0")"
PY=../venv/bin/python
if [ -n "$FAST" ]; then "$PY" -m unittest -v test_overlay; else "$PY" -m unittest -v test_overlay test_e2e test_live; fi
node --test web/
