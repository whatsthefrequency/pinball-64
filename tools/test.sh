#!/bin/sh
# All tests, in five processes at once.
cd "$(dirname "$0")/.."; mkdir -p build
run() { python3 -m pytest -q -s -p no:cacheprovider tests -k "$2" > build/test_$1.txt 2>&1; code=$?; grep -v "^$\|^\.*$" build/test_$1.txt | tail -${LINES_EACH:-25}; return $code; }
run 1 "exactly" & a=$!; run 2 "whole_games and (0 or 1 or 2)" & b=$!; run 3 "whole_games and (3 or 4 or 5)" & c=$!; run 4 "not exactly and not whole_games and not multi" & d=$!; run 5 "multi" & e=$!
failed=0; for j in $a $b $c $d $e; do wait $j || failed=1; done; exit $failed
