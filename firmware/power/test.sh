#!/bin/sh
# SPDX-License-Identifier: MIT
# The behaviour against the circuit model, on the PC: test.sh [random runs, default 2500]
# The random runs are split into parts that run side by side.
set -eu
here=$(dirname "$(readlink -f "$0")")
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cc -std=c11 -O2 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all \
    "$here/power.c" "$here/test.c" -lm -o "$out/test"
parts=8
each=$(( (${1:-2500} + parts - 1) / parts ))
pids=
i=0
while [ $i -lt $parts ]; do
    "$out/test" $each $((i * each)) > "$out/$i.log" 2>&1 &
    pids="$pids $!"
    i=$((i + 1))
done
failed=0
i=0
for pid in $pids; do
    wait "$pid" || failed=1
    cat "$out/$i.log"
    i=$((i + 1))
done
exit $failed
