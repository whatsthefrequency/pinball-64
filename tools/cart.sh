#!/bin/sh
# Assembles the cartridge player: cart.sh [output folder] [ca65 options, e.g. -D START_SEG=5]
cd "$(dirname "$0")/.."; O=${1:-build}; [ $# -gt 0 ] && shift; mkdir -p "$O"
ca65 -g "$@" -I build -I src -o "$O/main.o" src/main.s &&
sed "s#build/title.bin#$O/title.bin#" src/main.cfg > "$O/main.cfg" &&
ld65 -C "$O/main.cfg" -Ln "$O/main.lbl" -m "$O/main.map" -o "$O/main.bin" "$O/main.o"
