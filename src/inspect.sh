#!/bin/zsh
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:/Applications/Blender.app/Contents/MacOS:$PATH"
export BATCH=${1:-} TAG=${2:-check}
mkdir -p work
log="work/$TAG.log"
blender --factory-startup -b "${FILE:-varshavskaya.blend}" -t 7 --python-exit-code 1 -P src/readback.py > "$log" 2>&1 || { tail -35 "$log";exit 1; }
tail -21 "$log"
