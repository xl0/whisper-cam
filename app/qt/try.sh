#!/bin/bash
# SPDX-License-Identifier: MIT
# Tries the screen on this PC, in a window on its X server, with the simulated camera and two leaks:
# builds wcamd here and wcam-ui in the Qt tree, starts both, stops wcamd with the window.
#   app/qt/try.sh [--sound] [wcam-ui options]        e.g. app/qt/try.sh --bezel
# Needs agent-loop/qt/setup.sh once, and what app/README.md "Build and run" needs for wcamd.
# --sound: let wcamd play what is listened to. Settings and captures stay in .local/qt/build/try/.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
tree=$repo/agent-loop/qt/run.sh
build=$repo/.local/qt/build
work=$build/try
audio=(--no-audio)
[ "${1:-}" = --sound ] && { audio=(); shift; }

mkdir -p "$work"
cmake -S "$repo/app" -B "$build/host-app" -G Ninja >"$work/build.log"
cmake --build "$build/host-app" --parallel 2 >>"$work/build.log" || { cat "$work/build.log"; exit 1; }
[ -f "$build/ui/build.ninja" ] ||
    "$tree" cmake -S /repo/app -B /build/ui -G Ninja -DWCAM_SERVICE=OFF -DWCAM_CLI=OFF -DWCAM_QT=ON
"$tree" ninja -C /build/ui -j2 wcam-ui
[ -f "$work/scene.wcr" ] ||
    python3 "$repo/host/sim.py" "$work/scene.wcr" --mics 128 \
        --source noise,-18,8,1.5,-30,22000,28000 --source noise,15,-10,1.5,-36,38000,44000

"$build/host-app/wcamd" --socket "$work/sock" --data "$work/data" --export "$work/usb" \
    --exporter "$here/export-in-tree.sh" --file "$work/scene.wcr" \
    --mics 128 --camera sim --sim "${audio[@]}" >"$work/wcamd.log" 2>&1 &
daemon=$!
trap 'kill $daemon 2>/dev/null; wait $daemon || true' EXIT
mkdir -p "$work/usb"
"$tree" --x11 /build/ui/qt/wcam-ui --socket /build/try/sock "$@"
