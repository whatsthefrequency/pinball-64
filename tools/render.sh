#!/bin/sh
# Renders the table and the flippers, a part of the pictures in each of 5 Blenders. render.sh table: only the table, quicker
# render.sh depth: how far away everything is, for tools/hidden.py. Needed again after every change of the table or the camera
cd "$(dirname "$0")/.."; mkdir -p build; WHAT=$1
case "$WHAT" in
depth) WHAT=--depth; rm -f build/depth/*.png;;
table) rm -f build/frames/table/*.png;;
*) rm -f build/frames/table/*.png build/flippers/*.png;;
esac
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
one() { "$BLENDER" -b --python-exit-code 1 -P world/build_table.py -- --part $1/5 $WHAT > build/blender_$1.log 2>&1 || { tail -8 build/blender_$1.log; exit 1; }; }
jobs=""; for part in 0 1 2 3 4; do one $part & jobs="$jobs $!"; done
failed=0; for j in $jobs; do wait $j || failed=1; done; exit $failed
