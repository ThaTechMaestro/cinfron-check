#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .venv/sources
fetch() {
  local repo=".venv/sources/$1" rev="$2"
  shift 2
  if [[ ! -d "$repo/.git" ]]; then
    git clone --filter=blob:none --no-checkout "https://github.com/openai/${repo##*/}.git" "$repo"
    git -C "$repo" sparse-checkout set "$@"
    git -C "$repo" checkout --detach "$rev"
  fi
  [[ "$(git -C "$repo" rev-parse HEAD)" == "$rev" ]] || { echo "Unexpected revision in $repo"; exit 2; }
}
fetch swarm 6af0b4caf37dca4526dfd98e9fbd8ce36e7eeb22 examples/personal_shopper examples/airline swarm
fetch openai-agents-python 9c8584efba4d7831eff264f18b88fd894dc15f38 examples/customer_service
python3.12 -m venv .agents-env
.agents-env/bin/python -m pip install 'openai==3.76.1' 'openai-agents==0.30.0' ./.venv/sources/swarm
