#!/bin/sh
# Screenshot after N million cycles (1M = about a second): vice.sh out.png Mcycles [extra x64sc options]
# CRT = cartridge (default build/pinball.crt), or "none"
out=$1; mc=$2; shift 2
cd "$(dirname "$0")/.."
: "${CRT:=build/pinball.crt}"; [ "$CRT" = none ] || set -- -cartcrt "$CRT" "$@"
export XDG_DATA_DIRS="/opt/homebrew/share:$XDG_DATA_DIRS"   # GTK settings, needed by some terminals
# +easyflashcrtwrite: or VICE rewrites the .crt when it exits
# exec: callers stop the emulator through this process
exec x64sc -default -pal +easyflashcrtwrite -warp -sounddev dummy -VICIIborders 0 -VICIIpalette colodore -VICIIfilter 0 \
  -limitcycles "${mc}000000" -exitscreenshot "$out" "$@" > "$out.log" 2>&1
