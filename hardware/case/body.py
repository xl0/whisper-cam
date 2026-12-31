# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The camera in a milled aluminium body of two halves with two printed side grips, each with one battery. A shape to judge, with
true sizes; no drawing for the shop. case.py is the variant before it, with a pistol grip. In hardware/case:

    freecadcmd body.py          (FreeCAD 0.21; writes body.FCStd, body.step, OUT/body-*.obj; prints the checks)
    MODEL=body freecad live.py  the window that follows it

mm. Y from the front (0: the front rim's face) towards the user, Z up from the flat bottom. As in case.py the code counts x to the
user's right and mirrors everything once at the end: in the files X points to the user's LEFT.
Front half: a nose for the array, open to the front, then a flange as wide as the screen's side; one floor (FY..FB) separates the
array from the carrier. Back half: a tray with the screen and the keys. They meet at y = YS; what needs a hole in a wall (USB-C, tripod block)
is a notch in that edge, so no half is ever turned on its side. The grip lies before the flange and round its edge."""
import math
import os
import sys
import time

import numpy as np
import Part
from FreeCAD import Vector as V
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
OUT = os.environ.get('OUT', os.path.join(HERE, 'out'))
sys.path.insert(0, HERE)
from shapes import ALU, BLACK, DARK, GOLD, GREEN, KEY, MICS, STEEL, balance, box, carrier, collisions, cyl, files, loose, obj, oval, rim, rounded, slab

T0 = time.time()
step = lambda what: print(f'  {time.time() - T0:5.1f} s  {what}', flush=True)

# ---- the shape
W, H, D = 232, 180, 49                             # body: width, height, depth
WALL, FLOOR = 2, 2    
R = 4                                                # inner corners, for an 8 mm cutter
FY, YS = 24, 34                                      # the floor's front, the plane between the halves
FB = FY + FLOOR
SPOT = .8                                            # raised spot under the processor
ZC = 103.5                                           # array centre, camera
ZB = ZC + 21.5                                       # carrier's middle: the module just above the camera
YB = FB + SPOT + 1 + 5.52                            # carrier's back; its chip's top is 5.52 before it
SCREEN_Z = 116                                       # middle of the screen
REST = 6                                             # rubber corners, proud of the screen's side
CELL = (38.4, 20.6, 70.8)                            # NP-F550 standing, contacts up
CX = 98                                              # its middle
GRIP = [(100, 134), (10, 47)]                        # the grip where the fingers go round: x, y

# ---- helpers
def poly(pts, y0, y1):
    q = [V(x, y0, z) for x, z in pts]
    return Part.Face(Part.makePolygon(q + q[:1])).extrude(V(0, y1 - y0, 0))


def both(half):
    """Outline from its right half, top to bottom."""
    return half + [(-x, z) for x, z in half[::-1]]


def inset(pts, k):
    """The outline (clockwise seen by the user) moved inwards by k."""
    out = []
    for (ax, az), (bx, bz), (cx, cz) in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        l1, l2 = math.hypot(bx - ax, bz - az), math.hypot(cx - bx, cz - bz)
        n1, n2 = ((bz - az) / l1, -(bx - ax) / l1), ((cz - bz) / l2, -(cx - bx) / l2)
        s = k / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((bx + (n1[0] + n2[0]) * s, bz + (n1[1] + n2[1]) * s))
    return out


def upright(e):
    b = e.BoundBox
    return b.XLength < .01 and b.ZLength < .01 and b.YLength > .5


def pocket(pts, y0, y1, r=R, less=()):
    """What a cutter of radius r takes out of an outline, leaving `less`."""
    s = poly(pts, y0, y1)
    s = s.cut(list(less)).removeSplitter() if less else s
    sharp = []
    for e in s.Edges:
        if upright(e):
            fs = s.ancestorsOfType(e, Part.Face)
            mid = e.valueAt((e.FirstParameter + e.LastParameter) / 2)
            n = [f.normalAt(*f.Surface.parameter(mid)) for f in fs]
            if len(n) == 2 and n[0].getAngle(n[1]) > .1 and s.isInside(mid - (n[0] + n[1]) * .05, 1e-4, False) and not s.isInside(mid + (n[0] + n[1]) * .05, 1e-4, True):
                sharp.append(e)
    return s.makeFillet(r, sharp) if sharp else s


def block(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


pair = lambda s: [s, s.mirror(V(0, 0, 0), V(1, 0, 0))]

# ---- outlines
k = 76.5 * math.sqrt(2)                              # the corners of the nose follow the disc
NOSE = both([(k - 76.5, H), (76, ZC + k - 76), (76, ZC - k + 76), (63.5, ZC - k + 63.5), (63.5, 0)])
BODY = both([(W / 2 - 12, H), (W / 2, H - 12), (W / 2, 12), (W / 2 - 12, 0)])
HOLES = [(-37.5, 19.25), (36.25, 24.5), (35.75, -31.75), (-17, -44.75), (-29.3, 60.3), (53.4, 40.5), (50.6, -44), (-60.4, -28.9)]   # the board's, from its middle
TAB = [(55, -95), (-55, -95)]
JOIN = [(105.5, 169.5), (105.5, 10.5), (109, 61), (42, 7.5)]     # screws between the halves, both sides
HANG = [(70, 14), (70, 46), (106, 98), (106, 156)]            # screws into the grips, from inside
BOARD = [(82.5, 37.5), (82.5, -37.5), (23.5, -37.5)]          # screws of the carrier, both sides; the module's own four
MODULE = [(sx * 24, 19 + sz * 16.5) for sx in (-1, 1) for sz in (-1, 1)]

# ---- front half
def boss(x, z, y0, y1, r, walls=''):
    """Round, or a block grown into the walls named: r right, u up, d down."""
    if not walls:
        return cyl(r, y0, y1, x, z)
    return block(x - r, 130 if 'r' in walls else x + r, y0, y1, -20 if 'd' in walls else z - r, 200 if 'u' in walls else z + r)


corner = lambda r, y0, y1: [b for (x, z), w in zip(JOIN, ('ru', 'rd', 'r', 'd')) for b in pair(boss(x, z, y0, y1, r, w))]
flange = poly(BODY, FY, YS)
flange = flange.makeChamfer(1.5, rim(flange, FY))
nose = poly(NOSE, 0, FB)
nose = nose.makeFillet(6, [e for e in nose.Edges if upright(e) and abs(abs(e.BoundBox.XMin) - 63.5) < .1 and e.BoundBox.ZMin > 20])
nose = nose.makeChamfer(1.5, rim(nose, 0))
posts = [boss(x, ZC + z, 2, FY + 1, 3) for x, z in HOLES] + pair(boss(55, 8.5, 2, FY + 1, 3.5, 'rd'))
for i in (4, 5):                                     # too near the wall for a cutter between: grown together with it
    x, z = HOLES[i]
    s = block(-3, 3, 2, FY + 1, 0, 30)
    s.rotate(V(0, 0, 0), V(0, 1, 0), 45 if x > 0 else -45)
    s.translate(V(x, 0, ZC + z))
    posts.append(s)
cave = pocket(inset(NOSE, WALL), -1, FY, less=posts)
room = pocket(inset(BODY, WALL), FB, YS + 1, less=corner(5, FB - 1, YS + 2))
front = nose.fuse(flange).removeSplitter().cut([cave, pocket(inset(NOSE, 1.2), -1, 1, r=3), room])
stand = [cyl(3, FB - .5, YB - 1.51, x, ZB + z) for a, z in BOARD for x in (a, -a)] + [cyl(2.6, FB - .5, YB - 1.51 - 2.8, x, ZB + z) for x, z in MODULE]
front = front.fuse([*stand, box(20, SPOT + .5, 20, -5.7, FB - .5, ZB + 13)]).removeSplitter()
USB = (W / 2, 23)                                    # USB-C: user's right edge, height
way_in = [pocket([(-20, ZC + 20), (20, ZC + 20), (20, ZC - 20), (-20, ZC - 20)], FY - 1, FB + 1),       # camera
          pocket([(29.5, ZC - 78), (54.5, ZC - 78), (54.5, ZC - 90), (29.5, ZC - 90)], FY - 1, FB + 1)]      # flat cable
TRIPOD = block(-14, 14, FB + 1.5, YS + 8, -.5, 8)
holes = [cyl(.8, 1, 9, x, ZC + z) for x, z in HOLES + TAB] + [c for x, z in JOIN for c in pair(cyl(1.25, FY + 1.2, YS + 1, x, z))] + \
        [c for x, z in HANG for c in pair(cyl(1.7, FY - 1, FB + 1, x, z))] + [c for x, z in ((106, 127), (98, 78.5)) for c in pair(cyl(4, FY - 1, FB + 1, x, z))] + \
        [cyl(1.05, FB + .3, YS, x, ZB + z) for a, z in BOARD for x in (a, -a)] + [cyl(1.05, FB + .3, YS, x, ZB + z) for x, z in MODULE]
front = front.cut([*way_in, *holes, TRIPOD])
step('front half')

# ---- back half
SX, SZ = 97.3, 59.8                                  # recess of the glass, half
frame = lambda x, z: [(-x, SCREEN_Z + z), (x, SCREEN_Z + z), (x, SCREEN_Z - z), (-x, SCREEN_Z - z)]
back = poly(BODY, YS, D)
back = back.makeChamfer(2, rim(back, D))
tray = pocket(inset(BODY, WALL), YS - 1, D - WALL, less=corner(5, YS - 2, D))
rib = [poly(frame(98.5, 62.2), D - 4.2, D - 1)] + [t for z0, z1 in ((164, 178.2), (56, 66)) for t in pair(block(98, 104, D - 4.2, D - 1, z0, z1))]     # thicker round the glass
KEYS = [(sx * 106, SCREEN_Z + z) for sx in (-1, 1) for z in (40, 20, 0, -20, -40)] + [(x, SCREEN_Z - 69) for x in (-60, -30, 0, 30, 60)]
KNOBS = [(sx * 100, SCREEN_Z - 69) for sx in (-1, 1)]
square = lambda x, z, a: [(x - a, z + a), (x + a, z + a), (x + a, z - a), (x - a, z - a)]
back = back.cut(tray).fuse(rib).removeSplitter()
back = back.cut([pocket(frame(SX, SZ), D - 1.3, D + 1, r=2), pocket(frame(93, 58), D - 9, D + 1, r=2.5),
                 *[pocket(square(x, z, 6.3), D - 9, D + 1, r=2) for x, z in KEYS], *[cyl(3.7, D - 9, D + 1, x, z) for x, z in KNOBS],
                 cyl(6.1, D - 9, D + 1, 72, 22), *[cyl(1.7, D - 9, D + 1, x, 22) for x in (48, 57)],
                 *[c for x, z in JOIN for c in pair(cyl(1.7, YS - 1, D + 1, x, z).fuse(cyl(3.2, D - 5, D + 1, x, z)))],
                 TRIPOD, block(W / 2 - 4, W / 2 + 1, YS - 1, YS + 3.8, USB[1] - 5, USB[1] + 5)])
step('back half')

# ---- grips, the user's right one; the left is its mirror
body = poly(BODY, FY, D).fuse(poly(inset(NOSE, -.4), -1, FY + 1))
def ring(z, x0, x1, y0, y1, n=2.6):
    w = oval(x1 - x0, y1 - y0, (y0 + y1) / 2, z, n)
    w.translate(V((x0 + x1) / 2, 0, 0))
    return w
(GX0, GX1), (GY0, GY1) = GRIP
TOP = 177
rings = [(TOP, GX0 + 1, GX1 - 2, GY0 + 1, GY1 - 1), (150, GX0, GX1, GY0, GY1), (120, GX0, GX1 + .5, GY0 - 1, GY1), (92, GX0, GX1 - 4, GY0 + 1, GY1 - 1),
         (64, GX0 - 2, GX1 - 11, GY0 + 5, GY1 - 3), (40, GX0 - 4, 114, GY0 + 10, GY1 - 6)]
skin = 2.4
full = Part.makeLoft([ring(*r) for r in rings], True)
full = full.makeChamfer(3, [e for e in full.Edges if e.BoundBox.ZMin > TOP - .1])
core = Part.makeLoft([ring(*(min(z, TOP - 2.4), a + skin, b - skin, c + skin, d - skin)) for z, a, b, c, d in rings], True)
FOOT = [(64, 88), (120, 88), (120, 3), (117, 0), (64, 0)]
foot = poly(FOOT, .3, FY)
foot = foot.makeChamfer(3, rim(foot, .3))
well = block(CX - 19.6, CX + 19.6, 2.1, FY - .9, 3, 82)                 # the battery's room; beside it the foot is hollow but for two posts
well = well.fuse(block(66, CX - 21.6, 2.3, FY + 1, 11.5, 56).cut([cyl(4.2, 0, FY, *p) for p in HANG[:2]]))
lugs = [cyl(4.2, FY - 9, FY, x, z) for x, z in HANG[2:]]
grip = full.fuse(foot).cut(body)
grip = grip.cut(core.cut([foot, *lugs])).cut([well, *[cyl(2, FY - 8, FY + 1, x, z) for x, z in HANG], cyl(4, FY - 2, FY + 1, 98, 78.5)])
TZ = 158                                             # trigger's middle
SK = (124.5, 137)                                    # stick; the select key 23 below it
grip = grip.cut([block(110, 124, 0, 20, TZ - 12.5, TZ + 12.5), cyl(7.6, 40, 60, *SK), cyl(5, 40, 60, SK[0], SK[1] - 23)])
low = block(60, 125, -1, FY + 1, -1, 9.5)              # the battery's door: the foot's end, slides off sideways
door = grip.common(block(60, 125, -1, FY + 1, -1, 9)).fuse([block(CX - 10, CX + 10, 0, 1, z, z + .8) for z in (3.4, 5, 6.6)]).removeSplitter()
grip = grip.cut(low)
door_l = door
grip_l = full.fuse(foot).cut(body).cut(core.cut([foot, *lugs])).cut([well, *[cyl(2, FY - 8, FY + 1, x, z) for x, z in HANG], cyl(4, FY - 2, FY + 1, 98, 78.5), low,
                                                                     block(110, 124, 0, 20, TZ - 12.5, TZ + 12.5)])
other = lambda s: s.mirror(V(0, 0, 0), V(1, 0, 0))
step('grips')

# ---- what goes in: (name, shape, colour, grams)
mics = [(x, ZC + z) for x, z in MICS]
plate = pocket(inset(NOSE, 1.5), .1, .6, r=3).cut(cyl(9, 0, 1, 0, ZC)).cut(Part.makeCompound([cyl(1.25, 0, 1, x, z) for x, z in mics]))
B = 1.0                                              # the array's sound side: behind plate 0.5, mesh 0.1, gasket 0.3
array = cyl(72.5, B, B + 1, 0, ZC).fuse(box(120, 1, 59.3, 0, B, ZC - 100)).removeSplitter().cut([cyl(8, 0, 3, 0, ZC), *[cyl(1.6, 0, 3, x, ZC + z) for x, z in HOLES + TAB]])
fpga = box(14, 1.6, 14, 0, B + 1, -7)
fpga.rotate(V(0, 0, 0), V(0, 1, 0), 45)
fpga.translate(V(0, 0, ZC - 84))
keys = [rounded(box(12, 5, 12, x, D - 2, z - 6), 1.5, lambda b: b.YLength > 4) for x, z in KEYS]
corner_foot = [c for z0, z1, cut in ((163.5, 178, 1), (2, 16.5, -1)) for c in pair(poly(inset(BODY, 2), D, D + REST).common(block(99.5, 116, D, D + REST, z0, z1)))]
corner_foot = [c.makeChamfer(1.5, rim(c, D + REST)) for c in corner_foot]
under = [Part.makeCylinder(4, 1.5, V(x, y, -1.5)) for a, y in ((50, 6), (92, 42.5)) for x in (a, -a)]
CK = (42, ZC - 67, ZB - 38)                          # flat cable: x, the array's plug, the carrier's plug; both mouths down
ribbon = Part.makeCompound([block(CK[0] - 10.2, CK[0] + 10.2, *s) for s in ((2.8, 3.1, ZC - 86, CK[1] - 3), (3.1, YB - 4, ZC - 86, ZC - 85.7), (YB - 4, YB - 3.7, ZC - 85.7, CK[2] - 3))])
plugs = [block(86.5, 109, YB + .3, YB + 7.8, ZB + 14, ZB + 34), block(-22.5, -2.5, D - 14, D - 6.5, 143.5, 168), block(-78, -55.5, YB + .4, YB + 7, ZB - 54, ZB - 41.2)]       # HDMI at both ends (thin plugs of flat cables), battery wires
P = [
    ('front half', front, ALU, None), ('back half', back, ALU, None), ('front plate', plate, (.42, .44, .47), round(plate.Volume * .00785)),
    ('screws', Part.makeCompound([cyl(1.9, -.9, .1, x, ZC + z) for x, z in HOLES + TAB]), STEEL, 3), ('array board', array, GREEN, 60),
    ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, B + 1, z - 1) for x, z in mics]), (.9, .9, .88), 8),
    ('array chips', Part.makeCompound([fpga, box(5, 1, 5, 28, B + 1, ZC - 78.5), box(24.5, 2, 5, CK[0], B + 1, CK[1] - 2.5)]), DARK, 5),
    ('camera', box(38, 1.6, 38, 0, FY, ZC - 19).fuse([cyl(7, .2, FY + .5, 0, ZC), box(20, 14, 20, 0, 10, ZC - 10), box(12, 4.5, 6, 0, FY + 1.6, ZC - 12)]), DARK, 35),
    ('camera holder', box(50, 2.4, 50, 0, FY - 2.4, ZC - 25).cut(box(24, 9, 24, 0, FY - 5, ZC - 12)), DARK, None),
    ('lens', cyl(5.5, -.4, .3, 0, ZC), (.12, .12, .28), 1), ('heat pad', box(18, 1, 18, -5.7, FB + SPOT, ZB + 14), (.85, .55, .65), 2),
    ('flat cable', ribbon, (.9, .9, .88), 3), ('cable plugs', Part.makeCompound(plugs), BLACK, 40),
    ('screen', slab(194, 119, 2, D - 1.3, D - .2, z=SCREEN_Z - 59.5), BLACK, 250), ('screen picture', box(172.2, .1, 107.6, 0, D - .2, SCREEN_Z - 53.8), (.10, .16, .30), 1),
    ('screen electronics', box(184, 4, 114.6, 0, D - 5.4, SCREEN_Z - 57.3).fuse(box(108, 8.6, 72, 0, D - 14, SCREEN_Z - 39.2)).cut(plugs[1]), DARK, 155),
    ('keys', Part.makeCompound(keys), KEY, 12), ('key board', Part.makeCompound([box(13, 1.6, 96, s * 106, D - 5, SCREEN_Z - 48) for s in (-1, 1)] + [box(150, 1.6, 13, 0, D - 5, SCREEN_Z - 76)]), GREEN, 28),
    ('knobs', Part.makeCompound([cyl(8, D + .3, D + REST - 1.5, *p) for p in KNOBS] + [cyl(3.3, D - 5, D + .3, *p) for p in KNOBS] + [cyl(6, D - 9.5, D - 2.6, *p) for p in KNOBS]), DARK, 20),
    ('power button', cyl(6, D - 6, D + 2, 72, 22), (.75, .75, .78), 8), ('lights', Part.makeCompound([cyl(1.6, D - 5, D + .6, x, 22) for x in (48, 57)]), (.85, .25, .1), 1),
    ('USB-C', block(W / 2 - 9, W / 2 - .3, YS + .2, YS + 3.5, USB[1] - 4.6, USB[1] + 4.6).fuse(block(W / 2 - 18, W / 2 - 9, YS + .2, YS + 5, USB[1] - 7, USB[1] + 7)), BLACK, 5),
    ('tripod block', block(-13.8, 13.8, FB + 1.7, YS + 7.8, -1.5, 8).cut(Part.makeCylinder(3.1, 12, V(0, 35, -2))), STEEL, 24),
    ('feet', Part.makeCompound(under), (.13, .13, .14), 1),
    ('stick', cyl(7, 41, 46.5, *SK).fuse(cyl(6.5, 46.5, 51, *SK)), BLACK, 8), ('select key', cyl(4.5, 42, 49, SK[0], SK[1] - 23), (.95, .45, .10), 2),
]
for side, turn, g, d in (('right', lambda s: s, grip, door), ('left', other, grip_l, door_l)):
    P += [(f'grip {side}', turn(g), DARK, None), (f'battery door {side}', turn(d), (.30, .31, .33), None),
          (f'battery {side}', turn(rounded(box(CELL[0], CELL[1], CELL[2], CX, 2.3, 4), 1.5, lambda b: b.ZLength > 60)), (.16, .16, .17), 100),
          (f'battery contacts {side}', turn(box(30, 14, 4.5, CX, 5, 76)), GOLD, 4),
          (f'trigger {side}', turn(rounded(block(110.5, 123.5, 4, 19, TZ - 12, TZ + 12), 3, lambda b: b.XLength > 11)), (.95, .45, .10), 6),
          (f'antenna {side}', turn(block(117, 126, 19.5, 42, 169, 169.4)), GOLD, 2),
          (f'strap ring {side}', turn(Part.makeTorus(7, 1.7, V(122, 28, 180), V(0, 1, 0))), STEEL, 10)]
    P.append((f'rubber corners {side}', Part.makeCompound([c for c in corner_foot if (c.BoundBox.XMin > 0) == (side == 'right')]), (.13, .13, .14), None))

# ---- from here on X points to the user's left
MILLED = ('front half', 'back half')
halves = dict((n, s) for n, s, *_ in P if n in MILLED)
P = [(n, other(s), c, g) for n, s, c, g in P] + carrier(YB, ZB)
step('list')

# ---- pulled apart: how far each part goes, x to the user's right, y, z
FAR = {'screws': (0, -300, 0), 'front plate': (0, -260, 0), 'array board': (0, -190, 0), 'microphones': (0, -190, 0), 'array chips': (0, -190, 0), 'lens': (0, -120, 0),
       'camera': (0, -120, 0), 'camera holder': (0, -120, 0), 'flat cable': (0, 40, 0), 'front half': (0, -40, 0), 'heat pad': (0, 25, 0), 'computer module': (0, 60, 0),
       'carrier board': (0, 90, 0), 'carrier parts': (0, 90, 0), 'cable plugs': (0, 125, 0), 'screen electronics': (0, 250, 0), 'key board': (0, 150, 0), 'keys': (0, 165, 0),
       'back half': (0, 200, 0), 'screen': (0, 300, 0), 'screen picture': (0, 300, 0), 'knobs': (0, 240, 0), 'power button': (0, 240, 0), 'lights': (0, 240, 0),
       'USB-C': (30, 90, 0), 'tripod block': (0, 60, -50), 'feet': (0, -40, -30), 'stick': (100, 20, 0), 'select key': (100, 20, 0)}
for side, sx in (('right', 1), ('left', -1)):
    FAR |= {f'grip {side}': (sx * 90, -40, 0), f'battery door {side}': (sx * 90, -40, -130), f'battery {side}': (sx * 90, -40, -95), f'battery contacts {side}': (sx * 90, -40, 0),
            f'trigger {side}': (sx * 90, -85, 0), f'antenna {side}': (sx * 90, -40, 40), f'strap ring {side}': (sx * 90, -40, 25), f'rubber corners {side}': (0, 240, 0)}
FAR = {n: (-x, y, z) for n, (x, y, z) in FAR.items()}
assert set(FAR) == {p[0] for p in P}, set(FAR) ^ {p[0] for p in P}

# ---- checks
TOUCH = {('front half', 'back half'), ('front half', 'heat pad'), ('camera', 'lens'), ('camera', 'camera holder'), ('screen', 'screen picture'), ('screen', 'screen electronics'), ('keys', 'key board'),
         ('array board', 'array chips'), ('array board', 'microphones'), ('front half', 'screws'), ('front plate', 'screws'), ('array board', 'screws'), ('key board', 'knobs'),
         ('computer module', 'carrier board'), ('computer module', 'carrier parts'), ('carrier board', 'carrier parts')} | \
        {(f'{a} {s}', f'{b} {s}') for s in ('left', 'right') for a, b in (('grip', 'battery door'), ('grip', 'strap ring'))}
collisions(P, TOUCH)
loose(P, (*MILLED, 'grip left', 'grip right', 'battery door left', 'battery door right'))
step('collisions')
mass, cg = balance(P, MILLED, (*MILLED, 'grip left', 'grip right'))
extra = 60                                           # cables, screws, seals [E]
print('heaviest: ' + ', '.join(f'{n} {g:.0f}' for g, n in sorted(((g if g is not None else s.Volume / 1000 * (2.7 if n in MILLED else 1.05), n) for n, s, c, g in P), reverse=True)[:16]))
print(f'weight {mass + extra:.0f} g with {extra} g for cables and screws')
print(f'centre of gravity: {cg.x:.1f} mm beside the middle, y {cg.y:.1f}, z {cg.z:.1f}')
base = (min(s.BoundBox.YMin for s in under), max(s.BoundBox.YMax for s in under))
print(f'standing on its feet, y {base[0]:.0f}..{base[1]:.0f}: falls forward at {math.degrees(math.atan((cg.y - base[0]) / (cg.z + 1.5))):.0f}, back at {math.degrees(math.atan((base[1] - cg.y) / (cg.z + 1.5))):.0f} degrees')
low_, name = max((s.BoundBox.YMax, n) for n, s, *_ in P if 'rubber' not in n)
print(f'laid on its back: corners at y {D + REST}; next is {name} at {low_:.1f}')
bb = Part.makeCompound([s for _, s, *_ in P]).optimalBoundingBox(False)       # the plain one is too large for freely curved faces
print(f'overall {bb.XLength:.0f} x {bb.YLength:.0f} x {bb.ZLength:.0f} mm; body {W} x {H} x {D}')
# hand: the fingers' way round grip and flange together; the hull of the section, as a finger does not follow hollows
def section(s, z):
    pts = [p for w in s.slice(V(0, 0, 1), z) for p in w.discretize(Deflection=.05)]
    return np.array([(p.x, p.y) for p in pts if p.x > GX0 - .1])
def hull(p):
    p = sorted(map(tuple, p)); out = []
    for seq in (p, p[::-1]):
        h = []
        for q in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        out += h[:-1]
    return np.array(out)
solid_hand = full.fuse(poly(BODY, FY, D).common(block(GX0, 200, 0, 99, 0, 200)))
for z in (100, 115, 130, 145):
    q = hull(section(solid_hand, z))
    print(f'round the grip at z {z}: {np.hypot(*(q - np.roll(q, 1, 0)).T).sum():.0f} mm')
print(f'fingers: grip free from the battery foot (z 88) to its top (z 178): 90 mm; gap to the nose {GX0 - 76} wide, {FY - GY0} deep; trigger z {TZ - 12}..{TZ + 12}')
thumb = (GX1 - 8, 112)                               # where the thumb's base lies on the grip [E]
print('thumb, from its base to: ' + ', '.join(f'{n} {math.dist(thumb, p):.0f}' for n, p in (('stick', SK), ('select', (SK[0], SK[1] - 23)), ('upper key', KEYS[5]), ('middle key', KEYS[7]), ('lowest key', KEYS[9]), ('knob', KNOBS[1]))) + ' mm')

# ---- milling: slices, seen from the front and from the back, and what a round cutter reaches in them
PX, DY = 3, 1                                        # pixels a mm, slice thickness
def mill(name, s):
    b = s.BoundBox
    ox, oz, nx, nz = b.XMin - 12, b.ZMin - 12, int((b.XLength + 24) * PX), int((b.ZLength + 24) * PX)
    ys = np.arange(b.YMin + DY / 2, b.YMax, DY)
    free = []
    for y in ys:
        im = Image.new('1', (nx, nz), 1)
        for w in s.slice(V(0, 1, 0), y):
            one = Image.new('1', (nx, nz), 0)
            ImageDraw.Draw(one).polygon([((p.x - ox) * PX, (p.z - oz) * PX) for p in w.discretize(Deflection=.03)], fill=1)
            im = ImageChops.logical_xor(im, one)
        free.append(np.array(im))
    free = np.array(free)
    from_front, from_back = np.logical_and.accumulate(free, 0), np.logical_and.accumulate(free[::-1], 0)[::-1]
    def reach(d):
        def opened(a):
            inside = ndimage.distance_transform_edt(np.pad(a, 1, constant_values=True)) >= d / 2 * PX - .8
            return (ndimage.distance_transform_edt(~inside) <= d / 2 * PX + .8)[1:-1, 1:-1]
        return np.array([opened(f) | opened(k) for f, k in zip(from_front, from_back)])
    left = free & ~(from_front | from_back)
    under = ndimage.binary_opening(left, np.ones((1, 3, 3))).sum() / PX ** 2 * DY
    print(f'{name}: blank {b.XLength + 4:.0f} x {b.ZLength + 4:.0f} x {b.YLength + 3:.0f} mm, {s.Volume / b.XLength / b.YLength / b.ZLength * 100:.0f} % of it stays; reached neither from the front nor the back: {under:.0f} mm3')
    todo, tools = free & (from_front | from_back), (8, 6, 4, 3, 2, 1.4)
    for d, finer in zip(tools, tools[1:] + (0,)):
        rest = ndimage.binary_opening(todo & ~reach(d), np.ones((1, 2, 2)))
        lab, n = ndimage.label(rest, np.ones((3, 3, 3)))
        for i, sl in enumerate(ndimage.find_objects(lab)):
            deep = (sl[0].stop - sl[0].start) * DY
            x, z = ((sl[2].start + sl[2].stop) / 2 / PX + ox, (sl[1].start + sl[1].stop) / 2 / PX + oz)
            wx, wz = (sl[2].stop - sl[2].start) / PX, (sl[1].stop - sl[1].start) / PX
            vol = (lab[sl] == i + 1).sum() / PX ** 2 * DY
            if vol < 1.5:
                continue
            kind = 'hole' if abs(wx - wz) < .8 and (lab[sl] == i + 1).any(0).sum() / PX ** 2 > .6 * wx * wz else 'corner'
            NOTES.setdefault((name, d, kind, round(ys[sl[0].start] - DY / 2, 1), round(deep, 1)), []).append((round(x), round(z), round(wx, 1)))
        todo = rest
NOTES = {}
for n in MILLED:                                     # exact: rounded inner corners
    small = {}
    for f in halves[n].Faces:
        if f.Surface.TypeId == 'Part::GeomCylinder' and f.Surface.Radius < R - .01 and f.Orientation == 'Reversed' and f.ParameterRange[1] - f.ParameterRange[0] < 3:
            small.setdefault((round(f.Surface.Radius, 1), round(f.BoundBox.YLength, 1)), []).append(f)
    print(f'{n}: inner corners under {R} mm: ' + (', '.join(f'{len(v)} of {k[0]} mm, {k[1]} deep' for k, v in sorted(small.items())) or 'none'))
if '--no-mill' not in os.environ.get('BODY', ''):
    for n in MILLED:
        mill(n, halves[n])
    for (n, d, kind, y, deep), at in sorted(NOTES.items()):
        if kind == 'corner':
            print(f'  {n}: too narrow for a cutter of {d} mm: {len(at)} places, y {y}, {deep} deep, e.g. x z width {at[:3]}')
    step('milling')

# ---- files
files('body', P, FAR)
step('files')
obj(f'{OUT}/body-whole', P)
obj(f'{OUT}/body-half', [p for p in P if p[0] in MILLED])
sys.stdout.flush()
os._exit(0)
