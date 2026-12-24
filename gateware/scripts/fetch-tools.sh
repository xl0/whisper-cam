#!/bin/sh
# SPDX-License-Identifier: MIT
# Fetch the pinned OSS CAD Suite (Yosys, nextpnr, Verilator) into .local/tools/. Linux x64 only.
# Nothing is installed system-wide. About 0.7 GB to download, 2.5 GB unpacked.
set -eu
VERSION=2026-12-23
FILE=oss-cad-suite-linux-x64-20261223.tgz
SHA256=61ba759820e44f4d9abe73251e4625e977bcba0f0541a8f0b4e77c05ee4ab4db
URL=https://github.com/YosysHQ/oss-cad-suite-build/releases/download/$VERSION/$FILE

root=$(cd "$(dirname "$0")/../.." && pwd)
tools=$root/.local/tools
mkdir -p "$tools/download"
[ -f "$tools/download/$FILE" ] || {
    curl -fL --retry 3 -o "$tools/download/$FILE.part" "$URL"
    mv "$tools/download/$FILE.part" "$tools/download/$FILE"
}
echo "$SHA256  $tools/download/$FILE" | sha256sum -c -
[ "$(cat "$tools/oss-cad-suite/PINNED" 2>/dev/null)" = "$VERSION" ] && exit 0
rm -rf "$tools/oss-cad-suite"
tar -xzf "$tools/download/$FILE" -C "$tools"
echo "$VERSION" > "$tools/oss-cad-suite/PINNED"
