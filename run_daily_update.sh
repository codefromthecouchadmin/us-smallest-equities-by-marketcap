#!/usr/bin/env bash
set -euo pipefail
cd /Users/stephen-server/.openclaw/workspace/us-smallest-equities-by-marketcap
./.venv/bin/python update_dataset_and_graphs.py
