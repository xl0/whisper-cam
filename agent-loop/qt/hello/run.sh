#!/bin/sh
# Builds hello in the tree and runs it headless; arguments go to hello.
#   agent-loop/qt/hello/run.sh --seconds 10 --shot /build/hello.png
set -e
run=$(dirname "$0")/../run.sh
[ -f "$(dirname "$0")/../../../.local/qt/build/hello/build.ninja" ] ||
    "$run" cmake -S /repo/agent-loop/qt/hello -B /build/hello -G Ninja
"$run" ninja -C /build/hello -j2
# Qt's eglfs without a display: no device integration, a dummy framebuffer device, Mesa's surfaceless EGL.
exec "$run" env QT_QPA_PLATFORM=eglfs QT_QPA_EGLFS_INTEGRATION=none QT_QPA_EGLFS_FB=/dev/null \
    EGL_PLATFORM=surfaceless QT_QPA_EGLFS_WIDTH=1280 QT_QPA_EGLFS_HEIGHT=800 \
    QT_QPA_EGLFS_PHYSICAL_WIDTH=173 QT_QPA_EGLFS_PHYSICAL_HEIGHT=108 QT_QPA_EGLFS_DISABLE_INPUT=1 \
    /build/hello/hello "$@"
