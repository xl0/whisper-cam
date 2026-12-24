#!/bin/bash
# Runs a command in the tree of setup.sh: the repo read-only at /repo, .local/qt/build writable at
# /build, no network, a private /tmp.
#   run.sh [--net] COMMAND [ARG...]
# LP_NUM_THREADS (Mesa's software renderers) and OMP_NUM_THREADS are passed on, default 2.
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
q=$repo/.local/qt
[ -x "$q/root/usr/bin/cmake" ] || { echo "no tree in .local/qt/root: run agent-loop/qt/setup.sh" >&2; exit 1; }

net=()
[ "${1:-}" = --net ] && { net=(--share-net); shift; }
[ $# -gt 0 ] || { echo "usage: run.sh [--net] COMMAND [ARG...]" >&2; exit 2; }
# Render nodes only: with a card node, Qt's eglfs would try to drive the host's screens.
dri=()
for node in /dev/dri/renderD*; do [ -e "$node" ] && dri+=(--dev-bind "$node" "$node"); done
[ ${#dri[@]} -eq 0 ] || dri+=(--ro-bind /sys /sys)
mkdir -p "$q/build"

exec bwrap --unshare-all "${net[@]}" --die-with-parent \
    --ro-bind "$q/root" / --proc /proc --dev /dev --tmpfs /tmp "${dri[@]}" \
    --ro-bind "$repo" /repo --bind "$q/build" /build --chdir /build \
    --clearenv --setenv PATH /usr/bin:/usr/sbin:/usr/lib/qt6/bin:/usr/lib/qt6/libexec \
    --setenv HOME /tmp --setenv XDG_RUNTIME_DIR /tmp --setenv LANG C.UTF-8 \
    --setenv QT_QPA_PLATFORM offscreen \
    --setenv LP_NUM_THREADS "${LP_NUM_THREADS:-2}" --setenv OMP_NUM_THREADS "${OMP_NUM_THREADS:-2}" \
    "$@"
