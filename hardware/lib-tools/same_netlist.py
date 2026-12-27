#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Do two KiCad netlists join the same pins? Names of nets do not count.

    python3 same_netlist.py A.net B.net     # as `kc export netlist -o DIR` writes them

Equal if every net of the one joins just the set of pins of one net of the other; a pin alone counts too, so a pin that is
in one netlist only is a difference. Prints the differences; exit code 1 if there are any."""
import re
import sys

TOKEN = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+')


def parse(path):
    stack = [[]]
    with open(path, encoding="utf-8") as f:
        for t in TOKEN.findall(f.read()):
            if t == "(":
                stack.append([])
            elif t == ")":
                x = stack.pop()
                stack[-1].append(x)
            else:
                stack[-1].append(t[1:-1] if t[0] == '"' else t)
    return stack[0][0]


def kids(x, name):
    return [c for c in x if isinstance(c, list) and c and c[0] == name]


def nets(path):
    """{frozenset of (reference, pin number): net name}"""
    out = {}
    for net in kids(kids(parse(path), "nets")[0], "net"):
        pins = frozenset((kids(n, "ref")[0][1], kids(n, "pin")[0][1]) for n in kids(net, "node"))
        if pins:
            out[pins] = kids(net, "name")[0][1]
    assert out, f"{path}: no nets"
    return out


def key(pin):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", f"{pin[0]}.{pin[1]}")]


def show(pins):
    pins = sorted(pins, key=key)
    return " ".join(f"{r}.{p}" for r, p in pins[:12]) + (f" ... ({len(pins)} pins)" if len(pins) > 12 else "")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = (nets(p) for p in sys.argv[1:])
    only = [(sys.argv[i + 1], x[pins], pins) for i, (x, y) in enumerate(((a, b), (b, a))) for pins in x.keys() - y.keys()]
    for path, name, pins in sorted(only, key=lambda o: (o[0], o[1])):
        print(f"only in {path}: {name}: {show(pins)}")
    pins = sum(len(p) for p in a)
    if only:
        print(f"DIFFERENT: {len(only)} nets without a like")
        sys.exit(1)
    print(f"same: {len(a)} nets, {pins} pins; {sum(a[p] != b[p] for p in a)} nets under another name")


if __name__ == "__main__":
    main()
