# SPDX-License-Identifier: MIT
"""Placement of the carrier board: every part's place, from cells and fixed points, put on the open board.
In hardware/carrier: `kc py ../lib-tools/place_carrier.py`, then `kc save` and `check_carrier_place.py`.

KiCad mm, FRONT = parts side (faces the frame); user's x = 150 - x, case z = 133 + 100 - y. Board 172 x 82,
x 64..236, y 59..141. The script is how the placement was made; once somebody moves parts by hand, the board
file is the truth and this is only history."""
import math

X1, Y1, X2, Y2, R = 64.0, 59.0, 236.0, 141.0, 3.0
P = {}                      # ref: (x, y, angle, side, anchor): anchor 'o' footprint origin, 'c' middle of its courtyard


def put(ref, x, y, angle=0, side='F', anchor='c'):
    assert ref not in P, ref
    P[ref] = (x, y, angle % 360, side, anchor)


def turn(x, y, a):
    """A point turned by a, anticlockwise on the screen (y down), as KiCad counts."""
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return round(x * c + y * s, 4), round(-x * s + y * c, 4)


def cell(at, angle, parts):
    """parts: (ref, x, y, angle) about the cell's chip; the whole cell turned by angle and put at `at`."""
    for ref, x, y, a in parts:
        dx, dy = turn(x, y, angle)
        put(ref, at[0] + dx, at[1] + dy, a + angle)


# ---- the module: one rigid group, origin the chip's middle, XJ towards -x (user's right). Outline x 122..178, y 60.5..101.5
MODULE = (155.66, 77.01, 270)
for ref, (x, y) in {'MK1': (0, 0), 'XA1': (20.98, 8.13), 'XB1': (-13.08, 8.13), 'XJ1': (4.03, 29.68)}.items():
    dx, dy = turn(x, y, MODULE[2])
    put(ref, MODULE[0] + dx, MODULE[1] + dy, MODULE[2], anchor='o')

# ---- screws at the rim, fiducials
for ref, at in {'H1': (67.5, 62.5), 'H2': (232.5, 62.5), 'H3': (67.5, 137.5), 'H4': (232.5, 137.5), 'H5': (126.5, 137.5), 'H6': (173.5, 137.5)}.items():
    put(ref, *at)
put('FID1', 74, 61.5)
put('FID2', 224, 61.5)
put('FID3', 74.5, 129.5)

# ---- connectors. GH and XH: the mouth is +y of the footprint
for ref, x in {'J6': 80.5, 'J2': 96.5, 'J5': 114.0, 'J4': 137.0, 'J9': 149.5}.items():      # lower edge, mouths down
    put(ref, x, 137.75)
put('J7', 67.25, 97.0, 270)                 # left edge, mouth out
put('J10', 67.25, 122.0, 270)
put('J8', 228.4, 103.0, 0, 'B')             # array's ribbon: mouth out to the side, 9 mm
put('J1', 216.75, 134.7, 180, 'B')           # contact board: mouth down
put('J3', 70.45, 76.0, 90, 'B')             # HDMI to the screen: mouth out, 6.2 mm
put('J902', 72.0, 109.0, 90, 'B')           # microSD: card in from the board's edge
put('J11', 211.0, 98.0, 0, 'B')             # SWD
put('SW701', 85.5, 65.0, 0, 'B')            # maskrom
put('J12', 85.5, 73.0, 0, 'B')              # console, unfitted
put('BT901', 84.6, 92.5, 0, 'B')            # coin cell
put('C101', 210.5, 112.5, 0, 'B')           # bus bulk, 7.7 mm
put('C102', 210.5, 121.0, 0, 'B')
for i, ref in enumerate(['TP4', 'TP1', 'TP2', 'TP3', 'TP5', 'TP6', 'TP7', 'TP8', 'TP9', 'TP10', 'TP11', 'TP12', 'TP13']):
    slots = [(x, y) for y in (64.5, 70.0, 75.5, 81.0, 86.5) for x in (208.5, 220.5, 225.8)]   # clips; the nut lies at x 214
    put(ref, *slots[i], 0, 'B')

# ---- Wi-Fi: socket at 90 degrees, the card lies from x 184 to 214 towards +x, its nut under the far end
put('J901', 185.5, 73.0, 90)
put('H901', 215.25, 73.0)
put('C901', 178.98, 73.2, 0)
put('C902', 178.98, 74.4, 0)
put('C903', 184.0, 86.0, 0)
put('C904', 191.7, 81.5, 0)                # 3V3W at pins 2 and 4, under the card
put('C905', 191.7, 82.9, 0)
for i, ref in enumerate(['R903', 'R904', 'R908', 'R909']):
    put(ref, 178.98, 68.0 + 1.2 * i, 0)
put('R901', 188.0, 85.6, 0)
put('R902', 188.0, 86.8, 0)
put('R701', 179.2, 61.2, 0)                 # HDMI 5 V link, at XB 106


# ---- the three bucks, alike: chip at the origin, angle 0: PVIN left, PH right, FB and COMP below
def buck(n, at, u, cin1, cin2, c_pvin, c_vin, c_boot, c_ss, r_en, r_rt, l, cout, r_comp, c_comp, c_comp2, fb_top, fb_low):
    cell(at, 180, [(u, 0, 0, 0), (c_pvin, -2.9, -0.25, 90), (c_vin, -2.9, 1.75, 90), (cin1, -4.65, 0, 90), (cin2, -7.1, 0, 90),
                   (c_boot, 2.9, -1.45, 270), (c_ss, 2.9, 1.9, 270), (l, 8.55, -0.25, 0), (r_rt, -0.9, -3.45, 0),
                   (cout[0], 14.8, -2.3, 0), (cout[1], 14.8, -0.15, 0), (cout[2], 14.8, 2.0, 0),
                   (c_comp2, 1.25, 3.85, 270), (r_comp, 2.3, 3.85, 270), (c_comp, 3.35, 3.85, 270),
                   (fb_low, -0.6, 3.6, 270), (fb_top, -1.65, 3.6, 90), (r_en, 5.4, 4.25, 0)])


def bk(n):
    return dict(u=f'U{n}01', cin1=f'C{n}01', cin2=f'C{n}02', c_pvin=f'C{n}03', c_vin=f'C{n}04', c_ss=f'C{n}05', c_boot=f'C{n}06',
                cout=[f'C{n}07', f'C{n}08', f'C{n}09'], c_comp=f'C{n}10', c_comp2=f'C{n}11', r_en=f'R{n}01', r_rt=f'R{n}02',
                r_comp=f'R{n}03', l=f'L{n}01')


buck(5, (204.5, 92.3), **bk(5), fb_top='R221', fb_low='R222')      # 3V3W, next to the socket
buck(4, (204.5, 103.8), **bk(4), fb_top='R211', fb_low='R212')     # 5V
buck(3, (204.5, 116.5), **bk(3), fb_top='R201', fb_low='R202')     # VM
put('R223', 214.3, 90.0, 90)                # WIFI_PWR_EN into 3V3W's EN
put('JP201', 207.5, 110.0, 0)               # VM to 5 V: feedback link
put('R203', 210.6, 110.0, 0)

# ---- eFuses: chip at the origin, angle 0: IN left, OUT right; ILM's parts at its pin
def efuse(at, angle, u, c_in, c_dv, r_ilm, r_100k, left, extra=()):
    cell(at, angle, [(u, 0, 0, 0), (c_in, -0.6, -2.65, 90), (r_100k, 2.9, -1.4, 0), (r_ilm, 2.9, -0.3, 0), (c_dv, 2.9, 0.8, 0),
                     *left, *extra])


for n, u, x in ((1, 'U11', 221.5), (2, 'U12', 208.75)):
    efuse((x, 126.0), 90, u, f'C1{n}2', f'C1{n}3', f'R1{n}4', f'R1{n}5',
          [(f'R1{n}2', -2.9, -0.9, 180), (f'R1{n}1', -2.9, 0.2, 0), (f'R1{n}3', -2.9, 1.3, 0), (f'C1{n}1', -2.1, -3.3, 90)])
efuse((196.0, 126.0), 90, 'U13', 'C132', 'C133', 'R134', 'R135',
      [('R132', -2.9, -0.9, 180), ('R131', -2.9, 0.2, 0), ('R133', -2.9, 1.3, 0), ('C131', -2.1, -3.3, 90)],
      [('C134', 2.9, -2.5, 0), ('R136', -2.9, 2.4, 0), ('R137', -2.9, 3.5, 180), ('C141', 0.8, -3.45, 90)])
efuse((183.5, 103.6), 180, 'U202', 'C261', 'C262', 'R264', 'R265',
      [('R263', -2.9, -0.9, 180), ('R261', -2.9, 0.2, 0), ('R262', -2.9, 1.3, 0)])
efuse((183.5, 116.5), 180, 'U201', 'C251', 'C252', 'R254', 'R255',
      [('R253', -2.9, -0.9, 180), ('R251', -2.9, 0.2, 0), ('R252', -2.9, 1.3, 0)])
put('C263', 183.4, 109.9, 180)              # 5V, behind its eFuse
put('C253', 139.3, 108.4, 270)              # VM's two, under XA's VM pins
put('C254', 144.6, 108.4, 270)
put('JP202', 182.0, 122.0, 0)               # VM to 5 V: cut-off link
put('R256', 185.4, 122.0, 0)

# ---- clock for the bucks
put('U203', 216.6, 105.0, 270)
put('C230', 216.6, 99.8, 0)
put('R233', 216.6, 110.3, 0)

# ---- 2.2 V, top right, away from everything that listens
put('L201', 228.6, 82.0, 180)
put('U204', 221.0, 82.0, 0)
put('C241', 217.9, 82.0, 90)
put('C242', 227.0, 76.2, 0)
put('C243', 230.8, 76.2, 0)
put('R241', 221.7, 78.4, 0)
put('R242', 221.7, 85.6, 0)

# ---- the array's ribbon: series parts beside the header's pins (front; its body is on the back)
put('R1001', 231.5, 101.9, 180)
put('C1001', 231.5, 100.6, 180)
put('R1002', 231.5, 104.5, 180)
put('C1002', 231.5, 105.8, 180)
put('R1003', 231.5, 113.9, 180)
put('R1004', 231.5, 108.5, 180)

# ---- power MCU, lower middle
cell((168.0, 122.0), 0, [('U601', 0, 0, 0), ('C601', -4.5, -2.0, 180), ('C602', -4.5, -0.6, 180), ('C603', -4.5, 0.8, 180),
                         ('C630', -4.5, 2.2, 180), ('C620', -4.5, 3.6, 180), ('C621', 4.5, 3.6, 0), ('C622', 4.5, 2.0, 0),
                         ('R610', -2.0, 4.6, 270), ('R620', -2.0, 7.2, 270), ('C610', -2.0, 9.8, 270),
                         ('R611', 0.0, 4.6, 270), ('R621', 0.0, 7.2, 270), ('C611', 0.0, 9.8, 270),
                         ('R612', 2.0, 4.6, 270), ('R622', 2.0, 7.2, 270), ('C612', 2.0, 9.8, 270),
                         ('R638', -3.0, -4.5, 90), ('R639', -1.0, -4.5, 90), ('R640', 1.0, -4.5, 90), ('R641', 3.0, -4.5, 90),
                         ('R636', 4.5, -0.6, 0), ('R637', 4.5, -2.0, 0), ('R632', -4.5, 5.4, 180), ('R633', -4.5, 7.0, 180),
                         ('R630', 4.5, 5.4, 0), ('R631', 4.5, 7.0, 0), ('R635', -4.5, 8.8, 180)])
put('D101', 155.0, 118.5, 0)                # always-on supply
put('D102', 155.0, 123.0, 0)
put('U101', 155.0, 128.5, 0)
put('C142', 159.8, 127.0, 90)
put('C143', 159.8, 130.8, 90)
put('Q601', 134.5, 116.5, 0)                # power key, below XA 99
put('R634', 134.5, 119.5, 0)
put('JP601', 134.5, 112.3, 0)
put('R702', 149.6, 103.5, 0)                # GPIO_VREF link at XA 78

# ---- Ethernet and USB to the PC: series places in line
for i in range(8):
    put(f'R71{i + 1}', 109.5 + 1.3 * i, 131.0, 270)
put('R703', 119.6, 93.0, 90)                # unfitted links of the PC's pair to the hub's: where the two pairs leave the module
put('R704', 121.0, 93.0, 90)
put('D601', 72.5, 122.0, 90)

# ---- HDMI series places, in line, pairs from top (D2) to bottom (CK)
for i in range(8):
    put(f'R80{i + 1}', 113.0, 66.2 + 1.05 * i + 0.6 * (i // 2), 180)

# ---- USB hub, its crystal, the connectors' fuses
put('U801', 104.0, 90.0, 0)
put('Y801', 110.3, 85.0, 270)
put('C803', 109.0, 89.6, 0)
put('C802', 109.6, 88.3, 0)
put('C801', 109.0, 90.8, 0)
put('F801', 81.0, 72.0, 90)                 # HDMI 5 V
put('F802', 137.0, 132.0, 0)                # J4
put('F803', 80.5, 132.0, 0)                 # J6
put('F804', 73.0, 97.0, 90)                 # J7
put('F805', 149.5, 132.0, 0)                # J9

# ---- clock chip (front) and its cell (back, above)
cell((96.0, 75.0), 0, [('U902', 0, 0, 0), ('Y901', -6.4, -1.3, 90), ('C909', -6.4, 2.0, 270), ('C910', 4.9, -2.2, 270),
                       ('D903', 7.5, -1.2, 0), ('R907', 7.4, 1.7, 0), ('C906', 4.9, 1.0, 90)])

# ---- microSD: protection, switch and capacitors on the back beside the socket
put('D902', 81.3, 107.4, 0, 'B')
put('C908', 82.7, 110.2, 90, 'B')
put('D901', 81.3, 113.0, 0, 'B')
put('C907', 84.6, 110.2, 90, 'B')
put('R906', 81.3, 104.6, 0, 'B')
put('U901', 87.0, 110.2, 0, 'B')
put('R905', 87.0, 113.0, 0, 'B')

# ---- test pads: flat, on the back, in rows by what they belong to; names (the nets') printed under them
def row(y, x, pitch, *refs):
    for i, n in enumerate(refs):
        put(f'TP{n}', x + pitch * i, y, 0, 'B')


row(103.0, 170.4, 3.6, 36, 37, 38, 39, 29, 40, 41, 42, 25, 24)        # converters and rail eFuses
row(112.0, 174.0, 3.6, 26, 27, 28, 46, 47, 48, 49, 50, 51)            # the MCU's
row(125.0, 174.0, 3.6, 23, 32, 35, 22, 31, 34, 21, 30, 33)            # inputs: USB, battery B, battery A
row(112.0, 130.0, 3.6, 43, 44, 52, 53, 54, 59)                        # the module's
for n, at in {45: (188.0, 90.0), 55: (87.0, 117.5), 56: (98.0, 72.0), 57: (137.0, 128.0), 58: (80.5, 128.0)}.items():
    put(f'TP{n}', *at, 0, 'B')

# ---------------------------------------------------------------- onto the board
parts = {p.ref: p for p in pcb.parts()}
assert set(P) <= set(parts), sorted(set(P) - set(parts))
with pcb.edit('Carrier placement: sides') as e:
    for ref, (x, y, a, side, anchor) in P.items():
        if parts[ref].side != ('front' if side == 'F' else 'back'):
            e.flip(ref)
def middle(p):
    b = p.box()
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def turned(p, a):
    return abs((p.angle - a + 180) % 360 - 180) > 0.01


parts = {p.ref: p for p in pcb.parts()}
change = [r for r in P if turned(parts[r], P[r][2])]
if change:
    with pcb.edit('Carrier placement: angles') as e:
        for ref in change:
            e.move(ref, angle=P[ref][2])
moves = {}
for p in pcb.parts():
    if p.ref in P:
        x, y, _, _, anchor = P[p.ref]
        mx, my = middle(p) if anchor == 'c' else p.at
        if abs(x - mx) > 1e-3 or abs(y - my) > 1e-3:
            moves[p.ref] = (round(x - mx, 4), round(y - my, 4))
if moves:
    with pcb.edit('Carrier placement: places') as e:
        for ref, by in moves.items():
            e.move(ref, by=by)
assert len(P) == len(parts), sorted(set(parts) - set(P))

# ---------------------------------------------------------------- the silkscreen: names of chips, connectors, coils; nets at test points
NAMED = ('U', 'J', 'L', 'Y', 'S', 'Q', 'B')
with pcb.edit('Silkscreen: which names are seen') as e:
    for fp in pcb.api.get_footprints():
        ref = fp.reference_field.text.value
        want = ref.startswith(NAMED)
        # only what is wrong: after any write through the API, KiCad reports a solder jumper as differing from its library (harmless)
        if (fp.reference_field.visible, fp.value_field.visible) != (want, False):
            fp.reference_field.visible, fp.value_field.visible = want, False
            e.update(fp)
values = {fp.reference_field.text.value: fp.value_field.text.value for fp in pcb.api.get_footprints()}
tps = [(values[r], x, y, parts[r].lib.endswith('5015')) for r, (x, y, *_) in P.items() if r.startswith('TP')]
with pcb.edit('Silkscreen: net names at the test points') as e:
    e.remove([t for t in pcb.api.get_text() if t.value in {v for v, *_ in tps}])
    for name, x, y, clip in tps:                              # under the clips; up and down under the flat pads
        e.note(name, (x, y + (2.3 if clip else 1.3 + 0.42 * len(name))), layer='B.SilkS', size=0.8, angle=0 if clip else 90)
print(len(P), 'placed,', len(change), 'turned,', len(moves), 'moved')

# ---- words at the connectors, and the Wi-Fi card's outline
from kipy.board_types import BoardLayer as L, BoardRectangle
from kipy.geometry import Vector2
WORDS = [('PORT', 96.5, 132.2, 'F', 0), ('ETHERNET', 123.3, 131.5, 'F', 90), ('CAMERA', 80.5, 129.6, 'F', 0), ('SCREEN', 137.0, 129.6, 'F', 0),
         ('SPARE', 149.5, 129.6, 'F', 0), ('KEYS', 74.0, 101.0, 'F', 0), ('BUTTON', 75.0, 126.0, 'F', 0),
         ('ARRAY', 218.3, 107.0, 'B', 90), ('BATTERY B', 209.0, 126.8, 'B', 0), ('A', 224.0, 126.8, 'B', 0), ('HDMI SCREEN', 70.5, 86.5, 'B', 0),
         ('microSD', 72.0, 120.0, 'B', 0), ('SWD', 205.5, 98.0, 'B', 90), ('MASKROM', 93.5, 65.0, 'B', 0), ('whisper-cam carrier rev A', 150.0, 133.0, 'B', 0)]
with pcb.edit('Words at the connectors') as e:
    e.remove([t for t in pcb.api.get_text() if t.value in {w[0] for w in WORDS}])
    for text, x, y, side, angle in WORDS:
        e.note(text, (x, y), layer=f'{side}.SilkS', size=1.0, angle=angle)
with pcb.edit('Wi-Fi card outline') as e:
    e.remove([s for s in pcb.api.get_shapes() if s.layer == L.BL_Dwgs_User])
    r = BoardRectangle()
    r.layer = L.BL_Dwgs_User
    r.top_left, r.bottom_right = Vector2.from_xy(184_400_000, 62_000_000), Vector2.from_xy(214_400_000, 84_000_000)
    r.attributes.stroke.width = 150_000
    e.create(r)
    e.note('Wi-Fi card 22 x 30', (199.4, 73.0), layer='Dwgs.User', size=1.5)

with pcb.edit('Names where they cover nothing') as e:
    for fp in pcb.parts():
        if fp.ref in ('U301', 'U401', 'U501'):                 # no room beside them
            e.text(fp.ref, visible=False)
        elif fp.ref.startswith(NAMED):
            e.text(fp.ref, free=True)
