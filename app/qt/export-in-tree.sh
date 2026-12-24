#!/bin/bash
# SPDX-License-Identifier: MIT
# `wcamd --exporter` on a PC: a wcamd outside the Qt tree has wcam-ui inside it export a clip. The
# clip and the drive have to lie under .local/qt/build/ (the tree's /build).
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
build=$repo/.local/qt/build
[[ $1 == --export-clip && $2 == "$build"/* && $3 == "$build"/* ]] || { echo "error OUTSIDE THE QT TREE"; exit 1; }
exec "$repo/agent-loop/qt/run.sh" /build/ui/qt/wcam-ui "$1" "/build${2#"$build"}" "/build${3#"$build"}"
