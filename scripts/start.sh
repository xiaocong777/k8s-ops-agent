#!/usr/bin/env bash
set -euo pipefail

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
uvicorn k8s_ops_agent.main:app --host 0.0.0.0 --port 8000
