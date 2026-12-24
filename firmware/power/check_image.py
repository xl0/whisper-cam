#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Static checks of the linked image (build.sh runs this): vector table, sizes, stack, and that the
first stores after reset are the ones that put the pack's eFuse SHDN pin low."""
import pathlib, re, struct, subprocess, sys

out = pathlib.Path(sys.argv[1])
image = (out / "power.bin").read_bytes()
listing = (out / "power.lst").read_text()
FLASH, RAM_END = 0x08000000, 0x20002000

def run(tool, *args):
    tool = subprocess.run(["clang", f"-print-prog-name={tool}"], check=True, capture_output=True, text=True).stdout.strip()
    return subprocess.run([tool, *args], check=True, capture_output=True, text=True).stdout

symbols = {name: int(at, 16) for at, _, name in (l.split() for l in
           run("llvm-nm", str(out / "power.elf")).splitlines() if len(l.split()) == 3)}
failed = []

def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)

table = struct.unpack("<48I", image[:192])
check(table[0] == RAM_END, f"initial stack pointer 0x{table[0]:08x}")
for slot, name in [(1, "Reset_Handler"), (2, "NMI_Handler"), (3, "Fault_Handler"), (15, "SysTick_Handler"),
                   (21, "EXTI0_1_Handler"), (44, "USART2_Handler")]:
    check(table[slot] == symbols[name] | 1, f"vector {slot} is {name}")
check(len(image) <= 62 * 1024, f"flash {len(image)} of {62 * 1024} bytes (settings page kept free)")
sizes = dict((l.split()[0], int(l.split()[1])) for l in run("llvm-size", "-A", str(out / "power.elf")).splitlines()
             if l.startswith("."))
ram = sum(sizes.get(s, 0) for s in (".data", ".bss", ".noinit"))

# stack: each function's frame from the compiler, the call graph from the listing
frames = {}
for su in out.glob("*.su"):
    for line in su.read_text().splitlines():
        where, size, _ = line.split("\t")
        frames[where.rsplit(":", 1)[1]] = int(size)
calls, body, name = {}, {}, None
for line in listing.splitlines():
    head = re.match(r"^[0-9a-f]+ <(\S+)>:", line)
    if head and not head[1].startswith("$"):
        name = head[1]
        calls[name], body[name] = set(), []
    elif name:
        body[name].append(line)
        target = re.search(r"\tbl?\t.*<([A-Za-z_]\w*)>", line)
        if target and target[1] != name:
            calls[name].add(target[1])
        check_indirect = re.search(r"\tblx\t", line)
        if check_indirect:
            failed.append(f"indirect call in {name}: the stack sum does not cover it")

def depth(f, seen=()):
    if f in seen:
        failed.append(f"recursion through {f}")
        return 0
    return frames.get(f, 0) + max((depth(c, seen + (f,)) for c in calls.get(f, ())), default=0)

handlers = ["SysTick_Handler", "EXTI0_1_Handler", "USART2_Handler"]
# one handler at a time (equal priority), then a fault on top; 32 + 4 bytes stacked per entry
stack = depth("Reset_Handler") + 36 + max(depth(h) for h in handlers) + sum(
    36 + depth(h) for h in ("Fault_Handler", "NMI_Handler"))
# an NMI from a flash read must return, not reset: its handler reads FLASH_ECCR (that it clears and
# returns is by reading only)
start = symbols["NMI_Handler"] - FLASH
check(struct.pack("<I", 0x40022018) in image[start:symbols["Fault_Handler"] - FLASH], "NMI_Handler looks at FLASH_ECCR")
check(stack <= 1024, f"stack at most {stack} of the 1024 reserved; static RAM {ram} of 8192")

# the first stores after reset: RCC_IOPENR, GPIOC BSRR = PC6 low, OTYPER, MODER
reset = run("llvm-objdump", "-d", "--disassemble-symbols=Reset_Handler", str(out / "power.elf"))
regs, stores = {}, []
for line in reset.splitlines():
    m = re.match(r"^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2,4} ){1,2}\s*(\S+)\s*(.*)", line)
    if not m:
        continue
    op, args = m[2], m[3]
    a = [x.strip(" []{}#") for x in args.split("<")[0].split("@")[0].split(",")]
    value = lambda x: regs.get(x) if x.startswith("r") or x == "lr" else int(x, 0)
    if op == "ldr" and a[1] == "pc":
        at = ((int(m[1], 16) + 4) & ~3) + (int(a[2], 0) if len(a) > 2 else 0)
        regs[a[0]] = struct.unpack("<I", image[at - FLASH:at - FLASH + 4])[0]
    elif op in ("ldr", "str"):
        base = value(a[1])
        addr = None if base is None else base + (value(a[2]) if len(a) > 2 else 0)
        if op == "str":
            stores.append((addr, value(a[0])))
            if len(stores) == 4:
                break
        else:
            regs[a[0]] = None
    elif op == "movs":
        regs[a[0]] = value(a[1])
    elif op in ("adds", "subs", "lsls", "orrs", "bics"):
        x, y = (value(a[0]), value(a[1])) if len(a) == 2 else (value(a[1]), value(a[2]))
        f = {"adds": lambda: x + y, "subs": lambda: x - y, "lsls": lambda: x << y,
             "orrs": lambda: x | y, "bics": lambda: x & ~y}[op]
        regs[a[0]] = None if x is None or y is None else f() & 0xFFFFFFFF
    elif op in ("bl", "b", "bne", "beq", "bhs", "blo"):
        break
    elif op != "push":
        regs[a[0]] = None
addresses = [s[0] for s in stores]
check(addresses == [0x40021034, 0x50000818, 0x50000804, 0x50000800]
      and stores[1][1] == 1 << 22,
      "first stores after reset: IOPENR, PC6 reset, PC6 open drain, PC6 output: "
      + " ".join(f"{a:#x}" if a is not None else "?" for a in addresses))
check(not failed, "no indirect calls or recursion")
sys.exit(1 if failed else 0)
