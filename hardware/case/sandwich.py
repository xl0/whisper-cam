# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The camera as three layers: front piece (plastic, holds the microphone board), core (aluminium, one pocket from behind), back piece
(plastic, screen and controls). One layout, six shapes to choose from by eye: in none do the microphones stand out. Shapes and fit, no details.
In hardware/case:

    STYLE=slab freecadcmd sandwich.py      slab, pebble, facet, scoop, taper, frame. FreeCAD 0.21; writes out/sandwich-STYLE.FCStd and .step
                                           (the three pieces and the doors); prints collisions, weight, balance, thickness in the hand

mm. X to the user's LEFT (seen from the front: to the right), Y from the microphones' plane (0) to the user, Z up from the bottom.
Stack: plate 0 to .5, mesh, gasket, board 1 to 2, foam, core's floor F0 to F1, pad, computer module, carrier, screen. Beside the board the
front piece is a hollow shell before the core. The camera head hangs upside down on the core's front, its plug over the slot. The batteries lie
behind the core and go out at the sides; door, strap posts, top keys and the bottom fitting all sit in notches of the rim that are open to
the back: the core needs no cut from the side (but in the style frame, whose rim runs on behind the strap posts: four pockets from the sides)."""
import math
import os
import sys
import time

import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
sys.path.insert(0, HERE)
from shapes import ALU, BLACK, DARK, GOLD, GREEN, KEY, MICS, STEEL, balance, box, carrier, collisions, cyl, files, loose, mill, rim, rrect

T0 = time.time()
step = lambda what: print(f'  {time.time() - T0:5.1f} s  {what}', flush=True)
STYLE = os.environ.get('STYLE', 'slab')

# ---- what differs. corner: 'g2' radius with curvature running in softly, 'cut' 45 degrees. front: kind and size. yc: seam between core and
# back piece. back: its edge: ('round'|'cut', size) or ('taper', from x, falls by). tip: how far back the strap posts reach
SOFT = ('g2', 30)
STYLES = dict(
    slab=dict(corner=SOFT, front=('round', 6), yc=36.9, back=('round', 6)),
    pebble=dict(corner=SOFT, front=('pebble', 75, 11.8), yc=36.9, back=('round', 5)),
    facet=dict(high=164, corner=('cut', 16), front=('facet', 77, 15), yc=36.9, back=('cut', 4)),
    scoop=dict(corner=SOFT, front=('scoop', 6, 11.5), yc=36.9, back=('round', 6)),
    taper=dict(corner=SOFT, front=('round', 5), yc=28, back=('taper', 99.5, 12), tip=31.5),
    frame=dict(corner=SOFT, front=('pebble', 75, 11.8), yc=43.9, back=('round', 1)))
S = STYLES[STYLE]

# ---- the layout, one for all
W, H, D = 244, S.get('high', 160), S.get('deep', 43)                               # the camera without handle, straps, keys
F0, F1 = 14, 16.5                                    # the core's floor
ZC = H / 2                                              # camera's axis, middle of the microphones
ZB = ZC + 21.5                                       # carrier's middle
CHIP = 5.5                                           # from the carrier's back to the top of the module's chip, measured in carrier.brep
YB = F1 + 1 + CHIP                                   # carrier's back: a 1 mm pad on the floor
BOARD_W, BOARD_H, BOARD_CUT = 150, 150, 6            # microphone board (trial placement of 2026-12-31), corners cut at 45 degrees
RIM, WALL, GAP = 2.5, 2.2, .3
ZS = H - 67.5                                            # screen's middle
CELL, BX, BZ, BY = (70.8, 20.6, 38.4), 104.3, 6, 15.8       # NP-F550 lying: size; its outer end, underside, front
DOOR_X, DOOR_Z = 105.2, 46                             # the door: everything of the corner outside x and below z
POSTS = (54.3, H - 13.2)                                  # strap posts, z
KEYX, KEYZ = 105, 20.5                               # column of keys beside the screen, row below it; controls are provisional
USB_X = 24.8                                         # USB-C below, its plug just beside a tripod plate of 38 mm
SLOT = (50, 57)                                      # both cables pass the core here, between batteries and carrier
CABLE_X = -54.7                                      # microphone board's flat cable, plug at its board's z -61.8 (the carrier's J8 is still at -42)
PROUD = 1.3                                          # corners above the back

KIND, SIZE = S['corner']
YC = S['yc']
FRAME, TAPER = STYLE == 'frame', STYLE == 'taper'
TIP = S.get('tip', 37.4)
BODY = (.77, .775, .775)                             # one calm colour for all plastic and the plate; the core is the metal itself


# ---- helpers
def outline(hw, hh, r, kind=None, t=0, y=0, zc=H / 2):
    """Face: half width, half height, corner; moved inwards by t."""
    kind = kind or KIND
    hw, hh = hw - t, hh - t
    P = lambda x, z: V(x, y, zc + z)
    if kind == 'cut':
        k = r - t * (2 - math.sqrt(2))
        if k <= .05:
            pts = [(hw, hh), (-hw, hh), (-hw, -hh), (hw, -hh)]
        else:
            pts = [(hw, hh - k), (hw - k, hh), (k - hw, hh), (-hw, hh - k), (-hw, k - hh), (k - hw, -hh), (hw - k, -hh), (hw, k - hh)]
        q = [P(*p) for p in pts]
        return Part.Face(Part.makePolygon(q + q[:1]))
    a, b, c = (max(r - t, .3) * f for f in (1.5, .9, .337))           # curvature 0 at both ends, radius about r in the middle
    e = []
    for sx, sz, turn in ((1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1)):
        poles = [(hw, hh - a), (hw, hh - b), (hw, hh - c), (hw - c, hh), (hw - b, hh), (hw - a, hh)]
        poles = [P(sx * x, sz * z) for x, z in (poles[::-1] if turn else poles)]
        curve = Part.BezierCurve()
        curve.setPoles(poles)
        if e:
            e.append(Part.makeLine(e[-1].Vertexes[-1].Point, poles[0]))
        e.append(curve.toShape())
    return Part.Face(Part.Wire(e + [Part.makeLine(e[-1].Vertexes[-1].Point, e[0].Vertexes[0].Point)]))


def prism(y0, y1, *a, **kw):
    return outline(*a, y=y0, **kw).extrude(V(0, y1 - y0, 0))


def block(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def edged(s, y, kind, size):
    """Edge of s at depth y rounded or cut."""
    return s if size < .05 else s.makeFillet(size, rim(s, y)) if kind == 'round' else s.makeChamfer(size, rim(s, y))


def inner(kind, size, t):
    return size - t if kind == 'round' else size - t * (2 - math.sqrt(2))


other = lambda s: s.mirror(V(0, 0, 0), V(1, 0, 0))
pair = lambda s: [s, other(s)]
both = lambda pts: [(s * x, z) for x, z in pts for s in (1, -1)]


def pill(w, h, r, y0, y1, x, z):
    b = Part.makeBox(w, y1 - y0, h, V(x - w / 2, y0, z - h / 2))
    return b.makeFillet(r, [e for e in b.Edges if e.BoundBox.YLength > y1 - y0 - .01])


REAL, FINE, PITCH = 1.05, .5, 3.3                    # holes over the microphones and blind ones between them: radii; distance


def even(fixed, f, fade):
    """Blind holes that fill the field evenly between the fixed ones (Lloyd's relaxation); with `fade` they shrink to nothing outwards."""
    import numpy as np
    from scipy.spatial import cKDTree
    g = np.stack(np.meshgrid(np.arange(-125, 125, .5), np.arange(-90, 90, .5)), -1).reshape(-1, 2)
    hw, hh, r0 = f['hw'] - 1.6, f['hh'] - 1.6, max(f['r'] - 1.6, .5)
    q = np.abs(g) - (hw - r0, hh - r0)
    g = g[(np.hypot(*np.maximum(q, 0).T) + np.minimum(q.max(1), 0) < r0) & (np.hypot(*g.T) > 9.4)]
    fix = np.array(fixed) - (0, ZC)
    hexa = np.array([((i + j % 2 / 2) * PITCH, j * PITCH * .866) for i in range(-45, 45) for j in range(-35, 35)])
    hexa = hexa[cKDTree(g).query(hexa)[0] < .4]
    p = hexa[cKDTree(fix).query(hexa)[0] > PITCH * .62]
    for _ in range(60):
        near = cKDTree(np.vstack([fix, p])).query(g)[1] - len(fix)
        n = np.bincount(near[near >= 0], minlength=len(p))
        c = np.stack([np.bincount(near[near >= 0], g[near >= 0, k], len(p)) for k in (0, 1)], 1)
        p = np.where(n[:, None] > 0, c / np.maximum(n, 1)[:, None], p)
    p = p[cKDTree(np.vstack([fix, p])).query(p, 2)[0][:, 1] > REAL + FINE + .5]
    u = np.clip((np.hypot(*p.T) - 60) / 26, 0, 1) if fade else np.zeros(len(p))
    rad = FINE * (1 - u * u * (3 - 2 * u))
    return [(x, z + ZC, a) for (x, z), a in zip(p, rad) if a > .12]


def xs(shape, z, y):
    """How far the side of a shape reaches at this height and depth."""
    return Part.makeLine(V(0, y, z), V(200, y, z)).common(shape).BoundBox.XMax


# ---- outer shapes
def sections(rows):
    """Loft through outlines: rows of depth, half width, half height, corner."""
    return Part.makeLoft([outline(hw, hh, r, kind='g2', y=y).OuterWire for y, hw, hh, r in rows], True)


HW, HH = W / 2, H / 2


def front_outer(t=0):
    """The whole face, as wide as the camera; t: the hollow behind it, wall t."""
    kind, a, *b = S['front']
    if kind in ('round', 'scoop'):
        s = edged(prism(t, F0 + (1 if t else 0), HW, HH, SIZE, t=t), t, 'round', a - t)
        if kind == 'scoop':
            for h in pair(hollow(b[0])):
                h.translate(V(0, t * 1.15, 0))
                s = s.cut(h)
        return s
    if kind == 'facet':                              # planes: a long bevel to the sides, a steep one above and below
        low = (HW - a) * math.tan(math.radians(b[0]))
        s = Part.makeLoft([outline(a, HH - 5.6 - t, 8, y=t).OuterWire, outline(HW, HH - t, SIZE, y=low + t).OuterWire], True, True).fuse(prism(low + t, F0 + 2, HW, HH - t, SIZE))
        return s.common(prism(0, F0 + (1 if t else 0), HW, HH, SIZE, t=t))
    low = b[0]                                       # pebble: one parabola from the field's edge, the edge itself rolled over
    row = lambda u: (low * u * u + t, a + (HW - a) * u, HH - 5.5 - t + 5.5 * math.sqrt(1 - (1 - u * u) ** 2), 18 + (SIZE - 18) * u)
    y, hw, hh, r = row(.965)
    s = sections([row(u) for u in (0, .12, .25, .4, .55, .7, .84, .965)])
    s = s.fuse(sections([(y, hw, hh, r), (low + .15 + t, HW - .75, hh, r + .5), (low + .9 + t, HW - .2, HH - t, SIZE - .2), (F0 + t, HW, HH - t, SIZE)]))
    return s.common(prism(0, F0 + (1 if t else 0), HW, HH, SIZE, t=t))


def hollow(depth):
    """The air of a soft finger hollow at the left side: deepest at the side edge, nothing at x 84."""
    ramp = lambda u: (lambda v: v * v * v * (10 - 15 * v + 6 * v * v))(min(max(u, 0), 1))
    pts = [[V(x, -.35 + (depth + .35) * ramp((x - 82) / 30) * ramp((z - 42) / 28) * ramp((H - 3 - z) / 28), z) for z in [34 + 130 * j / 40 for j in range(41)]] for x in [76 + 50 * i / 24 for i in range(25)]]
    s = Part.BSplineSurface()
    s.interpolate(pts)
    return s.toShape().extrude(V(0, -30, 0))


def back_outer(t=0):
    kind, *size = S['back']
    y0, y1 = YC - (1 if t else 0), D - t
    hw, hh, r = (W / 2, H / 2, SIZE) if not FRAME else (W / 2 - 3.3, H / 2 - 3.3, SIZE - 3.3)
    if FRAME:
        y0 = 37.5 - (1 if t else 0)
    if kind != 'taper':
        return edged(prism(y0, y1, hw, hh, r, t=t), y1, kind, inner(kind, size[0], t))
    x0, fall = size                                  # beside the screen the back falls away in one parabola
    def row(u):
        y = D - fall * u * u
        return y - t, x0 + (HW - x0) * u - .6 * t, HH - t - 5 + 5 * math.sqrt(1 - max((y - D + 5) / 5, 0) ** 2), 14 + (SIZE - 14) * u - .6 * t
    s = sections([row(u) for u in (0, .12, .25, .4, .55, .7, .85, 1)][::-1])
    return s.fuse(prism(y0, D - fall - t, HW - .6 * t, HH - t, SIZE - .6 * t))


def handle():
    """frame: the core's outline grows into a handle."""
    o = outline(W / 2, H / 2, SIZE).fuse(Part.Face(outline(58, 50.5, 20, y=0, zc=150).OuterWire)).removeSplitter()
    o = o.extrude(V(0, 1, 0))
    notch = [e for e in o.Edges if e.BoundBox.YLength > .9 and abs(abs(e.BoundBox.XMin) - 58) < .2 and abs(e.BoundBox.ZMin - H) < .2 and e.BoundBox.XLength < .01]
    o = o.makeFillet(12, notch)
    f = [f for f in o.Faces if f.BoundBox.YLength < .01 and f.BoundBox.YMin < .5][0]
    return f.cut(rrect(97, 26.6, 13, z=H + 3.5))


side = prism(0, D + 5, W / 2, H / 2, SIZE)           # what all sides are measured on
BRIGHT = S.get('bright', .5)                         # the fine chamfer of the core
if FRAME:
    face = handle()
    face.translate(V(0, F0, 0))
    core_outer = face.extrude(V(0, YC - F0, 0))
    hole = lambda e: e.BoundBox.ZMin > H - 1 and e.BoundBox.ZMax < 195 and max(-e.BoundBox.XMin, e.BoundBox.XMax) < 53
    core_outer = core_outer.makeFillet(3.5, [e for y in (F0, YC) for e in rim(core_outer, y) if hole(e)])
    core_outer = core_outer.makeChamfer(BRIGHT, [e for y in (F0, YC) for e in rim(core_outer, y) if not hole(e)])
    core_outer = core_outer.cut(block(-66, 66, 0, 60, -1, 1.2))        # two long feet
else:
    core_outer = prism(F0, YC, W / 2, H / 2, SIZE)
    core_outer = core_outer.makeChamfer(BRIGHT, rim(core_outer, F0) + rim(core_outer, YC))
back_full = back_outer()
body = core_outer if FRAME else core_outer.fuse(back_full)       # the outer shape behind the front piece
nose_full = front_outer()
step('outer shapes')

# ---- front piece
WHOLE = STYLE in ('slab', 'taper')                   # the plate covers the whole flat face, else only the microphones
e = S['front'][1] + .2
mid = prism(-1, 9, 73.5, 73, 17, kind='g2')                     # seen through: where the board lies behind the plate
field = dict(hw=HW - e, hh=HH - e, r=SIZE - e) if WHOLE else dict(hw=73.5, hh=73, r=17)
front = nose_full.cut([front_outer(WALL), mid] + ([prism(-1, .6, HW - e, HH - e, SIZE - e)] if WHOLE else []))
board_y0 = .9
front = front.cut(prism(board_y0, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT, kind='cut'))
NOSE_SCREWS = both([(78.9, z) for z in (52, ZC + 11.5, H - 26)])
HOLES = [(69, -69), (-69, -69), (69, 68), (-62, 62), (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9)]      # the board's, from its middle
STANDS = [(x, ZC + z) for x, z in HOLES if (x, z) != (-50.6, -44)]             # screws from the core's back through spacers into nuts soldered to the board; not at the one in the flat cable's way
free = prism(board_y0 - .1, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT, kind='cut')
front = front.fuse([cyl(2.9, 1.5, F0, x, z).common(nose_full).cut(free) for x, z in NOSE_SCREWS]).cut([cyl(1.5, 6, F0 + 1, x, z) for x, z in NOSE_SCREWS])
front = front.removeSplitter()
step('front piece')

# ---- core
def door_room(g=0., y1=None):
    return block(DOOR_X - g, 200, BY - g, (y1 or (YC + .01 if FRAME else 60 if TAPER else 36.8)) + g, -20, DOOR_Z + g)


anchors = [(z, xs(side, z, 20)) for z in POSTS]
def anchor(z, x, what, y1=None):
    """Strap post and its pocket, 4.2 mm free all round for a 4 mm cutter."""
    return dict(wall=block(x - 12.6, 200, F0 + 1, 60, z - 8.5, z + 8.5), hole=block(x - 10.6, 200, F1, 60 if y1 is None else y1, z - 6.8, z + 6.8),
                post=pill(5.2, 5.2, 1.2, F0 + 1, TIP, x - 3.7, z))[what]


anchor_all = lambda *a: [p for z, x in anchors for p in pair(anchor(z, x, *a))]
BACK_SCREWS = both([(KEYX, ZS - 17), (KEYX, ZS + 17)])      # under the key caps beside the middle one; the back piece has no seats for them yet
LOW_SCREWS = [(0, KEYZ + 1)]                         # under the middle key of the row below
BOARD_SCREWS = both([(82.5, 37.5), (82.5, -37.5), (23.5, -37.5)])
MODULE = both([(24, 35.5), (24, 2.5)])
TOPX, TOPY = 80, (18.5, 27 if not TAPER else 26)                           # the two keys on the top edge
room = prism(F1, 60, W / 2, H / 2, SIZE, t=RIM if not FRAME else 3)
if FRAME:                                            # thicker over the relief between the feet
    room = room.cut(block(-70, 70, 0, 37.5, 0, 3.7))
stays = [cyl(3, F0 + 1, min(YC, 37), *p) for p in BACK_SCREWS] + [w.common(core_outer) for w in anchor_all('wall')]
if FRAME:
    stays = [s.common(block(-200, 200, 0, 37.5, -9, 300)) for s in stays]
room = room.cut(stays)
core = core_outer.cut([room, block(28, DOOR_X, BY - .3, F1 + 1, 5.5, 45), block(-DOOR_X, -28, BY - .3, F1 + 1, 5.5, 45)])
core = core.fuse([cyl(3, F1 - .5, YB - 1.51, x, ZB + z) for x, z in BOARD_SCREWS] + [cyl(2.6, F1 - .5, YB - 1.51 - 2.8, x, ZB + z) for x, z in MODULE]).removeSplitter()
TOP_ROOM = lambda g, x: block(x - 9 - g, x + 9 + g, TOPY[0] - g, 60, H - 9, H + 9)
USB_HOLE = block(USB_X - 6.3, USB_X + 6.3, F1, 60, -1, RIM + .1 if not FRAME else 3.8)
FIT = block(-16.3, 16.3, F1, 60, -1, 9)              # tripod block
if FRAME:                                            # the tripod block closes the rim behind the port
    USB_HOLE = USB_HOLE.fuse(block(16, USB_X + 6.3, 37.5, 60, -1, 3.8))
core = core.cut(pair(door_room(GAP).fuse(block(60, DOOR_X, BY - .3, 37, BZ - .3, 44.8))) + anchor_all('hole', TIP + .1 if FRAME else 60) + [block(-9.5, 9.5, 0, 30, *SLOT), block(CABLE_X - 11.5, CABLE_X + 11.5, 0, 30, *SLOT), USB_HOLE, FIT] +
                pair(TOP_ROOM(.25, TOPX)) +
                [cyl(1.1, 0, F1 + 1, *p) for p in NOSE_SCREWS + STANDS] + [cyl(1.25, F1 + 2, 60, *p) for p in BACK_SCREWS] + [cyl(1.25, F0 + .8, F1 + 1, *p) for p in LOW_SCREWS] +
                [cyl(1.05, F0 + 1, 60, x, ZB + z) for x, z in BOARD_SCREWS + MODULE] + [cyl(.9, F0 - 1, F1, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])])
core = core.fuse([p.common(body) for p in anchor_all('post')]).removeSplitter()
bright = Part.makeCompound([f for f in core.Faces if f.BoundBox.YLength < BRIGHT + .01 and f.BoundBox.YLength > BRIGHT - .01 and (f.BoundBox.YMin < F0 + .01 or f.BoundBox.YMax > YC - .01)])
step('core')

# ---- back piece
in_keys = [(s * KEYX, ZS + z) for s in (1, -1) for z in (40, 20, 0, -20, -40)] + [(x, KEYZ) for x in (-60, -30, 0, 30, 60)]
KW, KH, KR = 10, 12, 2.5 if KIND == 'g2' else 1.5
ROCK = [(s * (KEYX - (6 if not TAPER else 13)), KEYZ) for s in (1, -1)]     # the two rockers in the lower corners: 22 wide, flush with the column's outer edge
CAP = D + .4
Y0 = 37.5 if FRAME else YC                           # where the back piece begins
GLASS = lambda g, y0, y1: pill(194 + 2 * g, 119 + 2 * g, 2 + g, y0, y1, 0, ZS)
back = back_full.cut(back_outer(WALL))
if not FRAME:
    lip = prism(YC - 1.5, YC + 1.5, W / 2, H / 2, SIZE, t=RIM + .15).fuse(prism(YC + .05, YC + 1.5, W / 2, H / 2, SIZE, t=1.2)).cut(prism(YC - 2, YC + 2, W / 2, H / 2, SIZE, t=RIM + 1.4))
    lip = lip.cut([*pair(door_room(1).fuse(block(DOOR_X - 1, 200, 0, 60, -1, 12))), *anchor_all('wall'), block(-17, 32, 0, 60, -1, 9), *pair(block(TOPX - 10, TOPX + 10, 0, 60, H - 9, H)),
                   *[cyl(3.6, 0, 60, *p) for p in BACK_SCREWS + NOSE_SCREWS]])
    back = back.fuse(lip)
add = [prism(D - 4, D - 1, 99, 62, 2, kind='cut', zc=ZS).common(back_full)] + pair(block(28, DOOR_X - .6, F1 + .3, D - 1, 45, 46.1))
add += [w.common(back_full) for w in anchor_all('wall')]
if FRAME:                                            # the port's sill; behind it the tripod block closes the rim
    add += [block(USB_X - 6, USB_X + 6, F1 + .3, 37.4, 1.2, RIM), block(USB_X - 6, USB_X + 6, 34.5, 37.4, 1.2, 6), block(USB_X - 6, USB_X + 6, 34.5, 40.5, 3.6, 6)]
else:
    add += [block(USB_X - 6, USB_X + 6, F1 + .3, Y0 + 2, 0, RIM).common(body)]
if not FRAME:
    add += pair(block(TOPX - 9, TOPX + 9, TOPY[1] + .3, YC + 2, H - RIM, H + 1).common(body))
back = back.fuse(add)
usb = pill(9.4, 3.6, 1.7, -5, 15, 0, 0)
usb.rotate(V(0, 0, 0), V(1, 0, 0), 90)
usb.translate(V(USB_X, 27, 0))
if not FRAME:
    cuts = pair(door_room(GAP).fuse(block(DOOR_X - GAP, 200, 0, 36.9 if not TAPER else 60, -9, DOOR_Z + GAP)))
else:
    cuts = pair(block(DOOR_X - GAP, 200, 0, 37.1, -9, DOOR_Z + GAP))
cuts += pair(block(27, 120, 0, 37.3, 4, 45)) + anchor_all('hole', TIP + .1 if not FRAME else 38.9) + [usb, FIT.common(block(-200, 200, 0, 36.9, -9, 99))]
cuts += [GLASS(.2, D - 1.4, 60), prism(30, 60, 92.3, 57.6, 1, kind='cut', zc=ZS)] + [pill(KW + .6, KH + .6, KR + .3, 30, 60, *p) for p in in_keys] + [pill(22.6, KH + .6, KR + .3, 30, 60, *p) for p in ROCK]
cuts += [cyl(1.4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]
if TAPER:                                            # the sliver left outside the strap's slot
    cuts += [p for z, x in anchors for p in pair(block(x - 3, 200, F1, 60, z - 6.8, z + 6.8))]
back = back.cut(cuts)
step('back piece')

# ---- doors, with the corner of the case on them
door = body.common(door_room(0)).cut(block(0, BX + 1.2, 0, 60, BZ - .6, 45))
if FRAME:                                            # behind the back piece only the rim belongs to it
    door = door.cut(prism(37.2, 60, W / 2, H / 2, SIZE, t=3.1))
step('doors')

# ---- hand straps
def strap(off, thick, pts):
    c = Part.BSplineCurve()
    c.interpolate([V(x, 0, z) for x, z in pts])
    n = 40
    p = [c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / n) for i in range(n + 1)]
    tang = [c.tangent(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / n)[0] for i in range(n + 1)]
    norm = [V(t.z, 0, -t.x) for t in tang]
    shift = lambda k: [a + b * k for a, b in zip(p, norm)]
    a, b = shift(off), shift(off + thick)
    return Part.Face(Part.makePolygon(a + b[::-1] + a[:1]))


(za, xa), (zb, xb) = anchors
line = [(xa - 3.2, za + 1), (xa + 7, za + 5), (xa + 23, 72), (xa + 35, (za + zb) / 2), (xa + 23, 127 + zb - 146), (xb + 9, zb - 6), (xb - 3.2, zb - 1)]
web = strap(0, 1.6, line).extrude(V(0, TIP - 17.4, 0))
web.translate(V(0, 17, 0))
web = web.cut([anchor(z, x, 'post') for z, x in anchors])
step('straps')

# ---- what goes in
mics = [(-x, ZC + z) for x, z in MICS]
real = [(x, z) for x, z in mics]
fine = even(real, field, not WHOLE)
rim_wire = outline(field['hw'], field['hh'], field['r'], kind='g2').OuterWire
ring_wire = lambda x, z, rad: Part.Wire(Part.makeCircle(rad, V(x, rim_wire.BoundBox.YMin, z), V(0, 1, 0)))
def perforated(holes):
    p = Part.makeFace([rim_wire, ring_wire(0, ZC, 7.5)] + [ring_wire(*h) for h in holes], 'Part::FaceMakerBullseye')
    p.translate(V(0, -p.BoundBox.YMin, 0))
    return p.extrude(V(0, .5, 0))


plate = perforated([(x, z, REAL) for x, z in real] + fine)
print(f'plate: {len(real)} holes of {2 * REAL} mm over microphones, {len(fine)} blind ones of up to {2 * FINE} mm')
mesh = prism(.5, .6, field['hw'] - .3, field['hh'] - .3, field['r'] - .3, kind='g2').cut(cyl(8, 0, 3, 0, ZC))
array = prism(1, 2, BOARD_W / 2, BOARD_H / 2, BOARD_CUT, kind='cut').cut(cyl(8, 0, 3, 0, ZC))
array = array.cut([cyl(1.1, 0, 3, *p) for p in STANDS]).cut(Part.makeCompound([cyl(.4, 0, 3, x, z) for x, z in mics]))
rings = Part.makeCompound([cyl(.9, .97, 1, x, z).cut(cyl(.4, 0, 2, x, z)) for x, z in mics])
chips = [block(50, 64, 2, 3.8, ZC - 62, ZC - 48), block(CABLE_X - 12, CABLE_X + 12, 2, 4.2, ZC - 61.8, ZC - 56.8), block(-74, -66, 2, 7, ZC - 50, ZC - 38), *[block(x - 4, x + 4, 2, 5.5, ZC + 64, ZC + 72) for x in (-50, -40, 40, 50)]]
cam = [block(-12.5, 12.5, 9.88, 11, ZC - 9.46, ZC + 14.4).cut([cyl(1.1, 5, 12, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])]), block(-5.4, 5.4, 5.81, 9.88, ZC - 5.4, ZC + 5.4),
       Part.makeCone(3.475, 3.2, 4.23, V(0, 5.81, ZC), V(0, -1, 0)).cut(cyl(2.5, 0, 2.2, 0, ZC)), block(-9.8, 9.8, 11, 13.75, ZC - 9.46, ZC - 3.75), block(-4.45, 4.45, 9.2, 9.88, ZC + 5.4, ZC + 12.7)]
camera = cam[0].fuse(cam[1:])
spacers = [cyl(2.2, 11, F0, x, ZC + z).cut(cyl(1.1, 5, 20, x, ZC + z)) for x, z in both([(10.5, 12.4), (10.5, -.1)])]
lens_ring = cyl(7.3, .1, 5.6, 0, ZC).cut([Part.makeCone(6.3, 3.9, 2.2, V(0, .1, ZC), V(0, 1, 0)), cyl(3.9, 0, 6, 0, ZC)])
foam = prism(7.2, F0 - .1, 74, 74, 6, kind='cut').cut([block(-14, 14, 0, 20, ZC - 12, ZC + 17), block(-12, 12, 0, 20, SLOT[0] - 2, ZC), block(CABLE_X - 13, CABLE_X + 13, 0, 20, 10, SLOT[1] + 2), *[cyl(2.6, 0, 20, *p) for p in STANDS]])
PT = ZB + 36
cam_cable = [block(-8, 8, 12.6, 12.8, SLOT[0] + 2, ZC - 9.4), block(-8, 8, 12.6, YB + 1.6, SLOT[0] + 1.8, SLOT[0] + 2), block(-5.8, 5.8, YB + 1.4, YB + 1.6, SLOT[0] + 2, PT)]
ffc = [block(CABLE_X - 10.2, CABLE_X + 10.2, *s) for s in ((4.5, 4.8, ZC - 64, SLOT[0] + 2), (4.5, YB - 3.6, SLOT[0] + 2, SLOT[0] + 2.3), (YB - 3.9, YB - 3.6, SLOT[0] + 2.3, ZB - 41.2))]
cell = pill(CELL[0], CELL[2], 2, BY, BY + CELL[1], BX - CELL[0] / 2, BZ + CELL[2] / 2)
ctc = [block(28.8, BX - CELL[0] - .2, 17, 36, 12, 42), other(block(28.8, BX - CELL[0] - .2, 17, 36, 6, 42))]
TY = YC - .1 if FRAME else 36.7
fitting = block(-16, 16, F1 + .1, TY, -.0, 9.5).fuse(block(-19, 19, F1 + .1, 36.7, 11, 27)).fuse(block(-16, 16, F1 + .1, 36.7, 9, 12)).cut([Part.makeCylinder(3.1, 15, V(0, 27, -1)), *[cyl(1.25, 0, 60, *p) for p in LOW_SCREWS]])
if FRAME:
    fitting = fitting.fuse(block(16, USB_X + 6.1, 37.6, TY, 0, 3.3)).removeSplitter().cut([block(-17, 40, 36.7, 60, 3.3, 30), block(-17, 40, 0, 60, -1, 1.2)])
top = [prism(TOPY[0], TOPY[1], W / 2, H / 2, SIZE, t=-.6).common(block(s * TOPX - 9, s * TOPX + 9, TOPY[0], TOPY[1] if not FRAME else YC, H - 7, H + 9)) for s in (1, -1)]
if FRAME:
    top = [prism(TOPY[0], YC - .1, W / 2, H / 2, SIZE, t=-.6).common(block(s * TOPX - 9, s * TOPX + 9, TOPY[0], YC, H - 7, H + 9)).cut(block(-200, 200, 36.5, 60, 0, H - 3)) for s in (1, -1)]
raised = back_full.copy()                            # key caps: the back's own surface, .4 higher
raised.translate(V(0, .4, 0))
keys = [raised.common(pill(w, KH, KR, D - 9, D + 2, *p)).cut(back_outer(1.6)) for w, p in [(KW, p) for p in in_keys] + [(22, p) for p in ROCK]]
KY = 37.6 if not TAPER else 35
keyboard = [b.cut([cyl(4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]) for b in [block(s * KEYX - 4.2, s * KEYX + 4.2, KY, KY + .8, 47, ZS + 46) for s in (1, -1)] + [block(-98, 98, 37.6, 38.4, 14, 27)]]
screen_el = block(-36.0 - 18, 54, D - 14.2, D - 5.2, ZS - 39.2, ZS + 32.8)
plugs = [block(-109, -86.5, YB + .3, YB + 7.8, ZB + 14.5, ZB + 34), block(2.5, 22.5, D - 14, D - 6.5, ZS + 27.5, ZS + 52)]
screen_el = screen_el.cut(plugs[1])
P = [('front piece', front, BODY, None), ('core', core, ALU, None), ('back piece', back, BODY, None), ('bright edge', bright, (.95, .95, .96), 0),
     ('plate', plate, BODY, round(plate.Volume * .00785)), ('mesh', mesh, (.03, .03, .03), 1), ('array board', array, GREEN, 48), ('sound holes', rings, GOLD, 0),
     ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, 2, z - 1.75) for x, z in mics]), (.9, .9, .88), 8), ('array chips', Part.makeCompound(chips), DARK, 12),
     ('camera', camera, (.05, .12, .07), 4), ('camera spacers', Part.makeCompound(spacers), GOLD, 1), ('spacers', Part.makeCompound([cyl(2, 2, F0, *p).cut(cyl(1.1, 0, 20, *p)) for p in STANDS]), GOLD, 4), ('lens', cyl(2.5, 1.9, 2.1, 0, ZC), (.05, .05, .15), 0), ('lens ring', lens_ring, BLACK, 1),
     ('foam', foam, (.17, .17, .18), 4), ('camera cable', Part.makeCompound(cam_cable), (.9, .9, .88), 2), ('flat cable', Part.makeCompound(ffc), (.9, .9, .88), 3),
     ('heat pad', block(-3, 14.5, F1, F1 + 1, ZB + 14, ZB + 32), (.85, .55, .65), 1), ('tripod block', fitting, STEEL, None),
     ('screen', GLASS(0, D - 1.3, D - .2).fuse(prism(D - 5, D - 1.3, 92.03, 57.33, 1, kind='cut', zc=ZS)), BLACK, 290), ('screen picture', block(-86.1, 86.1, D - .2, D - .15, ZS - 53.8, ZS + 53.8), (.1, .16, .3), 0),
     ('screen electronics', screen_el, DARK, 116), ('cable plugs', Part.makeCompound(plugs), BLACK, 20),
     ('keys', Part.makeCompound(keys), BODY, 14), ('key board', Part.makeCompound(keyboard), GREEN, 18), ('key freeze', top[0], ALU, 2), ('key capture', top[1], ALU, 2),
     ('battery sheet', Part.makeCompound(pair(block(28, DOOR_X - 2, 36.8, 37.2, 5.7, 44.8))), (.9, .9, .88), 2)]
for name, f in (('left', lambda s: s), ('right', other)):
    P += [(f'door {name}', f(door), ALU if FRAME else BODY, None), (f'battery {name}', f(cell), (.16, .16, .17), 100),
          (f'battery contacts {name}', ctc[name == 'right'], GOLD, 5), (f'strap {name}', f(web), (.25, .255, .27), 15)]
P += carrier(YB, ZB)
step('list')

# ---- pulled apart
FAR = {'plate': (0, -262, 0), 'ring': (0, -262, 0), 'mesh': (0, -240, 0), 'front piece': (0, -200, 0), 'array board': (0, -145, 0), 'sound holes': (0, -145, 0), 'microphones': (0, -145, 0), 'array chips': (0, -145, 0),
       'foam': (0, -108, 0), 'lens ring': (0, -76, 0), 'lens': (0, -64, 0), 'camera': (0, -64, 0), 'spacers': (0, -20, 0), 'camera spacers': (0, -20, 0), 'camera cable': (0, 20, 0), 'flat cable': (0, 20, 0), 'heat pad': (0, 25, 0),
       'computer module': (0, 50, 0), 'carrier board': (0, 75, 0), 'carrier parts': (0, 75, 0), 'tripod block': (0, 60, 0), 'battery sheet': (0, 95, 0), 'cable plugs': (0, 110, 0), 'key board': (0, 120, 0), 'keys': (0, 135, 0),
       'key freeze': (0, 0, 35), 'key capture': (0, 0, 35), 'back piece': (0, 170, 0), 'screen electronics': (0, 225, 0), 'screen': (0, 235, 0), 'screen picture': (0, 235, 0)}
for s, x in (('left', 1), ('right', -1)):
    FAR |= {f'door {s}': (x * 120, 0, 0), f'battery {s}': (x * 95, 0, 0), f'battery contacts {s}': (0, 40, 0), f'strap {s}': (x * 45, 0, 0)}
FAR = {n: FAR.get(n, (0, 0, 0)) for n, *_ in P}

# ---- checks
TOUCH = {('camera', 'lens'), ('camera', 'camera spacers'), ('camera', 'camera cable'), ('screen', 'screen electronics'), ('keys', 'key board'), ('array board', 'array chips'), ('array board', 'microphones'), ('array board', 'sound holes'),
         ('computer module', 'carrier board'), ('computer module', 'carrier parts'), ('carrier board', 'carrier parts'), ('core', 'heat pad')}
solid = [p if p[0] != 'plate' else ('plate', perforated([]), *p[2:]) for p in P if p[0] != 'bright edge']      # without its holes: quicker
MADE = ('front piece', 'core', 'back piece', 'door left', 'door right')
assert all(s.Volume > 1 for _, s, *_ in solid), [n for n, s, *_ in solid if not s.Volume > 1]
collisions(solid, TOUCH)
loose(P, MADE)
for s in ('left', 'right'):                          # the battery on its way out
    q = dict((n, x) for n, x, *_ in P)
    way = block(BX - CELL[0], 260, BY, BY + CELL[1], BZ, BZ + CELL[2])
    way = way if s == 'left' else other(way)
    for n, x, *_ in solid:
        if n.split()[0] not in ('door', 'battery') and (v := x.common(way).Volume) > 1:
            print(f'! battery {s} cannot leave: {n}, {v:.0f} mm3')
step('collisions')
METAL = ('core', 'tripod block') + (('door left', 'door right') if FRAME else ())
mass, cg = balance(solid, METAL, (*MADE, 'tripod block'))
extra = 60                                           # cables, screws, small boards [E]
print(f'RESULT {STYLE}: weight {mass + extra:.0f} g with {extra} g for cables and screws; centre of gravity x {cg.x:.1f} y {cg.y:.1f} z {cg.z:.1f}')
hard = Part.makeCompound([s for n, s, *_ in solid if 'strap ' not in n])
b = hard.optimalBoundingBox(False)
print(f'RESULT {STYLE}: overall {b.XLength:.0f} x {b.ZLength:.0f} x {b.YLength:.1f} mm without straps')
whole = [nose_full, body]
def cutline(x, z=100):
    """Front and back of the camera at this place."""
    b = Part.makeCompound([Part.makeLine(V(x, -5, z), V(x, 60, z)).common(s) for s in whole]).BoundBox
    return b.YMin, b.YMax
at = {x: cutline(x) for x in (85, 95, 105, 112, 118, 121)}
print(f'RESULT {STYLE}: front / back / thickness beside the microphones: ' + '; '.join(f'x {x}: {a:.1f} / {b:.1f} / {b - a:.1f}' for x, (a, b) in at.items()))
hull = lambda f, g: sum(math.dist(p, q) for p, q in zip(f, f[1:])) + sum(math.dist(p, q) for p, q in zip(g, g[1:]))
xr = [95 + 27 * k / 60 for k in range(60)]
fr, bk = [(x, cutline(x)[0]) for x in xr], [(x, cutline(x)[1]) for x in xr]
print(f'RESULT {STYLE}: way round the side from x 95 in front to x 95 behind: {hull(fr, bk) + bk[-1][1] - fr[-1][1]:.0f} mm; strap webbing {TIP - 17.4:.0f} mm wide')
print(f'RESULT {STYLE}: strap posts {POSTS[1] - POSTS[0]:.0f} mm apart')
if FRAME:
    print(f'RESULT frame: hangs from the handle (y {F0 + (YC - F0) / 2:.0f}) turned by {math.degrees(math.atan((cg.y - (F0 + YC) / 2) / (190 - cg.z))):.1f} degrees')

if 'MILL' in os.environ:                             # MILL=1: is one side enough?
    notes = {}
    mill('core', core, notes)
    for (n, d, kind, y, deep), at in sorted(notes.items()):
        if kind == 'corner':
            print(f'  {n}: too narrow for a cutter of {d} mm: {len(at)} places, y {y}, {deep} deep, e.g. x z width {at[:3]}')
files(f'out/sandwich-{STYLE}', P, FAR, only=MADE)
step('files')
sys.stdout.flush()
os._exit(0)
