# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The camera as three layers: front piece (plastic, holds the microphone board), core (aluminium, one pocket from behind), back piece
(plastic, screen and controls). One layout, six styles to choose from by eye. In hardware/case:

    STYLE=mono freecadcmd sandwich.py      mono, palm, slim, rugged, disc (discsilver), frame. FreeCAD 0.21; writes out/sandwich-STYLE.FCStd
                                           and .step (the three pieces and the door); prints collisions, weight, balance, room for the hand

mm. X to the user's LEFT (seen from the front: to the right), Y from the microphones' plane (0) to the user, Z up from the bottom.
Stack: plate 0 to .5, mesh, gasket, board 1 to 2, foam, core's floor F0 to F1, pad, computer module, carrier, screen. The camera head hangs
upside down on the core's front, its plug over the slot. The batteries lie behind the core and go out at the sides; door, strap posts, top
keys and the bottom fitting all sit in notches of the rim that are open to the back: the core needs no cut from the side (but in the style
frame, whose rim runs on behind the strap posts: four pockets from the sides)."""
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
STYLE = os.environ.get('STYLE', 'mono')

# ---- what differs. corner: 'g2' radius with curvature running in softly, 'cut' 45 degrees. nose: half width, half height, corner, edge.
# yc: seam between core and back piece. back: edge of the back piece: ('round'|'cut', size) or ('soft', in at the sides, in above and below)
BELL = dict(nose=(122, 80, 30), edge=None)           # front piece as wide as the camera, its flat field running out in one S-curve
SOFT = ('g2', 30)
STYLES = dict(
    mono=dict(BELL, corner=SOFT, yc=36.9, back=('round', 3), bright=.35),
    palm=dict(BELL, corner=SOFT, yc=30, back=('soft', 10, 5), deep=46),
    slim=dict(high=164, corner=('cut', 16), nose=(85, 82, 11), edge=('cut', 6), yc=36.9, back=('cut', 6)),
    rugged=dict(corner=('cut', 15), nose=(84.5, 80, 10), edge=('cut', 3.6), yc=30, back=('cut', 4)),
    disc=dict(BELL, corner=SOFT, yc=30, back=('soft', 6, 5)),
    frame=dict(corner=SOFT, nose=(83.5, 77.4, 17), edge=('round', 2), yc=43.9, back=('round', 1)))
STYLES['discsilver'] = STYLES['disc']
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
POSTS = (53.1, H - 14)                                  # strap posts, z
KEYX, KEYZ = 105, 20.5                               # column of keys beside the screen, row below it; controls are provisional
USB_X = 24.8                                         # USB-C below, its plug just beside a tripod plate of 38 mm
SLOT = (50, 57)                                      # both cables pass the core here, between batteries and carrier
CABLE_X = -54.7                                      # microphone board's flat cable, plug at its board's z -61.8 (the carrier's J8 is still at -42)
PROUD = 1.3                                          # corners above the back

KIND, SIZE = S['corner']
YC = S['yc']
NW, NH, NR = S['nose']
FRAME, DISC, RUGGED, WIDE = STYLE == 'frame', STYLE.startswith('disc'), STYLE == 'rugged', S['edge'] is None
SILVER, GRAPHITE, CREAM, MOSS = (.74, .75, .765), (.105, .11, .12), (.795, .795, .775), (.15, .185, .18)
FRONT, PLATE, BACK, KEYS, STRAP, CORE, RIBS = dict(  # colours; ALU: the metal itself
    mono=(SILVER, ALU, SILVER, SILVER, (.42, .43, .45), ALU, (.50, .51, .53)),
    palm=((.15, .155, .165), (.22, .225, .235), (.15, .155, .165), (.15, .155, .165), (.13, .13, .14), (.25, .255, .265), (.08, .08, .085)),
    slim=(GRAPHITE, (.40, .41, .425), GRAPHITE, GRAPHITE, (.10, .10, .11), ALU, (.05, .05, .055)),
    rugged=((.33, .35, .36), (.47, .49, .50), (.33, .35, .36), (.33, .35, .36), (.08, .08, .09), ALU, None),
    disc=(CREAM, CREAM, CREAM, CREAM, (.36, .355, .34), ALU, (.56, .555, .54)), discsilver=(SILVER, ALU, SILVER, SILVER, (.42, .43, .45), ALU, (.50, .51, .53)),
    frame=(MOSS, (.24, .285, .28), MOSS, MOSS, (.12, .14, .14), ALU, None))[STYLE]
ORANGE = (.95, .45, .10)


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


def smooth(rows, hh_hw_r):
    """Loft through outlines at the depths `rows`."""
    return Part.makeLoft([outline(*hh_hw_r(y), kind='g2', y=y).OuterWire for y in rows], True)


other = lambda s: s.mirror(V(0, 0, 0), V(1, 0, 0))
pair = lambda s: [s, other(s)]
both = lambda pts: [(s * x, z) for x, z in pts for s in (1, -1)]


def pill(w, h, r, y0, y1, x, z):
    b = Part.makeBox(w, y1 - y0, h, V(x - w / 2, y0, z - h / 2))
    return b.makeFillet(r, [e for e in b.Edges if e.BoundBox.YLength > y1 - y0 - .01])


REAL, FINE, PITCH = 1.05, .5, 3.3                    # holes over the microphones and blind ones between them: radii; distance


def even(fixed, f):
    """Places for blind holes that fill the field evenly between the fixed ones (Lloyd's relaxation)."""
    import numpy as np
    from scipy.spatial import cKDTree
    g = np.stack(np.meshgrid(np.arange(-90, 90, .5), np.arange(-90, 90, .5)), -1).reshape(-1, 2)
    hw, hh, r0 = f['hw'] - 2.6, f['hh'] - 2.6, max(f['r'] - 2.6, .5)
    q = np.abs(g) - (hw - r0, hh - r0)
    g = g[(np.hypot(*np.maximum(q, 0).T) + np.minimum(q.max(1), 0) < r0) & (np.hypot(*g.T) > 9.4)]
    fix = np.array(fixed) - (0, ZC)
    hexa = np.array([((i + j % 2 / 2) * PITCH, j * PITCH * .866) for i in range(-30, 30) for j in range(-30, 30)])
    hexa = hexa[cKDTree(g).query(hexa)[0] < .4]
    p = hexa[cKDTree(fix).query(hexa)[0] > PITCH * .62]
    for _ in range(80):
        near = cKDTree(np.vstack([fix, p])).query(g)[1] - len(fix)
        n = np.bincount(near[near >= 0], minlength=len(p))
        c = np.stack([np.bincount(near[near >= 0], g[near >= 0, k], len(p)) for k in (0, 1)], 1)
        p = np.where(n[:, None] > 0, c / np.maximum(n, 1)[:, None], p)
    d = cKDTree(np.vstack([fix, p])).query(p, 2)[0][:, 1]
    print(f'blind holes: nearest neighbour {d.min():.1f} to {d.max():.1f} mm')
    return [(x, z + ZC) for x, z in p[d > REAL + FINE + .5]]


def xs(shape, z, y):
    """How far the side of a shape reaches at this height and depth."""
    return Part.makeLine(V(0, y, z), V(200, y, z)).common(shape).BoundBox.XMax


# ---- outer shapes
def nose_outer(t=0):
    kind, size = S['edge']
    return edged(prism(t, F0, NW, NH, NR, t=t), t, kind, inner(kind, size, t))


def dish(t=0):
    """Front piece as wide as the camera: flat where the board lies, then one S-curve down to a shelf for the fingers; rounded above and below."""
    low, x0, x1, z0 = 11.3, 78, 98, NH - 4.8
    def at(y):
        a, b = 0., 1.
        for _ in range(50):                          # y = 1.02 * low * smoothstep(u): meets the shelf a little sloping, a clean cut
            u = (a + b) / 2
            a, b = (u, b) if 1.02 * low * (3 * u * u - 2 * u ** 3) < y else (a, u)
        return x0 + (x1 - x0) * u, z0 + (NH - .08 - z0) * math.sqrt(1 - (1 - min(y / low, 1)) ** 2), 14 + 12 * u
    s = smooth([low * k for k in (0, .015, .05, .12, .22, .35, .5, .65, .78, .88, .95, 1, 1.018)], at)
    s = s.fuse(prism(low, F0, NW, NH, NR)).removeSplitter()
    if t:
        s.translate(V(0, t * 1.05, 0))
        return s.common(prism(0, F0 + 5, NW, NH, NR, t=t))
    return s


def back_outer(t=0):
    kind, *size = S['back']
    y0, y1 = YC - (1 if t else 0), D - t
    hw, hh, r = (W / 2, H / 2, SIZE) if not FRAME else (W / 2 - 3.3, H / 2 - 3.3, SIZE - 3.3)
    if FRAME:
        y0 = 37.5 - (1 if t else 0)
    if kind != 'soft':
        return edged(prism(y0, y1, hw, hh, r, t=t), y1, kind, inner(kind, size[0], t))
    ix, iz = size
    def at(y):
        u = math.sin(math.acos(min(max((y - YC) / (D - YC), 0), 1)))
        return hw - ix * (1 - u) - t, hh - iz * (1 - u) - t, r - min(ix, iz) * (1 - u) - t
    n = 9
    rows = [YC + (D - YC) * math.sin(math.pi / 2 * k / n) for k in range(n)]
    s = smooth([y for y in rows if y < D - 1.1] + [D - 1.1], at)          # the last bit flat enough to round
    low = D - 1.1
    top = smooth([low, D - .5, D], lambda y: [v + d for v, d in zip(at(low), {low: (0, 0, 0), D - .5: (-1.1, -.7, -.7), D: (-3, -1.6, -1.6)}[y])])
    s = s.fuse(top)
    if t:
        s.translate(V(0, -t, 0))
    return s


def handle():
    """frame: the core's outline grows into a handle."""
    o = outline(W / 2, H / 2, SIZE).fuse(Part.Face(outline(58, 50.5, 20, y=0, zc=150).OuterWire)).removeSplitter()
    o = o.extrude(V(0, 1, 0))
    notch = [e for e in o.Edges if e.BoundBox.YLength > .9 and abs(abs(e.BoundBox.XMin) - 58) < .2 and abs(e.BoundBox.ZMin - H) < .2 and e.BoundBox.XLength < .01]
    o = o.makeFillet(12, notch)
    f = [f for f in o.Faces if f.BoundBox.YLength < .01 and f.BoundBox.YMin < .5][0]
    return f.cut(rrect(97, 26.6, 13, z=H + 3.5))


side = prism(0, D + 5, W / 2, H / 2, SIZE)           # what all sides are measured on
BRIGHT = S.get('bright', .7)                         # the fine chamfer of the core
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
nose_full = dish() if WIDE else nose_outer()
step('outer shapes')

# ---- front piece
if WIDE:                                             # the plate fills an opening; it is glued to gasket and board
    field = dict(hw=71.1, hh=71.1, r=71) if DISC else dict(hw=74, hh=73.4, r=17)
    RING = 73.6
    front = nose_full.cut([dish(WALL), cyl(RING + .05, -1, 9, 0, ZC) if DISC else prism(-1, 9, 74.1, 73.5, 17)])
    board_y0 = .9
else:
    e = S['edge'][1] + .5
    field = dict(hw=NW - e, hh=NH - e, r=max(NR - e * (1 if KIND == 'g2' else 2 - math.sqrt(2)), .5))
    front = nose_full.cut([nose_outer(WALL), prism(-1, .55, NW, NH, NR, t=e - .1)])
    board_y0 = .5
front = front.cut(prism(board_y0, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT, kind='cut'))
NOSE_SCREWS = both([(78.9, z) for z in (52, 91.5 if STYLE != 'slim' else 93.5, H - 26)])
HOLES = [(69, -69), (-69, -69), (69, 68), (-62, 62), (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9)]      # the board's, from its middle
STANDS = [(x, ZC + z) for x, z in HOLES if (x, z) != (-50.6, -44)]             # screws from the core's back through spacers into nuts soldered to the board; not at the one in the flat cable's way
free = prism(board_y0 - .1, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT, kind='cut')
front = front.fuse([cyl(2.9, 1.5, F0, x, z).common(nose_full).cut(free) for x, z in NOSE_SCREWS]).cut([cyl(1.5, 6, F0 + 1, x, z) for x, z in NOSE_SCREWS])
front = front.removeSplitter()
step('front piece')

# ---- core
def door_room(g=0., y1=None):
    return block(DOOR_X - g, 200, BY - g, (y1 or (YC + .01 if FRAME else 36.8)) + g, -20, DOOR_Z + g)


anchors = [(z, xs(side, z, 20)) for z in POSTS]
def anchor(z, x, what, y1=None):
    return dict(wall=block(x - 12, 200, F0 + 1, 60, z - 7.9, z + 7.9), hole=block(x - 10, 200, F1, 60 if y1 is None else y1, z - 6, z + 6),
                post=pill(5.2, 5.2, 1.2, F0 + 1, 37.4, x - 3.7, z))[what]


anchor_all = lambda *a: [p for z, x in anchors for p in pair(anchor(z, x, *a))]
BACK_SCREWS = both([(KEYX, ZS - 17), (KEYX, ZS + 17)])      # under the key caps beside the middle one, which pull off
LOW_SCREWS = [(0, KEYZ + 1)]                         # under the middle key of the row below
BOARD_SCREWS = both([(82.5, 37.5), (82.5, -37.5), (23.5, -37.5)])
MODULE = both([(24, 35.5), (24, 2.5)])
TOPX, TOPY = 80, (19, 29)                            # the two keys on the top edge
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
core = core.cut(pair(door_room(GAP).fuse(block(60, DOOR_X, BY - .3, 37, BZ - .3, 44.8))) + anchor_all('hole', 37.5 if FRAME else 60) + [block(-9.5, 9.5, 0, 30, *SLOT), block(CABLE_X - 11.5, CABLE_X + 11.5, 0, 30, *SLOT), USB_HOLE, FIT] +
                pair(TOP_ROOM(.25, TOPX)) +
                [cyl(1.1, 0, F1 + 1, *p) for p in NOSE_SCREWS + STANDS] + [cyl(1.25, F1 + 2, 60, *p) for p in BACK_SCREWS] + [cyl(1.25, F0 + .8, F1 + 1, *p) for p in LOW_SCREWS] +
                [cyl(1.05, F0 + 1, 60, x, ZB + z) for x, z in BOARD_SCREWS + MODULE] + [cyl(.9, F0 - 1, F1, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])])
core = core.fuse([p.common(body) for p in anchor_all('post')]).removeSplitter()
bright = Part.makeCompound([f for f in core.Faces if f.BoundBox.YLength < BRIGHT + .01 and f.BoundBox.YLength > BRIGHT - .01 and (f.BoundBox.YMin < F0 + .01 or f.BoundBox.YMax > YC - .01)])
step('core')

# ---- back piece
in_keys = [(s * KEYX, ZS + z) for s in (1, -1) for z in (40, 20, 0, -20, -40)] + [(x, KEYZ) for x in (-60, -30, 0, 30, 60)]
KW, KH, KR = 10, 12, 2.5 if KIND == 'g2' else 1.5
ROCK = [(s * (KEYX - 6), KEYZ) for s in (1, -1)]     # the two rockers in the lower corners: 22 wide, flush with the column's outer edge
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
add += [cyl(3, min(YC, 37) + .05, D - 3, *p) for p in BACK_SCREWS] + [cyl(3, 36.9, D - 3, *p) for p in LOW_SCREWS]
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
    cuts = pair(door_room(GAP).fuse(block(DOOR_X - GAP, 200, 0, 36.9, -9, DOOR_Z + GAP)))
else:
    cuts = pair(block(DOOR_X - GAP, 200, 0, 37.1, -9, DOOR_Z + GAP))
cuts += pair(block(27, 120, 0, 37.3, 4, 45)) + anchor_all('hole', 37.5 if not FRAME else 38.9) + [usb, FIT.common(block(-200, 200, 0, 36.9, -9, 99))]
cuts += [GLASS(.2, D - 1.4, 60), prism(30, 60, 92.3, 57.6, 1, kind='cut', zc=ZS)] + [pill(KW + .6, KH + .6, KR + .3, 30, 60, *p) for p in in_keys] + [pill(22.6, KH + .6, KR + .3, 30, 60, *p) for p in ROCK]
cuts += [cyl(1.4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]
back = back.cut(cuts)
step('back piece')

# ---- corners that stand on the table
mirror_z = lambda s: s.mirror(V(0, 0, H / 2), V(0, 0, 1))
pads = []
if not FRAME and not RUGGED:                         # four short ribs between keys and edge
    pad = pill(3, 24, 1.45, D - 6, D + PROUD, 113.4, 37)
    pad = pad.makeFillet(.5, rim(pad, D + PROUD)).cut(back_full)
    pads = pair(pad) + pair(mirror_z(pad))

# ---- doors, with the corner of the case on them; guards
door = body.common(door_room(0)).cut(block(0, BX + 1.2, 0, 60, BZ - .6, 45))
if FRAME:                                            # behind the back piece only the rim belongs to it
    door = door.cut(prism(37.2, 60, W / 2, H / 2, SIZE, t=3.1))
guard_up = None
if RUGGED:
    TH, LIP, L = 2.2, 5.5, DOOR_Z + 1                 # thickness, how far the lips reach over front and back
    big = prism(F0 - 1.5, D + PROUD, W / 2, H / 2, SIZE, t=-TH)
    a = big.makeChamfer(2.0, rim(big, F0 - 1.5))
    big = a.makeChamfer(4.5, rim(a, D + PROUD))
    hull = big.cut([core_outer, back_full, prism(0, 60, W / 2, H / 2, SIZE, t=LIP)])
    def corner(length):
        far = W / 2 + H / 2 - length
        q = [V(x, 0, H / 2 + far - x) for x in (0, 400)] + [V(400, 0, 500)]
        return Part.Face(Part.makePolygon(q + q[:1])).extrude(V(0, 60, 0))
    guard_up = hull.common(corner(31)).cut([block(W / 2 - 3, 200, F1 - .5, 38, POSTS[1] - 6.5, POSTS[1] + 6.5), anchor(POSTS[1], anchors[1][1], 'hole')])
    low = mirror_z(hull.common(corner(L)))
    door = door.fuse(low.common(block(DOOR_X, 200, 0, 60, -20, DOOR_Z))).removeSplitter()
LX = xs(side, 36, 27) + (2.2 if RUGGED else 0)
door = door.cut(block(LX - .9, LX + 9, 20, 33, 32.5, 39.5))
latch = pill(11, 6.4, 1, LX - .9 + .05, LX - .15, 0, 0)
latch.rotate(V(0, 0, 0), V(0, 0, 1), -90)
latch.translate(V(0, 26.5, 36))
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
web = strap(0, 1.6, line).extrude(V(0, 20, 0))
web.translate(V(0, 17, 0))
web = web.cut([anchor(z, x, 'post') for z, x in anchors])
soft = strap(-2.6, 6, line).extrude(V(0, 60, 0))
soft.translate(V(0, -3, 0))
cushion = block(xa - 9, 200, 6, 48, (za + zb) / 2 - 38, (za + zb) / 2 + 38)
cushion = cushion.makeFillet(19, [e for e in cushion.Edges if e.BoundBox.XLength > 50])
soft = soft.common(cushion)
step('straps')

# ---- what goes in
mics = [(-x, ZC + z) for x, z in MICS]
real = [(x, z) for x, z in mics]
fine = [] if STYLE in ('slim', 'rugged') else even(real, field)
rim_wire = Part.Wire(cyl(71.1, 0, 1, 0, ZC).Edges[0]) if DISC else outline(field['hw'], field['hh'], field['r']).OuterWire
ring_wire = lambda x, z, rad: Part.Wire(Part.makeCircle(rad, V(x, rim_wire.BoundBox.YMin, z), V(0, 1, 0)))
plate = Part.makeFace([rim_wire, ring_wire(0, ZC, 7.5)] + [ring_wire(x, z, REAL) for x, z in real] + [ring_wire(x, z, FINE) for x, z in fine], 'Part::FaceMakerBullseye')
plate.translate(V(0, -plate.BoundBox.YMin, 0))
plate = plate.extrude(V(0, .5, 0))
print(f'plate: {len(real)} holes of {2 * REAL} mm over microphones, {len(fine)} blind ones of {2 * FINE} mm')
mesh = (cyl(70.5, .5, .6, 0, ZC) if DISC else prism(.5, .6, field['hw'] - .2, field['hh'] - .2, field['r'] - .2) if WIDE else prism(.5, .6, BOARD_W / 2 - .1, BOARD_H / 2 - .1, BOARD_CUT, kind='cut')).cut(cyl(8, 0, 3, 0, ZC))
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
top = [prism(TOPY[0], TOPY[1], W / 2, H / 2, SIZE, t=-.9).common(block(s * TOPX - 9, s * TOPX + 9, TOPY[0], TOPY[1] if not FRAME else YC, H - 7, H + 9)) for s in (1, -1)]
if FRAME:
    top = [prism(TOPY[0], YC - .1, W / 2, H / 2, SIZE, t=-.9).common(block(s * TOPX - 9, s * TOPX + 9, TOPY[0], YC, H - 7, H + 9)).cut(block(-200, 200, 36.5, 60, 0, H - 3)) for s in (1, -1)]
top = [t.makeFillet(1.2, [e for e in t.Edges if e.BoundBox.ZMin > H - 2 and e.BoundBox.ZLength < 1.5]) for t in top]
keycap = lambda w, x, z: (lambda b: b.makeFillet(.3, rim(b, CAP)))(pill(w, KH, KR, D - 1.4, CAP, x, z))
keys = [keycap(KW, *p) for p in in_keys] + [keycap(22, *p) for p in ROCK]
keyboard = [b.cut([cyl(4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]) for b in [block(s * KEYX - 4.9, s * KEYX + 4.9, 37.6, 38.4, 47, ZS + 46) for s in (1, -1)] + [block(-110, 110, 37.6, 38.4, 14, 27)]]
screen_el = block(-36.0 - 18, 54, D - 14.2, D - 5.2, ZS - 39.2, ZS + 32.8)
plugs = [block(-109, -86.5, YB + .3, YB + 7.8, ZB + 14.5, ZB + 34), block(2.5, 22.5, D - 14, D - 6.5, ZS + 27.5, ZS + 52)]
screen_el = screen_el.cut(plugs[1])
P = [('front piece', front, FRONT, None), ('core', core, CORE, None), ('back piece', back, BACK, None), ('bright edge', bright, (.95, .95, .96) if CORE == ALU else CORE, 0),
     ('plate', plate, PLATE, round(plate.Volume * .00785)), ('mesh', mesh, (.03, .03, .03), 1), ('array board', array, GREEN, 48), ('sound holes', rings, GOLD, 0),
     ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, 2, z - 1.75) for x, z in mics]), (.9, .9, .88), 8), ('array chips', Part.makeCompound(chips), DARK, 12),
     ('camera', camera, (.05, .12, .07), 4), ('camera spacers', Part.makeCompound(spacers), GOLD, 1), ('spacers', Part.makeCompound([cyl(2, 2, F0, *p).cut(cyl(1.1, 0, 20, *p)) for p in STANDS]), GOLD, 4), ('lens', cyl(2.5, 1.9, 2.1, 0, ZC), (.05, .05, .15), 0), ('lens ring', lens_ring, BLACK, 1),
     ('foam', foam, (.17, .17, .18), 4), ('camera cable', Part.makeCompound(cam_cable), (.9, .9, .88), 2), ('flat cable', Part.makeCompound(ffc), (.9, .9, .88), 3),
     ('heat pad', block(-3, 14.5, F1, F1 + 1, ZB + 14, ZB + 32), (.85, .55, .65), 1), ('tripod block', fitting, STEEL, None),
     ('screen', GLASS(0, D - 1.3, D - .2).fuse(prism(D - 5, D - 1.3, 92.03, 57.33, 1, kind='cut', zc=ZS)), BLACK, 290), ('screen picture', block(-86.1, 86.1, D - .2, D - .15, ZS - 53.8, ZS + 53.8), (.1, .16, .3), 0),
     ('screen electronics', screen_el, DARK, 116), ('cable plugs', Part.makeCompound(plugs), BLACK, 20),
     ('keys', Part.makeCompound(keys), KEYS, 14), ('key board', Part.makeCompound(keyboard), GREEN, 18), ('key freeze', top[0], KEYS if STYLE in ('palm', 'slim', 'rugged') else SILVER, 2), ('key capture', top[1], ORANGE, 2),
     ('back screws', Part.makeCompound([cyl(2.3, D - 2.95, D - 1.5, *p).cut(cyl(1, D - 2, D, *p)) for p in BACK_SCREWS + LOW_SCREWS]), STEEL, 6),
     ('battery sheet', Part.makeCompound(pair(block(28, DOOR_X - 2, 36.8, 37.2, 5.7, 44.8))), (.9, .9, .88), 2)]
if pads:
    P.append(('corner pads', Part.makeCompound(pads), RIBS, None))
if RUGGED:                                           # rubber where the fingers end, ribbed
    rest = prism(F0 - 1.6, F0, 12.5, 32, 5, kind='cut', zc=99.5)
    rest = rest.cut([block(-20, 20, 0, F0 - .7, z - 1, z + 1) for z in (75.5, 83.5, 91.5, 99.5, 107.5, 115.5, 123.5)])
    rest.translate(V(104.5, 0, 0))
    P.append(('finger rests', Part.makeCompound(pair(rest)), (.07, .07, .08), None))
if guard_up:
    P.append(('guards', Part.makeCompound(pair(guard_up)), (.07, .07, .08), None))
if DISC:
    P.append(('ring', cyl(RING, 0, .9, 0, ZC).cut(cyl(71.15, -1, 2, 0, ZC)), (.95, .95, .96), 2))
for name, f in (('left', lambda s: s), ('right', other)):
    P += [(f'door {name}', f(door), ALU if FRAME else (.07, .07, .08) if RUGGED else BACK, None), (f'latch {name}', f(latch), KEYS, 1), (f'battery {name}', f(cell), (.16, .16, .17), 100),
          (f'battery contacts {name}', ctc[name == 'right'], GOLD, 5), (f'strap {name}', f(web), tuple(.8 * v for v in STRAP), 8), (f'strap pad {name}', f(soft), STRAP, 12)]
P += carrier(YB, ZB)
step('list')

# ---- pulled apart
FAR = {'plate': (0, -262, 0), 'ring': (0, -262, 0), 'mesh': (0, -240, 0), 'front piece': (0, -200, 0), 'array board': (0, -145, 0), 'sound holes': (0, -145, 0), 'microphones': (0, -145, 0), 'array chips': (0, -145, 0),
       'foam': (0, -108, 0), 'lens ring': (0, -76, 0), 'lens': (0, -64, 0), 'camera': (0, -64, 0), 'spacers': (0, -20, 0), 'camera spacers': (0, -20, 0), 'camera cable': (0, 20, 0), 'flat cable': (0, 20, 0), 'heat pad': (0, 25, 0),
       'computer module': (0, 50, 0), 'carrier board': (0, 75, 0), 'carrier parts': (0, 75, 0), 'tripod block': (0, 60, 0), 'battery sheet': (0, 95, 0), 'cable plugs': (0, 110, 0), 'key board': (0, 120, 0), 'keys': (0, 135, 0),
       'key freeze': (0, 0, 35), 'key capture': (0, 0, 35), 'back piece': (0, 170, 0), 'corner pads': (0, 195, 0), 'back screws': (0, 215, 0), 'screen electronics': (0, 225, 0), 'screen': (0, 235, 0), 'screen picture': (0, 235, 0)}
for s, x in (('left', 1), ('right', -1)):
    FAR |= {f'door {s}': (x * 120, 0, 0), f'latch {s}': (x * 120, 0, 0), f'battery {s}': (x * 95, 0, 0), f'battery contacts {s}': (0, 40, 0), f'strap {s}': (x * 45, 0, 0), f'strap pad {s}': (x * 45, 0, 0)}
FAR |= {'finger rests': (0, -25, 0)}
FAR = {n: FAR.get(n, (0, 0, 0)) for n, *_ in P}

# ---- checks
TOUCH = {('camera', 'lens'), ('camera', 'camera spacers'), ('camera', 'camera cable'), ('screen', 'screen electronics'), ('keys', 'key board'), ('array board', 'array chips'), ('array board', 'microphones'), ('array board', 'sound holes'),
         ('computer module', 'carrier board'), ('computer module', 'carrier parts'), ('carrier board', 'carrier parts'), ('core', 'heat pad'), ('back piece', 'back screws')} | \
        {(f'{a} {s}', f'{b} {s}') for s in ('left', 'right') for a, b in (('strap', 'strap pad'), ('door', 'latch'))}
solid = [p for p in P if p[0] != 'bright edge']
MADE = ('front piece', 'core', 'back piece', 'door left', 'door right')
assert all(s.Volume > 1 for _, s, *_ in solid), [n for n, s, *_ in solid if not s.Volume > 1]
collisions(solid, TOUCH)
loose(P, MADE)
for s in ('left', 'right'):                          # the battery on its way out
    q = dict((n, x) for n, x, *_ in P)
    way = block(BX - CELL[0], 260, BY, BY + CELL[1], BZ, BZ + CELL[2])
    way = way if s == 'left' else other(way)
    for n, x, *_ in solid:
        if n.split()[0] not in ('door', 'latch', 'battery') and n != 'guards' and (v := x.common(way).Volume) > 1:
            print(f'! battery {s} cannot leave: {n}, {v:.0f} mm3')
step('collisions')
METAL = ('core', 'tripod block') + (('door left', 'door right') if FRAME else ())
mass, cg = balance(solid, METAL, (*MADE, 'tripod block'))
extra = 60                                           # cables, screws, small boards [E]
print(f'RESULT {STYLE}: weight {mass + extra:.0f} g with {extra} g for cables and screws; centre of gravity x {cg.x:.1f} y {cg.y:.1f} z {cg.z:.1f}')
hard = Part.makeCompound([s for n, s, *_ in solid if 'strap' not in n])
b = hard.optimalBoundingBox(False)
print(f'RESULT {STYLE}: overall {b.XLength:.0f} x {b.ZLength:.0f} x {b.YLength:.1f} mm without straps')
if WIDE:
    deep = [Part.makeLine(V(x, 0, ZC + 20), V(x, 20, ZC + 20)).common(nose_full).BoundBox.YMin for x in (92, 100, 110, 118)]
    print(f'RESULT {STYLE}: the front falls to y ' + ', '.join(f'{y:.1f}' for y in deep) + ' at 92, 100, 110, 118 mm from the middle; a finger of 16 mm there stands before the microphones by ' + ', '.join(f'{16 - y:.0f}' for y in deep))
else:
    print(f'RESULT {STYLE}: room for fingers beside the front piece {W / 2 - NW:.1f} mm at the core, {W / 2 - xs(nose_full, 100, .01):.1f} at the microphones\' plane; lying on the core a finger of 16 mm reaches y {F0 - 16}')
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
