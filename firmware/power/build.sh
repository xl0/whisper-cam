#!/bin/sh
# SPDX-License-Identifier: MIT
# Build the image and check what can be checked without running it.
#   build.sh --ld PATH [--out DIR]     PATH: ld.lld, or rust-lld (given -flavor gnu)
set -eu
here=$(dirname "$(readlink -f "$0")")
ld=${LD_LLD:-ld.lld}
out=/tmp/power-fw
while [ $# -gt 0 ]; do
    case $1 in
        --ld) ld=$2; shift 2 ;;
        --out) out=$2; shift 2 ;;
        *) echo "usage: build.sh [--ld PATH] [--out DIR]" >&2; exit 2 ;;
    esac
done
case $(basename "$ld") in rust-lld) flavor="-flavor gnu" ;; *) flavor= ;; esac
mkdir -p "$out"
cflags="--target=thumbv6m-none-eabi -mcpu=cortex-m0plus -Os -std=c11 -ffreestanding -fno-builtin
    -ffunction-sections -fdata-sections -Wall -Wextra -Werror -fstack-usage"
clang $cflags -c "$here/power.c" -o "$out/power.o"
clang $cflags -c "$here/stm32g031.c" -o "$out/stm32g031.o"
"$ld" $flavor --gc-sections -T "$here/stm32g031.ld" -Map="$out/power.map" \
    "$out/power.o" "$out/stm32g031.o" -o "$out/power.elf"
"$(clang -print-prog-name=llvm-objcopy)" -O binary "$out/power.elf" "$out/power.bin"
"$(clang -print-prog-name=llvm-objdump)" -d "$out/power.elf" > "$out/power.lst"
python3 "$here/check_image.py" "$out"
