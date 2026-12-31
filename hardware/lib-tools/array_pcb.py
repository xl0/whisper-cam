# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The array board's start: layers, rules, outline, holes, and what stands at given places (docs/array-208.csv, docs/array-208-placement.csv,
docs/boards/array.md 1). In hardware/array: `kc sync`, then `kc py ../lib-tools/array_pcb.py`. Run once, on an empty board: it moves parts.

KiCad's front is the side with the parts; the tables are seen from the sound side: x = X0 - x, y = Y0 - y, angles negative."""
import math
import os

from kipy.board_types import BoardArc, BoardCircle, BoardLayer as L, BoardSegment
from kipy.geometry import Vector2
from kipy.project_types import NetClass, NetClassAssignments, NetClassPatternAssignment

X0, Y0, R_DISC, TAB_X, TAB_Y, CAMERA = 150, 100, 72.5, 60, -100, 16
HOLES = [(37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9), (55, -95), (-55, -95)]
repo = os.path.dirname(os.path.dirname(os.path.dirname(session.project)))
to = lambda x, y: (round(X0 - x, 3), round(Y0 - y, 3))
at = lambda p: Vector2.from_xy(round(p[0] * 1e6), round(p[1] * 1e6))
b = pcb.api

# --- 4 layers, 1.0 mm; prepreg assumed as for the test board
b.set_enabled_layers(4, [l for l in b.get_enabled_layers() if not L.Name(l).endswith('_Cu')])
s = b.get_stackup()
for l, (mm, er) in zip([l for l in s.layers if l.type == 2], ((0.0994, 4.1), (0.70, 4.6), (0.0994, 4.1))):
    l.thickness = l.dielectric.layers[0].thickness = round(mm * 1e6)
    l.dielectric.layers[0].epsilon_r = er
for l in s.layers:
    if l.type == 1:
        l.thickness = 35000 if l.layer in (L.BL_F_Cu, L.BL_B_Cu) else 15200
b.update_stackup(s)
rules = b.get_design_rules().rules
c = rules.proto.constraints
c.min_track_width.value_nm, c.min_clearance.value_nm, c.hole_clearance.value_nm = 100000, 100000, 200000
c.min_via_size.value_nm, c.min_through_drill.value_nm, c.min_resolved_spokes = 450000, 250000, 1
b.set_design_rules(rules)

# --- net classes: name, priority, track, clearance; via 0.45 / 0.25
project = b.get_project()
default = next(k for k in project.get_net_classes() if k.name == 'Default')
default.track_width, default.clearance, default.via_diameter, default.via_drill = 127000, 110000, 450000, 250000
classes = [default]
for name, priority, width in (('CLOCK', 1, 160000), ('RGMII', 2, 127000), ('MDI', 3, 127000), ('FEED', 4, 150000), ('SUPPLY', 5, 400000)):
    k = NetClass(proto=type(default.proto)())
    k.proto.CopyFrom(default.proto)
    k.proto.name, k.priority, k.track_width = name, priority, width
    if name == 'MDI':                                                   # 100 ohm over In1.Cu (kp, field solver)
        k.track_width, k.diff_pair_track_width, k.diff_pair_gap = 120000, 120000, 150000
    classes.append(k)
project.set_net_classes(classes)
assign = []
for name, patterns in {'CLOCK': '/B*/MCLK* CLKB* CLK24 CLK125', 'RGMII': 'TX* RX* PHY_RXC', 'MDI': 'MDI?_*', 'FEED': '/B*/VM*',
                       'SUPPLY': '5V 2V2 3V3* 2V5* 1V8_* 1V1 1V0'}.items():
    for pattern in patterns.split():
        a = NetClassPatternAssignment()
        a.pattern, a.netclass = pattern, name
        assign.append(a)
project.set_net_class_assignments(NetClassAssignments(pattern_assignments=assign))

# --- outline: disc with a tab; the camera's hole
corner = (TAB_X, -math.sqrt(R_DISC ** 2 - TAB_X ** 2))
line = [to(corner[0], corner[1]), to(TAB_X, TAB_Y), to(-TAB_X, TAB_Y), to(-corner[0], corner[1])]
with pcb.edit('Outline: disc of 145 mm with a tab, camera hole') as e:
    for p, q in zip(line, line[1:]):
        g = BoardSegment()
        g.layer, g.start, g.end = L.BL_Edge_Cuts, at(p), at(q)
        g.attributes.stroke.width = 50000
        e.create(g)
    g = BoardArc()
    g.layer, g.start, g.mid, g.end = L.BL_Edge_Cuts, at(line[-1]), at(to(0, R_DISC)), at(line[0])
    g.attributes.stroke.width = 50000
    e.create(g)
    g = BoardCircle()
    g.layer, g.center, g.radius_point = L.BL_Edge_Cuts, at((X0, Y0)), at((X0 + CAMERA / 2, Y0))
    g.attributes.stroke.width = 50000
    e.create(g)

# --- parts at given places
rows = [l.strip().split(',') for l in open(f'{repo}/docs/array-208.csv') if l[0] not in '#x']
planned = {}
for l in open(f'{repo}/docs/array-208-placement.csv'):
    f = l.strip().split(',')
    if l[0] not in '#r':
        planned[f[0]] = (float(f[2]), float(f[3]), float(f[4]))
mic = {i: 2 * int(r[5]) + 2 - int(r[6]) for i, r in enumerate(rows)}          # csv row -> number of MK and C
want = {}
for i, n in mic.items():
    want[f'MK{n}'], want[f'C{n}'] = planned[f'M{i}'], planned[f'CM{i}']
for k in range(52):
    want[f'R{k + 1}'], want[f'R{101 + k}'] = planned[f'RS{k}'], planned[f'LK{k}']
for k in range(13):
    want[f'U{k + 1}'], want[f'C{301 + k}'] = planned[f'U{k}'], planned[f'CB{k}']
for i, h in enumerate(HOLES):
    want[f'H{i + 1}'] = (*h, 0)
with pcb.edit(f'{len(want)} parts at their given places') as e:
    for ref, (x, y, a) in want.items():
        e.move(ref, to=to(x, y), angle=-a % 360)
# two-pin parts either way round: the supply or driving pad towards its pin. All parts are read once: each reading takes 0.2 s
parts = {p.ref: p for p in pcb.parts()}
pad = lambda ref, n: next(q for q in parts[ref].pads if q.number == n)
caps = [(f'C{n}', pad(f'MK{n}', '5')) for n in mic.values()] + [(f'C{301 + k}', pad(f'U{k + 1}', '6')) for k in range(13)]
own = lambda ref, net: next(q.at for q in parts[ref].pads if q.net == net)
turn = [ref for ref, goal in caps if math.dist(own(ref, goal.net), goal.at) > math.dist(own(ref, 'GND'), goal.at)]
OUT = '3857'                                    # LMK1C1104 Y0-Y3
for k in range(52):
    goal = pad(f'U{k // 4 + 1}', OUT[k % 4]).at
    if math.dist(pad(f'R{k + 1}', '1').at, goal) > math.dist(pad(f'R{k + 1}', '2').at, goal):
        turn.append(f'R{k + 1}')
with pcb.edit(f'{len(turn)} two-pin parts the other way round') as e:
    for ref in turn:
        x, y, a = want[ref]
        e.move(ref, to=to(x, y), angle=(180 - a) % 360)

# --- check, by the pads
parts = {p.ref: p for p in pcb.parts()}
far = [f'MK{n}' for i, n in mic.items() if math.dist(pad(f'MK{n}', '').at, to(float(rows[i][0]), float(rows[i][1]))) > 0.002]
caps = [(f'C{n}', pad(f'MK{n}', '5')) for n in mic.values()] + [(f'C{301 + k}', pad(f'U{k + 1}', '6')) for k in range(13)]
reach = [math.dist(own(ref, goal.net), goal.at) for ref, goal in caps]
print('ports not at their place:', far or 'none')
print(f"capacitor pad to pin 5 at most {max(reach[:208]):.2f} mm, to a buffer's pin 6 {max(reach[208:]):.2f} mm")
