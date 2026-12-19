#!/usr/bin/env bash
set -euo pipefail

export DEMO_HOST="${DEMO_HOST:-0.0.0.0}"
exec python app.py
