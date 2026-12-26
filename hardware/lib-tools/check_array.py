# SPDX-License-Identifier: MIT
"""Compares the array board's schematic with the tables it must follow, not with the script that drew it:
docs/array-208.csv, docs/array-208-wiring.csv. In hardware/array: `kc py ../lib-tools/check_array.py`."""
import os

repo = os.path.dirname(os.path.dirname(os.path.dirname(session.project)))
rows = [l.strip().split(',') for l in open(f'{repo}/docs/array-208.csv') if l[0] not in '#x']
wiring = {int(l.split(',')[0]): l.strip().split(',') for l in open(f'{repo}/docs/array-208-wiring.csv') if l[0].isdigit()}
parts = {}
for p in sch.parts():
    parts.setdefault(p.ref, []).append(p)
bad = []


def ok(right, what):
    if not right:
        bad.append(what)


def net(ref, pin):
    return next(q.net for u in parts[ref] for q in u.pins if pin in (q.number, q.name))


def ends(ref):
    return {net(ref, '1'), net(ref, '2')}


on = {}
for ref in parts:
    if ref[0] in 'RC':
        for n in ends(ref):
            on.setdefault(n, set()).add(ref)

# microphones: MK 2 line + 1 has SELECT high, 2 line + 2 low; clock, supply, capacitor
OUTPUT = {0: '3', 1: '8', 2: '5', 3: '7'}          # LMK1C1104 Y0-Y3
for row in rows:
    clock, line, select = (int(row[i]) for i in (4, 5, 6))
    ref, u = f'MK{2 * line + 2 - select}', f'U{clock // 4 + 1}'
    ok(int(wiring[line][1]) * 4 + int(wiring[line][2]) == clock, f'{ref}: the two tables differ')
    ok(net(ref, 'DATA') == f'PDM{line}', f'{ref} data {net(ref, "DATA")}')
    ok(net(ref, 'GND') == 'GND', f'{ref} ground')
    vdd = net(ref, 'VDD')
    ok(net(ref, 'SEL') == (vdd if select else 'GND'), f'{ref} select')
    ok(ends('C' + ref[2:]) == {vdd, 'GND'}, f'{ref} capacitor')
    out = net(u, OUTPUT[clock % 4])
    ok(ends(f'R{clock + 1}') == {out, net(ref, 'CLOCK')}, f'{ref} clock from {u}')
    rail = '1V8_A' if clock // 4 < 6 else '1V8_B'
    ok(ends(f'R{101 + clock}') == {vdd, rail}, f'{ref} supply link')
ok(len({net(f'MK{i}', 'VDD') for i in range(1, 209)}) == 52, 'supply groups')
ok(len({net(f'MK{i}', 'CLOCK') for i in range(1, 209)}) == 52, 'clock nets')
for b in range(13):
    u, rail = f'U{b + 1}', '1V8_A' if b < 6 else '1V8_B'
    ok([net(u, p) for p in ('1', '2', '4', '6')] == [f'CLKB{b}', rail, 'GND', rail], f'{u}')
    ok(ends(f'C{301 + b}') == {rail, 'GND'}, f'C{301 + b}')

print(len(parts), 'parts;', 'wrong:' if bad else 'nothing wrong', *bad[:20])
