#!/bin/sh
# SPDX-License-Identifier: MIT
# Draws app/mockup.svg, the live screen with made-up content, from the interface's own code.
# Usage: app/mockup.sh BUILD_DIR
set -e
exec "$1/wcamctl" mock live "$(dirname "$0")/mockup.svg"
