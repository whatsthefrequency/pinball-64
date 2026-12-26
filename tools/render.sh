#!/bin/sh
# Renders the table and the flippers, a part of the pictures in each of 5 Blenders. render.sh table: only the table, quicker
cd "$(dirname "$0")/.."; mkdir -p build; WHAT=$1; rm -f build/frames/table/*.png; [ "$WHAT" = table ] || rm -f build/flippers/*.png
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
one() { "$BLENDER" -b --python-exit-code 1 -P world/build_table.py -- --part $1/5 $WHAT > build/blender_$1.log 2>&1 || { tail -8 build/blender_$1.log; exit 1; }; }
jobs=""; for part in 0 1 2 3 4; do one $part & jobs="$jobs $!"; done
failed=0; for j in $jobs; do wait $j || failed=1; done; exit $failed
