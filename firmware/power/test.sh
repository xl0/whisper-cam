#!/bin/sh
# SPDX-License-Identifier: MIT
# The behaviour against the circuit model, on the PC: test.sh [random runs, default 2500]
set -eu
here=$(dirname "$(readlink -f "$0")")
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cc -std=c11 -O2 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all \
    "$here/power.c" "$here/test.c" -lm -o "$out/test"
"$out/test" "$@"
