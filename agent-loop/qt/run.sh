#!/bin/bash
# Runs a command in the tree of setup.sh: the repo read-only at /repo, .local/qt/build writable at
# /build, no network, a private /tmp.
#   run.sh [--net] [--x11] COMMAND [ARG...]
# --x11: for a window on this machine's X server ($DISPLAY): its socket and $XAUTHORITY are bound in
# and QT_QPA_PLATFORM is xcb. The command then has all of that X server: give it only what we trust.
# LP_NUM_THREADS (Mesa's software renderers) and OMP_NUM_THREADS are passed on, default 2.
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
q=$repo/.local/qt
[ -x "$q/root/usr/bin/cmake" ] || { echo "no tree in .local/qt/root: run agent-loop/qt/setup.sh" >&2; exit 1; }

net=()
[ "${1:-}" = --net ] && { net=(--share-net); shift; }
# X's shared memory needs the host's IPC namespace.
ipc=(--unshare-ipc)
x11=()
qpa=offscreen
if [ "${1:-}" = --x11 ]; then
    shift
    screen=${DISPLAY#:}
    screen=${screen%%.*}
    socket=/tmp/.X11-unix/X$screen
    [ -S "$socket" ] || { echo "no local X server: DISPLAY='${DISPLAY:-}'" >&2; exit 1; }
    ipc=()
    qpa=xcb
    x11=(--ro-bind "$socket" "$socket" --setenv DISPLAY "$DISPLAY")
    auth=${XAUTHORITY:-$HOME/.Xauthority}
    [ ! -f "$auth" ] || x11+=(--ro-bind "$auth" /tmp/.Xauthority --setenv XAUTHORITY /tmp/.Xauthority)
fi
[ $# -gt 0 ] || { echo "usage: run.sh [--net] [--x11] COMMAND [ARG...]" >&2; exit 2; }
# Render nodes only: with a card node, Qt's eglfs would try to drive the host's screens.
dri=()
for node in /dev/dri/renderD*; do [ -e "$node" ] && dri+=(--dev-bind "$node" "$node"); done
[ ${#dri[@]} -eq 0 ] || dri+=(--ro-bind /sys /sys)
mkdir -p "$q/build"

exec bwrap --unshare-user-try "${ipc[@]}" --unshare-pid --unshare-net --unshare-uts --unshare-cgroup-try \
    "${net[@]}" --die-with-parent \
    --ro-bind "$q/root" / --proc /proc --dev /dev --tmpfs /tmp "${dri[@]}" \
    --ro-bind "$repo" /repo --bind "$q/build" /build --chdir /build \
    --clearenv --setenv PATH /usr/bin:/usr/sbin:/usr/lib/qt6/bin:/usr/lib/qt6/libexec \
    --setenv HOME /tmp --setenv XDG_RUNTIME_DIR /tmp --setenv LANG C.UTF-8 \
    --setenv QT_QPA_PLATFORM "$qpa" "${x11[@]}" \
    --setenv LP_NUM_THREADS "${LP_NUM_THREADS:-2}" --setenv OMP_NUM_THREADS "${OMP_NUM_THREADS:-2}" \
    "$@"
