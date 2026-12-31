# SPDX-License-Identifier: MIT
"""Compares the array board's schematic with the tables it must follow, not with the script that drew it:
docs/array-208.csv, docs/array-208-wiring.csv, the flat cable's connector J1 with the pin table of docs/boards/array-link.md, and the FPGA with what gateware/scripts/pins.py gives the
gateware. On the board: the room in front of J1 for the cable. A supply's net is called as the supply; a signal between sheets has a leading slash (`/PDM0`). In hardware/array: `kc py ../lib-tools/check_array.py`."""
import os
import re
import subprocess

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
    ok(net(ref, 'DATA') == f'/PDM{line}', f'{ref} data {net(ref, "DATA")}')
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
    ok([net(u, p) for p in ('1', '2', '4', '6')] == [f'/CLKB{b}', rail, 'GND', rail], f'{u}')
    ok(ends(f'C{301 + b}') == {rail, 'GND'}, f'C{301 + b}')

# J1, the flat cable: the pin table as the document has it
want = {}
for line in open(f'{repo}/docs/boards/array-link.md'):
    cells = [c.strip() for c in line.split('|')[1:-1]]
    if len(cells) != 4:
        continue
    for pins, signal in (cells[:2], cells[2:]):
        if not pins[:1].isdigit():
            continue
        lo, _, hi = pins.partition('-')
        numbers = list(range(int(lo), int(hi) + 1)) if hi else [int(n) for n in pins.split(',')]
        names = re.findall(r'`(\w+)`', signal) or [signal]
        if '+, -' in signal:
            names = [names[0] + '_P', names[0] + '_N']
        elif '-, +' in signal:
            names = [names[0] + '_N', names[0] + '_P']
        for n, name in zip(numbers, names if len(names) > 1 else names * len(numbers)):
            want[n] = name
ok(sorted(want) == list(range(1, 41)), f'the pin table of array-link.md gives {len(want)} of 40 pins')
for n, name in want.items():
    have = net('J1', str(n))
    if name.startswith('DBG'):                                   # through 33 ohm
        r = next((r for r in parts if r.startswith('R') and have in ends(r)), None)
        ok(r and parts[r][0].value == '33' and ends(r) == {have, f'/{name}'}, f'J1.{n} {name}: not through 33 ohm')
        continue
    full = f'/{name.replace("MDI", "LINE")}' if name.startswith('MDI') else f'/Config/H_{name}' if name in ('TCK', 'TMS', 'TDI', 'TDO') else \
        f'/Config/{name}' if name in ('nJTAG_EN', 'SCL', 'SDA') else f'{name}_CAR' if name in ('5V', '2V2') else name
    ok(have == full, f'J1.{n} is on {have}, the table says {name}')
ok(net('J1', 'MP') == 'GND', 'J1 fitting nails')
for pin, name in (('1', '0_P'), ('2', '0_N'), ('4', '1_P'), ('5', '1_N'), ('6', '2_P'), ('7', '2_N'), ('9', '3_P'), ('10', '3_N')):
    ok(net('U23', pin) == f'/Ethernet/MDI{name}', f'PHY pair pin {pin}')
# JTAG: the carrier through the '125 to the FPGA, test pads on the FPGA's side
for pad, name, inp, out in (('TP34', 'TCK', '2', '3'), ('TP35', 'TMS', '5', '6'), ('TP36', 'TDI', '9', '8'), ('TP37', 'TDO', '11', '12')):
    ok(net(pad, '1') == net('U22', out) == f'/{name}', f'{pad} {name}')

# FPGA: every ball the gateware uses, on the net of that name
lpf = subprocess.run(['python3', 'scripts/pins.py', '208', '--board', 'array'], cwd=f'{repo}/gateware', capture_output=True, text=True, check=True).stdout
NAMES = {'rgmii_txc': 'TXC', 'rgmii_tx_ctl': 'TXCTL', 'rgmii_rxc': 'RXC', 'rgmii_rx_ctl': 'RXCTL', 'phy_rst_n': 'PHYRSTB', 'phy_mdc': 'MDC', 'phy_mdio': 'MDIO',
         'led': 'LED', 'clk_osc': 'CLK24', 'clk125': 'CLK125', 'car_on': 'CAR_ON', 'uart_tx': 'UART_TX', 'uart_rx': 'UART_RX'}
SPARE = {f'DBG{i}' for i in range(4)} | {'CSSPIN', 'SN', 'MOSI', 'MISO', 'FIO2', 'FIO3', 'UART_TX', 'UART_RX', 'CAR_ON'}      # test pads; flash; `check_array_net.py`
used = set()
for port, ball in re.findall(r'LOCATE COMP "([^"]+)" SITE "([^"]+)"', lpf):
    m = re.fullmatch(r'(\w+)\[(\d+)\]', port)
    if port in NAMES:
        want = NAMES[port]
    elif m[1] == 'dbg':
        want = f'DBG{m[2]}'
    elif m[1] == 'pdm_d':
        want = f'PDM{m[2]}'
    elif m[1] == 'pdm_clk':
        want = f'FCLK{m[2]}'
    else:
        want = {'rgmii_txd': 'TXD', 'rgmii_rxd': 'RXD'}[m[1]] + m[2]
    used.add(ball)
    ok(net('U20', ball) == f'/{want}', f'ball {ball}: {net("U20", ball)}, the gateware has {port}')
ok(len(used) == 104 + 13 + 23, f'{len(used)} balls in the gateware')
for u in parts['U20']:
    for q in u.pins:
        if re.match(r'P[LRTB]\d', q.name) and q.number not in used and q.net.strip('/') not in SPARE:
            ok(q.net.startswith('unconnected'), f'ball {q.number} {q.name} is on {q.net}, the gateware does not use it')
for b in range(13):
    ok(ends(f'R{601 + b}') == {f'/FCLK{b}', f'/CLKB{b}'}, f'clock {b}')

# each clock buffer output through 47 nH to its net (docs/simulations/clock_lines): U1 has R1-R4, U2 R5-R8, ...
for b in range(13):
    for i, pin in enumerate(('3', '8', '5', '7')):
        r = f'R{4 * b + i + 1}'
        ok(ends(r) == {net(f'U{b + 1}', pin), f'/B{b}/MCLK{i}'} and (parts[r][0].value, parts[r][0].fields().get('LCSC')) == ('47nH', 'C27151'),
           f'{r}: not a 47 nH (C27151) between U{b + 1}.{pin} and /B{b}/MCLK{i}')

# the flat cable runs out of J1's mouth and lies over the board for 12 mm: nothing under it above 0.6 mm
FLAT = {'R_0402_1005Metric': 0.4, 'C_0402_1005Metric': 0.55, 'TestPoint_2Pads_SMD_P2.54mm': 0, 'Fiducial_1mm_Mask2mm': 0}     # mm; any other is higher
# (boxes are courtyards: 0.2 of margin at the sides, so that U23's beside the zone does not count)
j = pcb.part('J1')
mouth = j.at[1] + 2.67
ok(j.angle == 0 and abs(j.at[0] - 192) < 0.01, f'J1 at {j.at}, {j.angle}: the cable zone assumes mouth down at x 192')
for f in pcb.parts():
    x1, y1, x2, y2 = f.box()
    if f.ref != 'J1' and x2 > 181.2 and x1 < 203 and y2 > mouth and y1 < mouth + 12:
        ok(FLAT.get(f.lib.split(':')[1], 9) <= 0.6, f'{f.ref} ({f.lib}) in the cable zone of J1')

print(len(parts), 'parts;', 'wrong:' if bad else 'nothing wrong', *bad[:20])
