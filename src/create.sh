#!/bin/zsh
# Make a portable native Blender scene. Use a fresh filename when editing an existing reconstruction.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:/Applications/Blender.app/Contents/MacOS:$PATH"
export SAVE=${1:-work/new.blend}
mkdir -p work
if [[ -f "$PWD/views/01_avenue.png" ]]; then
    export PREVIEW=${PREVIEW:-"$PWD/views/01_avenue.png"}
fi
blender -b --factory-startup -t 7 --python-exit-code 1 -P src/build.py >work/save.log 2>&1 || { tail -35 work/save.log; exit 1; }
tail -8 work/save.log
