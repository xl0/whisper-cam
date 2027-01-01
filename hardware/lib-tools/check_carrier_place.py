# SPDX-License-Identifier: MIT
"""Checks the carrier board's placement in the saved file: the module's pads against docs/radxa-cm5-footprint.csv, every part
inside the outline, heights per side and zone, nothing under the module, courtyards, screws, decoupling and ILM distances, and
an estimate of the fast pairs' lengths and crossings. No packages: `python3 hardware/lib-tools/check_carrier_place.py`.
Ends with exit code 1 if anything is marked `!`."""
import csv
import math
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
X1, Y1, X2, Y2, RAD = 64.0, 59.0, 236.0, 141.0, 3.0
MODULE_BOX = (122.0, 60.5, 178.0, 101.5)            # outline of the module as placed
MODULE_PARTS = {'MK1', 'XA1', 'XB1', 'XJ1'}
MID = (95.0, 205.0)                                  # behind these x the screen's electronics lie
FRONT_MAX, MID_MAX, BACK_MAX = 5.0, 1.0, 9.5
HEAD, SPARE = 2.5, 1.5                               # screw head radius, clearance round it
# height above the board, mm, by footprint name (datasheet or package's usual maximum)
HEIGHT = {
    'R_0402': 0.4, 'C_0402': 0.6, 'C_0603': 0.95, 'C_0805': 1.45, 'C_1206': 1.9, 'Fuse_0805': 1.0, 'Fuse_1206': 1.2,
    'CP_Elec_6.3x7.7': 7.7, 'CP_EIA-7343-31': 3.1, 'L_Changjiang_FXL0630': 3.0,
    'TI_RPW': 1.0, 'TI_RHL': 1.0, 'TSSOP-14': 1.2, 'TSOT-23-6': 1.0, 'QSOP-16': 1.75, 'SOIC-8': 1.75, 'SOT-363': 1.1,
    'SOT-23': 1.1, 'SOT-89': 1.6, 'D_SOD-523': 0.7, 'USON-10': 0.6, 'ST_UFQFPN': 0.6,
    'Crystal_SMD_3225': 0.8, 'Crystal_SMD_3215': 0.9,
    'JST_GH': 4.25, 'JST_XH_S8B': 6.1, 'FFC_40P': 3.6, 'FFC_22P': 1.0, 'VSSOP-8': 0.9, 'Transformer_CND_G2406S': 4.38, 'HDMI_A': 6.2, 'BoxHeader_2x05': 5.6, 'PinHeader_1x03': 0.0,
    'M.2_E': 3.2, 'SMT_Nut': 1.5, 'microSD_HRO': 1.9, 'BatteryHolder': 4.0, 'SW_Push': 1.5,
    'TestPoint_Keystone_5015': 1.8, 'TestPoint_Pad': 0.0, 'SolderJumper': 0.0, 'Fiducial': 0.0, 'MountingHole': 0.0,
    'CM5_Module_Outline': 0.0, 'DF40C': 1.5,
}
bad = []


def ok(cond, what):
    if not cond:
        bad.append(what)
    return cond


# ---------------------------------------------------------------- the file
def sexpr(text):
    stack = [[]]
    for t in re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text):
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[1:-1] if t[0] == '"' else t)
    return stack[0][0]


def all_(n, name):
    return [c for c in n if isinstance(c, list) and c and c[0] == name]


def one(n, name):
    return next(iter(all_(n, name)), None)


def turn(x, y, a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return x * c + y * s, -x * s + y * c


board = sexpr(open(f'{REPO}/hardware/carrier/carrier.kicad_pcb').read())
parts = {}
for f in all_(board, 'footprint'):
    tr = one(f, 'transform')                       # KiCad 11: the items' places are in the footprint's frame, the back's already mirrored
    (X, Y), A = map(float, one(tr, 'translate')[1:3]), float(one(tr, 'rotate')[1])
    A %= 360
    place = lambda x, y: tuple(v + o for v, o in zip(turn(float(x), float(y), A), (X, Y)))
    ref = next(p[2] for p in all_(f, 'property') if p[1] == 'Reference')
    side = 'F' if one(f, 'layer')[1] == 'F.Cu' else 'B'
    pads = []
    for p in all_(f, 'pad'):
        pat = one(p, 'at')
        size = one(p, 'size')
        w, h = float(size[1]), float(size[2])
        pa = float(pat[3]) if len(pat) > 3 else 0.0
        if round(pa) % 180 == 90:
            w, h = h, w
        net = one(p, 'net')
        pads.append(dict(n=p[1], kind=p[2], at=place(pat[1], pat[2]), w=w, h=h, net=net[-1] if net else ''))
    pts = []
    for kind in ('fp_line', 'fp_rect', 'fp_poly', 'fp_circle', 'fp_arc'):
        for s in all_(f, kind):
            if not one(s, 'layer')[1].endswith('.CrtYd'):
                continue
            if kind == 'fp_poly':
                pts += [place(*p[1:3]) for p in all_(one(s, 'pts'), 'xy')]
            elif kind == 'fp_circle':
                (cx, cy), (ex, ey) = place(*one(s, 'center')[1:3]), place(*one(s, 'end')[1:3])
                r = math.hypot(ex - cx, ey - cy)
                pts += [(cx - r, cy - r), (cx + r, cy + r)]
            elif kind == 'fp_rect':
                (a, b), (c, d) = one(s, 'start')[1:3], one(s, 'end')[1:3]
                pts += [place(a, b), place(a, d), place(c, b), place(c, d)]
            else:
                pts += [place(*one(s, k)[1:3]) for k in ('start', 'mid', 'end') if one(s, k)]
    if not pts:
        pts = [(q['at'][0] + i * q['w'] / 2, q['at'][1] + j * q['h'] / 2) for q in pads for i in (-1, 1) for j in (-1, 1)]
    box = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else (X, Y, X, Y)
    parts[ref] = dict(at=(X, Y), angle=A, side=side, lib=f[1].split(':')[-1], pads=pads, box=box)


def pad(ref, n):
    return next(q for q in parts[ref]['pads'] if q['n'] == str(n))


def overlap(a, b, gap=0.0):
    return a[0] < b[2] + gap - 1e-6 and b[0] < a[2] + gap - 1e-6 and a[1] < b[3] + gap - 1e-6 and b[1] < a[3] + gap - 1e-6


print(f'{len(parts)} footprints, {sum(p["side"] == "F" for p in parts.values())} front, {sum(p["side"] == "B" for p in parts.values())} back')

# ---------------------------------------------------------------- the module
chip = parts['MK1']['at']
angle = parts['MK1']['angle']
worst, count = 0.0, 0
for row in csv.DictReader(open(f'{REPO}/docs/radxa-cm5-footprint.csv')):
    if row['ref'].startswith('OUTLINE'):
        continue
    dx, dy = turn(float(row['x_mm']), float(row['y_mm']), angle)
    want = (chip[0] + dx, chip[1] + dy)
    if row['ref'].startswith('H'):
        got = min(parts['MK1']['pads'], key=lambda q: math.dist(q['at'], want))
    else:
        got = pad(row['ref'] + '1', row['pin'])
        w, h = float(row['w_mm']), float(row['h_mm'])
        if round(angle) % 180 == 90:
            w, h = h, w
        ok(abs(got['w'] - w) < 0.01 and abs(got['h'] - h) < 0.01, f'{row["ref"]} {row["pin"]}: pad {got["w"]} x {got["h"]}')
    worst = max(worst, math.dist(got['at'], want))
    count += 1
ok(worst < 0.005, f'module pads off the table by {worst:.3f} mm')
print(f'module: {count} pads and holes against the table, worst {worst:.4f} mm; chip at {chip[0]:.2f},{chip[1]:.2f}, turned {angle:g}')

# ---------------------------------------------------------------- outline
edge = [tuple(map(float, one(s, k)[1:3])) for kind in ('gr_line', 'gr_arc', 'gr_rect') for s in all_(board, kind)
        if one(s, 'layer')[1] == 'Edge.Cuts' for k in ('start', 'mid', 'end') if one(s, k)]
if ok(edge, 'no outline'):
    got = (min(p[0] for p in edge), min(p[1] for p in edge), max(p[0] for p in edge), max(p[1] for p in edge))
    ok(all(abs(a - b) < 0.01 for a, b in zip(got, (X1, Y1, X2, Y2))), f'outline is {got}')


def inside(x, y):
    if not (X1 - 1e-6 <= x <= X2 + 1e-6 and Y1 - 1e-6 <= y <= Y2 + 1e-6):
        return False
    cx, cy = min(max(x, X1 + RAD), X2 - RAD), min(max(y, Y1 + RAD), Y2 - RAD)
    return math.hypot(x - cx, y - cy) <= RAD + 1e-6


def corners(ref, b):
    if re.fullmatch(r'H\d', ref):                    # round: eight points on its circle
        (x, y), r = parts[ref]['at'], (b[2] - b[0]) / 2
        return [(x + r * math.cos(i * math.pi / 4), y + r * math.sin(i * math.pi / 4)) for i in range(8)]
    return [(x, y) for x in b[0::2] for y in b[1::2]]


out = [r for r, p in parts.items() if not all(inside(*c) for c in corners(r, p['box']))]
ok(not out, f'outside the outline: {" ".join(out)}')
print(f'inside the outline: {len(parts) - len(out)} of {len(parts)}')

# ---------------------------------------------------------------- heights
tally = {}
for ref, p in parts.items():
    h = next((v for k, v in HEIGHT.items() if p['lib'].startswith(k)), None)
    if not ok(h is not None, f'{ref}: no height for {p["lib"]}') or ref in MODULE_PARTS:
        continue
    b = p['box']
    zone = 'front' if p['side'] == 'F' else 'back middle' if b[2] > MID[0] and b[0] < MID[1] else 'back outside'
    limit = dict(front=FRONT_MAX, **{'back middle': MID_MAX, 'back outside': BACK_MAX})[zone]
    ok(h <= limit, f'{ref} ({p["lib"]}, {h} mm) in zone {zone}, {limit} mm')
    tally[zone] = max(tally.get(zone, (0, '')), (h, ref))
print('highest part:', ', '.join(f'{z} {h} mm ({r}; limit {dict(front=FRONT_MAX, **{"back middle": MID_MAX, "back outside": BACK_MAX})[z]})'
                               for z, (h, r) in sorted(tally.items())))

# ---------------------------------------------------------------- under the module, courtyards, holes through
under = [r for r, p in parts.items() if r not in MODULE_PARTS and p['side'] == 'F' and overlap(p['box'], MODULE_BOX)]
under += [r for r, p in parts.items() if r not in MODULE_PARTS and p['side'] == 'B'
          and any('thru' in q['kind'] and overlap((*q['at'], *q['at']), MODULE_BOX) for q in p['pads'])]
ok(not under, f'under the module: {" ".join(under)}')
print(f'under the module (front, and pins from the back): {len(under)}')
# Card: parts below it must stay under 1.0 mm (its underside lies 1.25 to 1.5 mm up)
s = parts['J901']['at']
card = (s[0] - 0.25, s[1] - 11, s[0] + 29.75, s[1] + 11)    # the slot's end is 1.75 mm behind the pegs (Lotes' section A-A), those at +1.5
tall = [r for r, p in parts.items() if p['side'] == 'F' and r not in ('J901', 'H901') and overlap(p['box'], card)
        and next(v for k, v in HEIGHT.items() if p['lib'].startswith(k)) > 1.0]
ok(not tall, f'over 1 mm under the Wi-Fi card: {" ".join(tall)}')
print(f'Wi-Fi card x {card[0]:.1f}..{card[2]:.1f} y {card[1]:.1f}..{card[3]:.1f}; parts over 1 mm under it: {len(tall)}')
nut = math.dist(parts['H901']['at'], (s[0] + 29.75, s[1]))   # half hole's middle at the card's end (M.2 specification, figure 39)
ok(nut < 0.1, f'nut {nut:.2f} mm from the card\'s end')

refs = sorted(parts)
clash = []
for i, a in enumerate(refs):
    for b in refs[i + 1:]:
        A, B = parts[a], parts[b]
        if {a, b} <= MODULE_PARTS:
            continue
        if A['side'] == B['side']:
            if overlap(A['box'], B['box']):
                clash.append(f'{a}/{b}')
        else:           # holes and their solder on one side, a body on the other
            for p, q in ((A, B), (B, A)):
                for h in p['pads']:
                    if 'thru' in h['kind'] and overlap((h['at'][0] - h['w'] / 2, h['at'][1] - h['h'] / 2, h['at'][0] + h['w'] / 2, h['at'][1] + h['h'] / 2), q['box']):
                        clash.append(f'{a}/{b} (hole)')
                        break
ok(not clash, f'on each other: {", ".join(sorted(set(clash)))}')
print(f'courtyards and through holes on each other: {len(set(clash))}')

# the camera head's plug: on the back, mouth to the lower edge, pin 1 (ground) at the higher x. Turned or numbered the other way, a cable
# from a Raspberry Pi would put 3.3 V on the head's ground
j = [q for q in parts['J13']['pads'] if q['n'] != 'MP']
tab = [q for q in parts['J13']['pads'] if q['n'] == 'MP']
ok(parts['J13']['side'] == 'B' and min(q['at'][1] for q in tab) > max(q['at'][1] for q in j), 'J13: mouth not down on the back')
ok(pad('J13', 1)['at'][0] > pad('J13', 22)['at'][0], 'J13: pin 1 is not at the higher x')

# ---------------------------------------------------------------- screws
screws = [(f'H{i}', parts[f'H{i}']['at']) for i in range(1, 7)] + [(f'MK1 hole {i + 1}', q['at']) for i, q in enumerate(parts['MK1']['pads'])]
least = (99, '')
for name, (x, y) in screws:
    for ref, p in parts.items():
        if ref == name or ref == 'MK1':
            continue
        b = p['box']
        d = math.hypot(x - min(max(x, b[0]), b[2]), y - min(max(y, b[1]), b[3]))
        least = min(least, (d - HEAD, f'{ref} at {name}'))
        ok(d >= HEAD + SPARE - 1e-3, f'{ref} is {d - HEAD:.2f} mm from the screw head at {name}')
print(f'screw heads: nearest part {least[0]:.2f} mm from a head\'s edge ({least[1]}); {SPARE} asked')


# ---------------------------------------------------------------- distances to pins
def gap(a, pin, net=True):
    """From the part's pad on the pin's net to the pin, centre to centre."""
    q = pad(*pin)
    mine = [p for p in parts[a]['pads'] if p['net'] == q['net']]
    if not ok(mine, f'{a} has no pad on the net of {pin[0]}.{pin[1]}'):
        return 0
    return min(math.dist(p['at'], q['at']) for p in mine)


NEAR = []       # (part, chip, pin, limit mm)
for n in (3, 4, 5):
    NEAR += [(f'C{n}03', f'U{n}01', 5, 3.0), (f'C{n}04', f'U{n}01', 6, 3.0), (f'C{n}01', f'U{n}01', 5, 5.0), (f'C{n}02', f'U{n}01', 5, 8.0),
             (f'C{n}06', f'U{n}01', 13, 3.0), (f'C{n}05', f'U{n}01', 9, 3.0), (f'L{n}01', f'U{n}01', 11, 8.0), (f'R{n}02', f'U{n}01', 1, 3.0),
             (f'C{n}11', f'U{n}01', 8, 3.0), (f'R{n}03', f'U{n}01', 8, 3.0)]
NEAR += [('R222', 'U501', 7, 3.0), ('R212', 'U401', 7, 3.0), ('R202', 'U301', 7, 3.0)]
for n, u in ((1, 'U11'), (2, 'U12')):
    NEAR += [(f'R1{n}4', u, 9, 3.0), (f'R1{n}5', u, 9, 3.0), (f'C1{n}2', u, 5, 3.0), (f'C1{n}1', u, 5, 5.0), (f'C1{n}3', u, 7, 3.0)]
NEAR += [('R134', 'U13', 9, 3.0), ('R135', 'U13', 9, 3.0), ('C132', 'U13', 5, 3.0), ('C131', 'U13', 5, 5.0)]
for n, u in ((5, 'U201'), (6, 'U202')):
    NEAR += [(f'R2{n}4', u, 9, 3.0), (f'R2{n}5', u, 9, 3.0), (f'C2{n}1', u, 5, 3.0), (f'C2{n}2', u, 7, 3.0)]
NEAR += [('C602', 'U601', 3, 3.0), ('C601', 'U601', 3, 4.0), ('C603', 'U601', 5, 3.0),
         ('C803', 'U801', 13, 4.0), ('C802', 'U801', 13, 5.0), ('C801', 'U801', 12, 4.0), ('Y801', 'U801', 16, 5.0),
         ('Y901', 'U902', 1, 5.0), ('C909', 'U902', 1, 6.0), ('C910', 'U902', 8, 3.0),
         ('C908', 'J902', 4, 5.0), ('C907', 'J902', 4, 7.0), ('D901', 'J902', 5, 5.0), ('D902', 'J902', 2, 5.0),
         ('C904', 'J901', 2, 6.0),
         ('C1003', 'T1001', 10, 6.0), ('C1004', 'T1001', 15, 3.0), ('C1005', 'T1001', 18, 3.0), ('C1006', 'T1001', 21, 3.0), ('C1007', 'T1001', 24, 3.0),
         ('R1001', 'J8', 14, 4.0), ('R1002', 'J8', 12, 4.0), ('C1001', 'J8', 14, 5.0), ('C1002', 'J8', 12, 5.0), ('R1003', 'J8', 5, 4.0),
         ('R1005', 'J8', 3, 4.0), ('C905', 'J901', 4, 6.0), ('C251', 'U201', 5, 3.0), ('C912', 'J901', 72, 3.0), ('C911', 'J901', 72, 6.0),
         ('C913', 'U901', 1, 5.0), ('C241', 'U204', 4, 3.0), ('R241', 'U204', 6, 3.0), ('R242', 'U204', 6, 3.0),
         ('C804', 'J4', 1, 4.0), ('C805', 'J6', 1, 4.0), ('C806', 'J7', 1, 4.0), ('C807', 'J9', 1, 5.0),
         ('C1102', 'J13', 22, 3.0), ('C1103', 'J13', 22, 3.0), ('R1102', 'J13', 17, 3.0), ('C1101', 'U1101', 1, 3.0), ('C1104', 'U1102', 2, 3.0), ('C1105', 'U1102', 7, 3.0),
         ('C1008', 'J8', 17, 8.0), ('C1009', 'J8', 17, 3.0), ('C1010', 'J8', 22, 6.0), ('C1011', 'J8', 22, 4.0)]
over, worst = [], {}
for a, chip_, pin, limit in NEAR:
    d = gap(a, (chip_, pin))
    kind = 'ILM' if pin == 9 and chip_ in ('U11', 'U12', 'U13', 'U201', 'U202') else 'other'
    worst[kind] = max(worst.get(kind, (0, '')), (d, f'{a} to {chip_}.{pin}'))
    if d > limit:
        over.append(f'{a} to {chip_}.{pin} {d:.1f} mm (limit {limit})')
ok(not over, f'far from the pin: {"; ".join(over)}')
print(f'near their pins: {len(NEAR) - len(over)} of {len(NEAR)}; farthest ILM resistor {worst["ILM"][0]:.2f} mm ({worst["ILM"][1]}), '
      f'farthest other {worst["other"][0]:.2f} mm ({worst["other"][1]})')

# ---------------------------------------------------------------- fast pairs: along the planned way, a bundle each
# way: points between the ends; each bundle's pairs are (stop, stop, ...), a stop being (part, pin+, pin-) with '/' for a series part
BUNDLES = {
    'HDMI (XB, over the module\'s top left, R80x, J3)': dict(way=[(139, 60.5), (122, 60.8), (117, 66)], pairs={
        'D2': [('XB1', 170, 172), ('R801/R802',), ('J3', 1, 3)], 'D1': [('XB1', 176, 178), ('R803/R804',), ('J3', 4, 6)],
        'D0': [('XB1', 182, 184), ('R805/R806',), ('J3', 7, 9)], 'CK': [('XB1', 188, 190), ('R807/R808',), ('J3', 10, 12)]}),
    'PCIe (XB to the Wi-Fi socket)': dict(way=[(166, 67), (177, 71)], pairs={
        'TX': [('XB1', 122, 124), ('C901/C902',), ('J901', 35, 37)], 'RX': [('XB1', 116, 118), ('J901', 41, 43)],
        'CLK': [('XB1', 110, 112), ('J901', 47, 49)]}),
    'camera head (XB to J13 on the back)': dict(way=[], pairs={
        'D0': [('XB1', 117, 115), ('J13', 3, 2)], 'D1': [('XB1', 123, 121), ('J13', 6, 5)], 'CK': [('XB1', 129, 127), ('J13', 9, 8)],
        'D2': [('XB1', 135, 133), ('J13', 12, 11)], 'D3': [('XB1', 141, 139), ('J13', 15, 14)]}),
    'Ethernet (XA, under the module, T1001, J8)': dict(way=[(150, 101.6), (126, 101.8), (110, 112)], pairs={
        'MDI0': [('XA1', 12, 10), ('T1001', 12, 11), ('T1001', 13, 14), ('J8', 2, 3)], 'MDI1': [('XA1', 4, 6), ('T1001', 9, 8), ('T1001', 16, 17), ('J8', 5, 6)],
        'MDI2': [('XA1', 11, 9), ('T1001', 6, 5), ('T1001', 19, 20), ('J8', 8, 9)], 'MDI3': [('XA1', 3, 5), ('T1001', 3, 2), ('T1001', 22, 23), ('J8', 11, 12)]}),
    'USB to the PC (XB, under the module, R70x, J2)': dict(way=[(157, 85), (140, 94), (118, 94), (92, 110)], pairs={
        'OTG': [('XB1', 105, 103), ('R703/R704',), ('J2', 8, 7)]}),
    'USB camera (XJ to J6)': dict(way=[(130, 88), (127, 93), (129, 120)], pairs={'CAM': [('XJ1', 63, 65), ('J6', 3, 2)]}),
    'USB hub upstream (XJ to U801)': dict(way=[(130, 85), (129, 92), (115, 92)], pairs={'UP': [('XJ1', 45, 47), ('U801', 11, 10)]}),
    'USB hub to Wi-Fi (under the module)': dict(way=[(118, 92), (135, 90), (170, 84), (178, 78)], pairs={'M2': [('U801', 4, 3), ('J901', 3, 5)]}),
    'USB hub to screen, keys, spare': dict(way=[], pairs={
        'TOUCH': [('U801', 8, 7), ('J4', 4, 3)], 'KEYS': [('U801', 6, 5), ('J7', 3, 2)], 'SPARE': [('U801', 2, 1), ('J9', 3, 2)]}),
}


def octi(a, b):
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)


def mean(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def segments_cross(a, b, c, d):
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


paths = {}
print('fast pairs, length along the planned way, and the two wires\' difference pad to pad:')
for name, b in BUNDLES.items():
    ends = {}
    lengths = []
    for pair, stops in b['pairs'].items():
        pts = []
        for s in stops:
            if len(s) == 1:
                r1, r2 = s[0].split('/')
                pts.append((mean([parts[r1]['at'], parts[r2]['at']]), None))
            else:
                p, n = pad(s[0], s[1])['at'], pad(s[0], s[2])['at']
                pts.append((mean([p, n]), (p, n)))
        line = [pts[0][0]] + list(b['way']) + [q for q, _ in pts[1:]]
        # series parts lie on the way: order all stops along it
        if len(pts) == 3:
            mid = pts[1][0]
            way = list(b['way'])
            k = min(range(len(way) + 1), key=lambda i: octi(([pts[0][0]] + way)[i], mid) + octi(mid, (way + [pts[2][0]])[i])
                    - octi(([pts[0][0]] + way)[i], (way + [pts[2][0]])[i]))
            line = [pts[0][0]] + way[:k] + [mid] + way[k:] + [pts[2][0]]
        lengths.append((pair, sum(octi(p, q) for p, q in zip(line, line[1:]))))
        paths[(name, pair)] = line
        ends[pair] = line
    # order within the bundle: the pairs' places across the way at both ends
    swaps = 0
    keys = list(ends)
    across = lambda line, first: (lambda p, q: (lambda ux, uy: ux * p[1] - uy * p[0])(q[0] - p[0], q[1] - p[1]))
    for i, a in enumerate(keys):
        for c in keys[i + 1:]:
            A, C = ends[a], ends[c]
            if 'screen, keys' in name:
                continue
            u0 = (A[1][0] - A[0][0], A[1][1] - A[0][1])
            u1 = (A[-1][0] - A[-2][0], A[-1][1] - A[-2][1])
            s0 = u0[0] * (C[0][1] - A[0][1]) - u0[1] * (C[0][0] - A[0][0])
            s1 = u1[0] * (C[-1][1] - A[-1][1]) - u1[1] * (C[-1][0] - A[-1][0])
            swaps += s0 * s1 < 0
    skews = []
    for pair, stops in b['pairs'].items():
        real = [s for s in stops if len(s) == 3]
        (a, ap, an), (c, cp, cn) = real[0], real[-1]
        skews.append(abs(octi(pad(a, ap)['at'], pad(c, cp)['at']) - octi(pad(a, an)['at'], pad(c, cn)['at'])))
    print(f'  {name}: ' + ', '.join(f'{p} {l:.0f}' for p, l in lengths) + f' mm; wires differ up to {max(skews):.1f} mm; pairs to swap over {swaps}')

crossings = []
names = list(BUNDLES)
for i, a in enumerate(names):
    for c in names[i + 1:]:
        n = max(sum(segments_cross(p, q, r, s) for p, q in zip(paths[(a, k)], paths[(a, k)][1:]) for r, s in zip(paths[(c, m)], paths[(c, m)][1:]))
                for k in BUNDLES[a]['pairs'] for m in BUNDLES[c]['pairs'])
        if n:
            crossings.append(f'{a.split(" (")[0]} x {c.split(" (")[0]}')
print(f'bundles that cross on the planned ways: {len(crossings)}' + (': ' + '; '.join(crossings) if crossings else ''))

# ---------------------------------------------------------------- ratsnest: the shortest tree of every net, straight
nets = {}
for p in parts.values():
    for q in p['pads']:
        if q['net'] and not q['net'].startswith('unconnected'):
            nets.setdefault(q['net'], []).append(q['at'])


def tree(pts):
    left, total = {i: math.dist(pts[0], pts[i]) for i in range(1, len(pts))}, 0.0
    while left:
        i = min(left, key=left.get)
        total += left.pop(i)
        for j in left:
            left[j] = min(left[j], math.dist(pts[i], pts[j]))
    return total


lengths = {n: tree(v) for n, v in nets.items() if n != 'GND'}
print(f'ratsnest without ground: {sum(lengths.values()) / 1000:.2f} m in {len(lengths)} nets; longest: '
      + ', '.join(f'{n} {l:.0f}' for n, l in sorted(lengths.items(), key=lambda x: -x[1])[:10]))

print('\n'.join('! ' + b for b in bad) if bad else 'all checks pass')
sys.exit(1 if bad else 0)
