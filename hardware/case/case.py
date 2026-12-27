# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The whole camera as a FreeCAD model: shell, frame, grip, and blocks of the true size for what goes in. First shape, to judge
size, places and balance; not for printing. In hardware/case:

    freecadcmd case.py          (FreeCAD 0.21; writes case.FCStd, case.step and, for pictures, OUT/*.obj)
    freecad live.py             a window that shows case.FCStd and follows each new state; a slider pulls it apart
    apart.py                    the exploded picture with names, docs/img/case-apart.png

mm. Y from the front (0: the front plate's face) towards the user, Z up from the front body's bottom. **The code below counts x to the
user's right; with Y towards them that is a left-handed frame, so everything is mirrored once, at the end of the list: in the model
and its files X points to the user's LEFT.** The carrier board is the real one (carrier.brep, by boards.py).
Prints: parts that touch where they must not, weight, the centre of gravity and what it rests on when laid on its back."""
import math
import os
import sys
import time

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
OUT = os.environ.get('OUT', os.path.join(HERE, 'out'))
REPO = os.path.dirname(os.path.dirname(HERE))

T0 = time.time()
step = lambda what: print(f'  {time.time() - T0:5.1f} s  {what}', flush=True)

# ---- the shape
H, WALL = 190, 2.5                                   # height of the front body
NOSE_W, NOSE_D, NOSE_R, NOSE_R2 = 162, 43, 50, 14    # front body: width, depth, radius of its upper and lower corners
BACK_W, D, BACK_Z, BACK_R = 232, 67, 28, 20          # back body with the screen: width, where it ends, from Z = BACK_Z up
FRAME, FRAME_D = 1.5, 16                             # aluminium frame between them: thickness, how deep its rim is
ZC = 107                                             # array centre, camera
SCREEN_Z = H - 7 - 59.5                              # middle of the screen
GRIP_L, TILT = 112, 5                                # grip: length below the body, degrees leaning towards the user
REST = 6                                             # the corners stand proud of the screen's side: it is laid down on them
CELL = (70.8, 20.6, 38.4)                            # camcorder battery NP-F550, 7.2 V; two, one above the other
PACK = (72, 22, 78.4)                                # room for both

# ---- helpers
def rrect(w, h, r, x=0, z=0, y=0, r2=None):
    """Face in the XZ plane, middle of its lower edge at x, z; r upper, r2 lower corners."""
    r2 = r if r2 is None else r2
    a, b = x - w / 2, x + w / 2
    k = 1 - math.sqrt(.5)
    P = lambda px, pz: V(px, y, pz)
    e = [Part.makeLine(P(a + r2, z), P(b - r2, z)), Part.Arc(P(b - r2, z), P(b - r2 * k, z + r2 * k), P(b, z + r2)).toShape(),
         Part.makeLine(P(b, z + r2), P(b, z + h - r)), Part.Arc(P(b, z + h - r), P(b - r * k, z + h - r * k), P(b - r, z + h)).toShape(),
         Part.makeLine(P(b - r, z + h), P(a + r, z + h)), Part.Arc(P(a + r, z + h), P(a + r * k, z + h - r * k), P(a, z + h - r)).toShape(),
         Part.makeLine(P(a, z + h - r), P(a, z + r2)), Part.Arc(P(a, z + r2), P(a + r2 * k, z + r2 * k), P(a + r2, z)).toShape()]
    return Part.Face(Part.Wire(e))


def slab(w, h, r, y0, y1, **kw):
    return rrect(w, h, r, y=y0, **kw).extrude(V(0, y1 - y0, 0))


def box(w, d, h, x, y, z):
    """Middle of w at x; from y and z on."""
    return Part.makeBox(w, d, h, V(x - w / 2, y, z))


def rounded(s, r, which):
    return s.makeFillet(r, [e for e in s.Edges if which(e.BoundBox)])


def rrect_xy(w, d, r, y, z):
    f = rrect(w, d, r, z=-d / 2)
    f.rotate(V(0, 0, 0), V(1, 0, 0), -90)
    f.translate(V(0, y, z))
    return f


def cyl(r, y0, y1, x, z):
    return Part.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def rim(shape, y):
    """Edges that lie wholly at this depth."""
    return [e for e in shape.Edges if abs(e.BoundBox.YMin - y) < .01 and abs(e.BoundBox.YMax - y) < .01]


def oval(w, d, y, z, n=2.6):
    """A rounded cross-section of the grip."""
    pts = [V(math.copysign(abs(math.cos(t)) ** (2 / n), math.cos(t)) * w / 2, y + math.copysign(abs(math.sin(t)) ** (2 / n), math.sin(t)) * d / 2, z)
           for t in (2 * math.pi * i / 28 for i in range(28))]
    s = Part.BSplineCurve()
    s.interpolate(pts, PeriodicFlag=True)
    return Part.Wire(s.toShape())


# ---- the shell
nose = slab(NOSE_W, H, NOSE_R, 0, NOSE_D, r2=NOSE_R2)
nose = nose.makeFillet(3, rim(nose, 0))
def back_body(less, y0, y1):
    """The back body's outside, or a hollow `less` inside it, between two depths."""
    s = slab(BACK_W - 2 * less, H - BACK_Z - 2 * less, BACK_R - less, NOSE_D + less, D + 20, z=BACK_Z + less)
    s = s.makeChamfer(6, rim(s, NOSE_D + less))
    return s.common(Part.makeBox(600, y1 - y0, 600, V(-300, y0, -300)))
back = back_body(0, NOSE_D, D)
back = back.makeFillet(3.5, rim(back, D))
chin = slab(134, 66, 16, -4.5, 4, z=2, r2=12).cut(cyl(78.5, -6, 5, 0, ZC))
chin = chin.makeChamfer(2.2, rim(chin, -4.5))
GY = 37                                              # the grip's middle at the body
lean = math.tan(math.radians(TILT))
at = lambda z: GY - z * lean                         # z below 0: towards the user
grip = Part.makeLoft([oval(w, d, at(z) + dy, z) for w, d, dy, z in
                      ((58, 60, -2, 3), (46, 53, 0, -9), (35, 45, 2, -25), (36, 47, 1, -52), (35, 45, 0, -80), (38, 49, 0, -GRIP_L + 10), (33, 43, 0, -GRIP_L + 2), (22, 30, 0, -GRIP_L))], True)
pod = Part.makeLoft([oval(w, d, y, z) for w, d, y, z in ((36, 30, 45, -16), (45, 36, 45, 2), (47, 36, 46, BACK_Z + 4))], True)     # thumb's place, behind the grip's top
handle = grip.fuse(pod).cut([nose, back]).removeSplitter()

step('outside')
hollow = slab(NOSE_W - 2 * WALL, H - 2 * WALL, NOSE_R - WALL, WALL, NOSE_D - WALL, z=WALL, r2=NOSE_R2 - WALL)
hollow = hollow.fuse([slab(NOSE_W - 20, H - BACK_Z - 24, NOSE_R - 10, NOSE_D - 4, NOSE_D + 1, z=BACK_Z + 12, r2=8),      # closed by the frame
                      slab(122, 60, 6, -4.5 + 1.8, 5, z=5, r2=6).cut(cyl(81, -6, .9, 0, ZC))])
well = Part.makeLoft([oval(w, d, at(z) + dy, z) for w, d, dy, z in ((30, 40, 0, 6), (27, 36, 2, -24), (28, 38, 1, -52), (27, 37, 0, -80), (22, 32, 0, -GRIP_L + 8))], True)
wire_way = box(28, 26, 8, 0, 8, -3)                  # from the body into the grip
front = nose.fuse(chin).removeSplitter().cut([hollow, wire_way, cyl(75.6, -1, 4, 0, ZC)])
BX, BY, BZ = -40, 17.6, 9.2                         # battery: its middle, front, bottom. It goes in from the user's left
hatch = box(20, PACK[1] + 1, PACK[2] + 1.2, -NOSE_W / 2, BY - .5, BZ - .6)
door, front = front.common(hatch), front.cut(hatch)
FS = NOSE_D + FRAME_D
slots = [box(46, 9, 12, -30, NOSE_D - 2, BACK_Z + 14), box(24, 9, 12, 42, NOSE_D - 2, BACK_Z + 14)]      # cables: array, battery; Ethernet, camera
frame = back_body(0, NOSE_D, FS).cut([back_body(FRAME, NOSE_D, FS), *slots])
bezel = back.common(Part.makeBox(600, 100, 600, V(-300, FS, -300))).cut([back_body(WALL, FS - 1, D - WALL),
    slab(194.6, 119.6, 2, D - 1.4, D + 1, z=SCREEN_Z - 59.8), slab(186, 116, 1, D - 6, D, z=SCREEN_Z - 58)])
handle = handle.cut([well, slab(26, 20, 4, 30, 48, z=2)])
bumpers = [cyl(32, NOSE_D + 5, D + REST, sx * (BACK_W / 2), z) for sx in (-1, 1) for z in (BACK_Z, H)]
ring = slab(BACK_W + 5, H - BACK_Z + 5, BACK_R + 2.5, NOSE_D + 8, D + REST, z=BACK_Z - 2.5).cut([back, slab(BACK_W - 7, H - BACK_Z - 7, BACK_R - 3.5, D - 5, D + 9, z=BACK_Z + 3.5)])
bumpers = [ring.common(b) for b in bumpers]

step('shell')

# ---- what goes in: (name, shape, colour, grams; None: by volume, 1.0 g/cm3 printed shell)
rows = [[float(v) for v in l.split(',')] for l in open(f'{REPO}/docs/array-208.csv') if l[0] not in '#x']
mics = [(-r[0], ZC + r[1]) for r in rows]
SCREWS = [(37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9)]
B = 1.0                                              # the array board's sound side: behind plate 0.5, mesh 0.1, gasket 0.3
plate = cyl(75, .1, .6, 0, ZC).cut(cyl(9, 0, 1, 0, ZC)).cut(Part.makeCompound([cyl(1.25, 0, 1, x, z) for x, z in mics]))
screws = Part.makeCompound([cyl(1.9, -.9, .1, -x, ZC + z) for x, z in SCREWS])
step('plate')
board = cyl(72.5, B, B + 1, 0, ZC).fuse(box(120, 1, 60, 0, B, ZC - 100)).cut(cyl(8, 0, 3, 0, ZC))
k = lambda kx, ky: (kx - 150, ZC + 100 - ky)         # KiCad's place on the array board
def on_board(w, h, high, kx, ky, turn=0):
    x, z = k(kx, ky)
    s = box(w, high, h, x, B + 1, z - h / 2)
    s.rotate(V(x, 0, z), V(0, 1, 0), turn)
    return s
keys = [box(12, 5, 12, x, D - 2, SCREEN_Z + z - 6) for x in (-106, 106) for z in (40, 20, 0, -20, -40)] + \
       [box(12, 5, 12, x, D - 2, SCREEN_Z - 69 - 6) for x in (-60, -30, 0, 30, 60)]
keys = [rounded(s, 1.5, lambda b: b.YLength > 4) for s in keys]
pins = [box(.6, 3, .6, *k(104.7 + 2.54 * i, y)[:1], B - 3, k(0, y)[1] - .3) for i in range(10) for y in (187.46, 190)] + \
       [box(14, 2.8, 14, k(192, 0)[0], B - 2.8, k(0, 187)[1] - 7)]
HY = -26
trig = at(HY) + 2 - 22.5
step('parts')
GREY, DARK, BLACK, GREEN, STEEL, ALU, KEY, GOLD = (.72, .73, .72), (.19, .20, .22), (.08, .08, .09), (.07, .30, .18), (.74, .75, .77), (.70, .71, .73), (.34, .36, .39), (.8, .65, .25)
IN = NOSE_D + FRAME                                  # the frame's inside: the computer module is pressed against it
P = [
    ('front shell', front, GREY, None), ('battery door', door, DARK, None), ('frame', frame, ALU, None), ('back shell', bezel, GREY, None), ('handle', handle, DARK, None),
    ('bumpers left', Part.makeCompound(bumpers[:2]), (.13, .13, .14), None), ('bumpers right', Part.makeCompound(bumpers[2:]), (.13, .13, .14), None),
    ('front plate', plate, (.42, .44, .47), 58), ('screws', screws, STEEL, 2), ('array board', board, GREEN, 55),
    ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, B + 1, z - 1) for x, z in mics]), (.9, .9, .88), 8),
    ('array connectors', Part.makeCompound([on_board(34, 9.9, 15, 116, 188.7), on_board(18.4, 21.6, 13.3, 192, 189.4), on_board(13, 7, 6, 108, 180), *pins]), BLACK, 25),
    ('array chips', Part.makeCompound([on_board(14, 14, 1.6, 150, 184, 45), on_board(5, 5, 1, 172, 176)]), DARK, 3),
    ('camera', box(38, 1.6, 38, 0, 24, ZC - 19).fuse([cyl(7, .2, 24.5, 0, ZC), box(20, 14, 20, 0, 10, ZC - 10), box(12, 8, 6, 0, 25.6, ZC - 12)]), DARK, 35),
    ('lens', cyl(5.5, -.4, .3, 0, ZC), (.12, .12, .28), 1),
    ('heat pad', box(24, .9, 24, -5.7, IN, 144), (.85, .55, .65), 3),
    ('screen', slab(194, 119, 1.5, D - 1.3, D - .2, z=SCREEN_Z - 59.5), BLACK, 250),
    ('screen picture', box(172.2, .1, 107.6, 0, D - .2, SCREEN_Z - 53.8), (.10, .16, .30), 1),
    ('screen electronics', box(184, 4, 114.6, 0, D - 5.4, SCREEN_Z - 57.3).fuse(box(110, 8.6, 74, 0, D - 14, SCREEN_Z - 37)), DARK, 155),
    ('keys', Part.makeCompound(keys), KEY, 12), ('key board', Part.makeCompound([box(15, 1.6, 106, s * 104.5, D - 5, SCREEN_Z - 53) for s in (-1, 1)] + [box(150, 1.6, 14, 0, D - 5, SCREEN_Z - 76)]), GREEN, 30),
    ('knobs', Part.makeCompound([cyl(8, D - .2, D + REST - 1.5, s * 100, SCREEN_Z - 69) for s in (-1, 1)] + [cyl(6, D - 7, D - 2.6, s * 100, SCREEN_Z - 69) for s in (-1, 1)]), DARK, 20),
    ('trigger', rounded(box(13, 13, 27, 0, trig - 8, HY - 13), 3, lambda b: b.XLength > 11), (.95, .45, .10), 5),
    ('stick', cyl(8, 61, 64.5, -8, 12).fuse(cyl(6, 64.5, 68, -8, 12)), BLACK, 8), ('select key', cyl(4.5, 61, 65.5, 10, 12), (.95, .45, .10), 2),
    ('power button', cyl(6, D - 6, D + 2, 78, BACK_Z + 11), (.75, .75, .78), 8), ('lights', Part.makeCompound([cyl(1.6, D - 5, D + .6, x, BACK_Z + 11) for x in (56, 64)]), (.85, .25, .1), 1),
    ('batteries', Part.makeCompound([rounded(box(*CELL, BX, BY + .7, BZ + .3 + i * 39.4), 1.5, lambda b: b.XLength > 60) for i in (0, 1)]), (.16, .16, .17), 200),
    ('battery contacts', box(5, 18, 74, BX + PACK[0] / 2 + 2.6, BY + 2, BZ + 2), (.8, .65, .25), 8),
]
P.append(('tripod thread', Part.makeCylinder(4.5, 7, V(48, 26, -.2)).cut(Part.makeCylinder(3.1, 8, V(48, 26, -.5))), GOLD, 3))
P.append(('USB-C', box(3, 9.5, 3.6, NOSE_W / 2 - 1, 22, 46), BLACK, 1))
strap = [Part.makeTorus(7, 2, V(s * (BACK_W / 2 + 4), NOSE_D + 9, H - 40), V(0, 1, 0)) for s in (-1, 1)]
P += [('strap ring left', strap[0], STEEL, 10), ('strap ring right', strap[1], STEEL, 10)]

# ---- from here on X points to the user's left
flip = lambda s: s.mirror(V(0, 0, 0), V(1, 0, 0))
P = [(n, flip(s), c, g) for n, s, c, g in P]
carrier = Part.read(os.path.join(HERE, 'carrier.brep'))
carrier.Placement = App.Placement(V(0, IN + 5.5 + 1.51, 133), App.Rotation(V(1, 0, 0), 90))     # its parts side to the frame
module = [s for s in carrier.Solids if s.BoundBox.ZLength > 16 and s.BoundBox.YMax < IN + 4.2 and s.BoundBox.XMin > -29 and s.BoundBox.XMax < 29]
plain = max(carrier.Solids, key=lambda s: s.BoundBox.XLength)
P += [('carrier board', Part.makeCompound([plain]), GREEN, 45), ('computer module', Part.makeCompound(module), (.10, .22, .45), 20),
      ('carrier parts', Part.makeCompound([s for s in carrier.Solids if not s.isSame(plain) and not any(s.isSame(m) for m in module)]), DARK, 45)]
solid = ('front shell', 'battery door', 'frame', 'back shell')

step('list')

# ---- pulled apart: how far each part goes, x y z. Front and back along the camera's axis, the rest up, down or aside
FAR = {'screws': (0, -330, 0), 'front plate': (0, -285, 0), 'front shell': (0, -205, 0), 'array board': (0, -130, 0), 'microphones': (0, -130, 0),
       'array connectors': (0, -130, 0), 'array chips': (0, -130, 0), 'camera': (0, -75, 0), 'lens': (0, -75, 0), 'batteries': (-150, -95, 0),
       'battery contacts': (-60, -95, 0), 'battery door': (-215, -95, 0), 'frame': (0, 50, 0), 'heat pad': (0, 85, 0), 'computer module': (0, 105, 0),
       'carrier board': (0, 130, 0), 'carrier parts': (0, 130, 0), 'key board': (0, 175, 0), 'keys': (0, 190, 0), 'back shell': (0, 215, 0), 'knobs': (0, 250, 0),
       'power button': (0, 250, 0), 'lights': (0, 250, 0), 'screen electronics': (0, 265, 0), 'screen': (0, 300, 0), 'screen picture': (0, 300, 0),
       'handle': (0, 0, -75), 'trigger': (0, -45, -75), 'stick': (0, 40, -75), 'select key': (0, 40, -75),
       'tripod thread': (0, -205, -45), 'USB-C': (45, -205, 0), 'bumpers left': (-40, 85, 0), 'bumpers right': (40, 85, 0),
       'strap ring left': (-75, 50, 0), 'strap ring right': (75, 50, 0)}
FAR = {n: (-x, y, z) for n, (x, y, z) in FAR.items()}
assert set(FAR) == {p[0] for p in P}, set(FAR) ^ {p[0] for p in P}

# ---- checks
TOUCH = {(s, n) for s in solid for n in ('handle', 'bumpers left', 'bumpers right', 'tripod thread', 'USB-C', 'screws', 'keys', 'knobs', 'trigger', 'stick', 'select key', 'power button', 'lights', 'strap ring left', 'strap ring right')} | \
        {('handle', 'trigger'), ('handle', 'stick'), ('handle', 'select key'), ('front plate', 'screws'), ('bumpers left', 'strap ring left'), ('bumpers right', 'strap ring right'), ('keys', 'key board'), ('key board', 'knobs'), ('camera', 'lens'), ('screen', 'screen picture'), ('array board', 'array connectors'), ('array board', 'camera'), ('computer module', 'heat pad'), ('carrier board', 'carrier parts'), ('carrier board', 'computer module'), ('carrier parts', 'computer module')}
SPARE = [('room for a Dragon Q6A', flip(box(85, 17, 56, 0, NOSE_D - 19.5, 128)), None, 0)]      # should no module be sold: against the frame, from the front
for i, (a, sa, *_) in enumerate(P + SPARE):
    for b, sb, *_ in (P + SPARE)[i + 1:]:
        if (a, b) in TOUCH or not sa.BoundBox.intersect(sb.BoundBox):
            continue
        c = sa.common(sb)
        if c.Volume > 1:
            bb = c.BoundBox
            print(f'! {a} and {b}: {c.Volume:.0f} mm3 at x {bb.XMin:.0f}..{bb.XMax:.0f} y {bb.YMin:.0f}..{bb.YMax:.0f} z {bb.ZMin:.0f}..{bb.ZMax:.0f}')
step('collisions')
for n, s, *_ in P:
    if n in (*solid, 'handle') and (len(s.Solids) != 1 or not s.isValid()):
        print(f'! {n}: {len(s.Solids)} loose pieces, of ' + ', '.join(f'{x.Volume:.0f}' for x in s.Solids) + f' mm3; valid: {s.isValid()}')
mass, moment = 0, V(0, 0, 0)
for n, s, c, g in P:
    g = g if g is not None else s.Volume / 1000 * (2.7 if n == 'frame' else 1.05)
    bb = s.BoundBox
    m = getattr(s, 'CenterOfMass', None) or bb.Center
    mass, moment = mass + g, moment + V(m.x, m.y, m.z) * g
    if n in (*solid, 'handle'):
        print(f'{n}: {g:.0f} g')
cg = moment * (1 / mass)
print(f'weight {mass:.0f} g without cables and screws')
print(f'balance {cg.x:.0f} mm beside the middle, {cg.z + 40:.0f} mm above the hand')
low, name = max((s.BoundBox.YMax, n) for n, s, *_ in P if 'bumpers' not in n)
print(f'laid on its back: corners at y {D + REST}; next is {name} at {low:.1f}')
air = sum(f.Area for f in frame.Faces if f.BoundBox.YMax > NOSE_D + .1 and f.normalAt(0, 0).dot(f.CenterOfMass - V(0, 60, H / 2 + 14)) > 0) + (BACK_W - NOSE_W) * (H - BACK_Z)
print(f"the frame's outside in free air: about {air / 100:.0f} cm2")
bb = Part.makeCompound([s for _, s, *_ in P]).BoundBox
print(f'overall {bb.XLength:.0f} x {bb.YLength:.0f} x {bb.ZLength:.0f} mm; body {BACK_W} x {D} x {H}')

# ---- files
doc = App.newDocument('whisper_cam')
objs = []
for n, s, c, g in P:
    o = doc.addObject('Part::Feature', n.replace(' ', '_'))
    o.Label, o.Shape = n, s
    o.addProperty('App::PropertyColor', 'Paint').Paint = c      # live.py shows it
    o.addProperty('App::PropertyVector', 'Far').Far = V(*FAR[n])       # live.py's slider goes there
    objs.append(o)
doc.recompute()
doc.saveAs(os.path.join(HERE, 'case.FCStd'))
Import.export(objs, os.path.join(HERE, 'case.step'))
os.makedirs(OUT, exist_ok=True)


def obj(name, parts, cut=None):
    """Wavefront file with a colour per part, for f3d."""
    with open(f'{OUT}/{name}.obj', 'w') as f, open(f'{OUT}/{name}.mtl', 'w') as m:
        f.write(f'mtllib {name}.mtl\n')
        base = 1
        for i, (n, s, c, g) in enumerate(parts):
            if cut:
                s = s.cut(cut)
            pts, tri = s.tessellate(.25)
            m.write(f'newmtl m{i}\nKd {c[0]} {c[1]} {c[2]}\nKs .2 .2 .2\nNs 40\n')
            f.write(f'o {n.replace(" ", "_")}\nusemtl m{i}\n' + ''.join(f'v {p.x:.3f} {p.z:.3f} {-p.y:.3f}\n' for p in pts))
            f.write(''.join(f'f {a + base} {b + base} {c_ + base}\n' for a, b, c_ in tri))
            base += len(pts)


step('files')
obj('whole', P)
obj('cut', P, Part.makeBox(200, 200, 600, V(0.01, -60, -300)))
obj('open', [p for p in P if p[0] not in ('front shell', 'battery door', 'back shell', 'handle', 'bumpers left', 'bumpers right', 'front plate', 'screws')])
print('written')
sys.stdout.flush()
App.closeDocument(doc.Name)
sys.exit(0)
