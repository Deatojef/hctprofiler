#!/bin/sh
set -eu
if ! command -v colprof >/dev/null 2>&1; then
  echo "Argyll colprof is not on PATH. The image did not install Argyll correctly." >&2
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is not on PATH." >&2
  exit 1
fi
export PORT="${PORT:-43147}"
export HOSTNAME="${HOSTNAME:-0.0.0.0}"
exec node server.js
