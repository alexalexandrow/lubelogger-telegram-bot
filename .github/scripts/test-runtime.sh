#!/usr/bin/env bash
set -euo pipefail
"${ENGINE:-docker}" run --rm -i --platform "linux/$1" --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m \
  "$2" python -I - < .github/scripts/runtime_probe.py
