#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.ax/bin:$PATH"
status=0
ax ssh support-agent -- sh -ec 'cd /workspace/support; mkdir -p /workspace/cinfron; cat > /workspace/cinfron/check.py; cd /workspace/cinfron; rm -f report.json; PYTHONPATH=/workspace/support/src /workspace/support/.venv/bin/python check.py' < check.py || status=$?
ax ssh support-agent -- cat /workspace/cinfron/report.json > report.json
exit "$status"
