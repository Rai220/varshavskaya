#!/bin/zsh
# Software renderer for browsers without WebGL. OUT=file.wasm builds a trial copy.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p work/live assets/live
out=${OUT:-assets/live/walk.wasm}
object=work/live/${${out:t}:r}.o
clang++ -std=c++17 --target=wasm32-unknown-unknown -O3 -ffast-math -mbulk-memory -mnontrapping-fptoint -msign-ext ${=EXTRA:-} -fno-exceptions -fno-rtti -ffreestanding -nostdlib -c src/live/software.cpp -o "$object"
rustroot=$(rustc --print sysroot)
host=$(rustc -vV|sed -n 's/^host: //p')
DYLD_LIBRARY_PATH="$rustroot/lib:${DYLD_LIBRARY_PATH:-}" "$rustroot/lib/rustlib/$host/bin/rust-lld" -flavor wasm --no-entry --export-dynamic --strip-all --export-memory --export=__heap_base --initial-memory=3145728 --max-memory=536870912 "$object" -o "$out"
