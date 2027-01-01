# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The camera as three layers: front piece (holds the microphone board), core (aluminium, one pocket from behind), back piece (plastic, screen
and controls), and what protects them. One layout, four rugged shapes to choose from by eye: in none do the microphones stand out. Shapes and fit, no details.
In hardware/case:

    STYLE=bevel freecadcmd sandwich.py     bevel, armour, exo, shield. FreeCAD 0.21; writes out/sandwich-STYLE.FCStd and .step (the made pieces);
                                           prints collisions, weight, balance, thickness in the hand, what touches first when it lies

    bevel   plastic in planes; the corners are blocks of rubber that end in the same planes
    armour    a jacket of rubber all round, a few broad lugs; the core is hardly seen
    exo     the aluminium shows: sides, corners, doors, a carrying handle; rubber only where it lands
    shield  the front is one folded aluminium plate, from the microphones to the sides; a rubber rail above and below

mm. X to the user's LEFT (seen from the front: to the right), Y from the microphones' plane (0) to the user, Z up from the bottom.
Stack: plate 0 to .5, mesh, gasket, board 1 to 2, foam, core's floor F0 to F1, pad, computer module, carrier, screen. Beside the board the
front piece is a hollow shell before the core; under the fingers a wedge of aluminium ("grip iron") fills it and takes the core's heat to the skin.
Nothing stands before the microphones' plane but the four corners (up to LOW), on which the camera lies on its face.
The camera head hangs upside down on the core's front, its plug over the slot. The batteries lie behind the core and go out at the sides; door,
strap posts, eyes, top keys and the bottom fitting all sit in notches of the rim that are open to the back: the core needs no cut from the side.
From the front it needs only a bevel along both side edges, where the skin slopes past its floor."""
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
STYLE = os.environ.get('STYLE', 'bevel')
assert STYLE in ('bevel', 'armour', 'exo', 'shield')
BEVEL, ARMOUR, EXO, SHIELD = (STYLE == s for s in ('bevel', 'armour', 'exo', 'shield'))

# ---- the layout, one for all
W, H, D = 244, 164, 43                               # the camera without guards, handle, straps, keys
FLAT, SLOPE, SIZE, YC = 77, 18, 16, 36.9             # front: flat to this x, then a bevel of so many degrees; corners cut; seam between core and back piece
LOW, HIGH = 3, D + 3.5                               # the corners: so far before the microphones, and the depth they reach behind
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
KEYX, KEYZ = 108, 20.5                               # column of keys beside the screen, row below it; controls are provisional
USB_X = 24.8                                         # USB-C below, its plug just beside a tripod plate of 38 mm
SLOT = (50, 57)                                      # both cables pass the core here, between batteries and carrier
CABLE_X = -54.7                                      # microphone board's flat cable, plug at its board's z -61.8 (the carrier's J8 is still at -42)
TIP = 37.4                                           # how far back the strap posts reach
EYES = 55                                            # posts in the top edge for a neck strap or a hook, x
RUBBER, ORANGE = (.085, .085, .09), (.93, .33, .03)
GRAPHITE, CAPS = (.27, .285, .30), (.47, .49, .51)
FRAME = (.60, .61, .62) if EXO else ALU             # exo: frame blasted and grey, the core behind it bright
BODY = (.22, .23, .24) if EXO else GRAPHITE
FRONT = (.36, .375, .39) if SHIELD else BODY


# ---- helpers
def outline(hw, hh, k, t=0, y=0, zc=H / 2):
    """Face: half width, half height, corners cut at 45 degrees; moved inwards by t."""
    hw, hh, k = hw - t, hh - t, k - t * (2 - math.sqrt(2))
    pts = [(hw, hh), (-hw, hh), (-hw, -hh), (hw, -hh)] if k <= .05 else \
        [(hw, hh - k), (hw - k, hh), (k - hw, hh), (-hw, hh - k), (-hw, k - hh), (k - hw, -hh), (hw - k, -hh), (hw, k - hh)]
    q = [V(x, y, zc + z) for x, z in pts]
    return Part.Face(Part.makePolygon(q + q[:1]))


def prism(y0, y1, *a, **kw):
    return outline(*a, y=y0, **kw).extrude(V(0, y1 - y0, 0))


def block(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def edged(s, y, size):
    """Edge of s at depth y cut."""
    return s.makeChamfer(size, rim(s, y))


def keep(s, p, n):
    """What of s lies on that side of the plane through p to which n points."""
    n = V(*n).normalize()
    u = n.cross(V(.31, .52, .8)).normalize() * 500
    v, p = n.cross(u), V(*p)
    q = [p + u + v, p - u + v, p - u - v, p + u - v]
    return s.common(Part.Face(Part.makePolygon(q + q[:1])).extrude(n * 1000))


def less(s, tools):
    """Cuts one after the other: all at once goes wrong where many planes coincide."""
    for t in tools:
        s = s.cut(t)
    return s


def across(pts, z0, z1):
    """A section seen from above, x and y, pulled from z0 to z1."""
    q = [V(x, y, z0) for x, y in pts]
    return Part.Face(Part.makePolygon(q + q[:1])).extrude(V(0, 0, z1 - z0))


other = lambda s: s.mirror(V(0, 0, 0), V(1, 0, 0))
pair = lambda s: [s, other(s)]
upside = lambda s: s.mirror(V(0, 0, ZC), V(0, 0, 1))
both = lambda pts: [(s * x, z) for x, z in pts for s in (1, -1)]


def pill(w, h, r, y0, y1, x, z):
    b = Part.makeBox(w, y1 - y0, h, V(x - w / 2, y0, z - h / 2))
    return b.makeFillet(r, [e for e in b.Edges if e.BoundBox.YLength > y1 - y0 - .01])


REAL = 1.05                                          # holes over the microphones, radius


def xs(shape, z, y):
    """How far the side of a shape reaches at this height and depth."""
    return Part.makeLine(V(0, y, z), V(200, y, z)).common(shape).BoundBox.XMax


# ---- outer shapes
HW, HH = W / 2, H / 2
bevel = lambda x: max(x - FLAT, 0) * math.tan(math.radians(SLOPE))      # the front's depth beside the microphones


def fronts(s, t):
    """What of s lies behind the front's planes, moved back by t: a long bevel to the sides, a steep one above and below, one over each corner."""
    a = math.radians(SLOPE)
    for i in (1, -1):
        s = keep(s, (i * FLAT, t, 0), (-i * math.sin(a), math.cos(a), 0))
        s = keep(s, (0, t, ZC + i * (HH - 5.6)), (0, 5.6, -i * 11.5))
        for j in (1, -1):
            s = keep(s, (i * 72.7, t, ZC + j * 72.7), (-i * 11.5, 43, -j * 11.5))
    return s


def front_outer(t=0):
    """The whole face, as wide as the camera; t: the hollow behind it, wall t."""
    return fronts(prism(t, 20, HW, HH, SIZE, t=t), t)


def back_outer(t=0):
    y1 = D - t
    return edged(prism(YC - (1 if t else 0), y1, HW, HH, SIZE, t=t), y1, 4 - t * (2 - math.sqrt(2)))


side = prism(0, D + 5, HW, HH, SIZE)                 # what all sides are measured on
core_outer = prism(F0, YC, HW, HH, SIZE)
core_outer = fronts(core_outer.makeChamfer(.5, rim(core_outer, F0) + rim(core_outer, YC)), WALL)      # at the sides the skin lies on it
back_full = back_outer()
body = core_outer.fuse(back_full)                    # the outer shape behind the front piece
nose_full = front_outer()
step('outer shapes')

# ---- front piece
field = dict(hw=73.5, hh=73, k=14)
mid = prism(-1, 9, *field.values())                  # seen through: where the board lies behind the plate
front = nose_full.cut([front_outer(WALL), mid]).cut(core_outer)
board_y0 = .9
front = front.cut(prism(board_y0, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT))
NOSE_SCREWS = both([(78.9, z) for z in (52, ZC + 11.5, H - 26)])
HOLES = [(69, -69), (-69, -69), (69, 68), (-62, 62), (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9)]      # the board's, from its middle
STANDS = [(x, ZC + z) for x, z in HOLES if (x, z) != (-50.6, -44)]             # screws from the core's back through spacers into nuts soldered to the board; not at the one in the flat cable's way
free = prism(board_y0 - .1, F0 + 1, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT)
front = front.fuse([cyl(2.9, 1.5, F0, x, z).common(nose_full).cut(free) for x, z in NOSE_SCREWS]).cut([cyl(1.5, 6, F0 + 1, x, z) for x, z in NOSE_SCREWS])
IRON_X, IRON_Z = 88, (40, 124) if not SHIELD else (26, 138)        # the grip iron, from this x outwards
if not SHIELD:                                       # there the iron, with or without rubber, is the front
    front = front.cut(pair(block(IRON_X, 200, -9, 30, *IRON_Z)))
front = front.removeSplitter()
step('front piece')

# ---- core
def door_room(g=0.):
    return block(DOOR_X - g, 200, BY - g, 36.8 + g, -20, DOOR_Z + g)


anchors = [(z, xs(side, z, 20)) for z in POSTS]
def anchor(z, x, what):
    """Strap post and its pocket, 4.2 mm free all round for a 4 mm cutter."""
    return dict(wall=block(x - 12.6, 200, F0 + 1, 60, z - 8.5, z + 8.5), hole=block(x - 10.6, 200, 18.8, 60, z - 6.8, z + 6.8), post=pill(5.2, 5.2, 1.2, F0 + 1, TIP, x - 3.7, z))[what]


def eye(what):
    """The same in the top edge."""
    return dict(wall=block(EYES - 8.5, EYES + 8.5, F0 + 1, 60, H - 12.6, 300), hole=block(EYES - 6.8, EYES + 6.8, F1, 60, H - 10.6, 300), post=pill(5.2, 5.2, 1.2, F0 + 1, TIP, EYES, H - 3.7))[what]


anchor_all = lambda what: [p for z, x in anchors for p in pair(anchor(z, x, what))] + ([] if EXO else pair(eye(what)))      # exo has its handle
BACK_SCREWS = both([(KEYX, ZS - 17), (KEYX, ZS + 17)])      # under the key caps beside the middle one; the back piece has no seats for them yet
LOW_SCREWS = [(0, KEYZ + 1)]                         # under the middle key of the row below
BOARD_SCREWS = both([(82.5, 37.5), (82.5, -37.5), (23.5, -37.5)])
MODULE = both([(24, 35.5), (24, 2.5)])
TOPX, TOPY = 80, (18, 32)                            # the two keys on the top edge, 20 wide
room = prism(F1, 60, W / 2, H / 2, SIZE, t=RIM)
stays = [cyl(3, F0 + 1, YC, *p) for p in BACK_SCREWS] + [w.common(core_outer) for w in anchor_all('wall')]
room = fronts(room, WALL + 2.6).cut(stays)
core = core_outer.cut([room, block(28, DOOR_X, BY - .3, F1 + 1, 5.5, 45), block(-DOOR_X, -28, BY - .3, F1 + 1, 5.5, 45)])
core = core.fuse([cyl(3, F1 - .5, YB - 1.51, x, ZB + z) for x, z in BOARD_SCREWS] + [cyl(2.6, F1 - .5, YB - 1.51 - 2.8, x, ZB + z) for x, z in MODULE]).removeSplitter()
TOP_ROOM = lambda g, x: block(x - 10 - g, x + 10 + g, TOPY[0] - g, 60, H - 9, H + 9)
USB_HOLE = block(USB_X - 6.3, USB_X + 6.3, F1, 60, -1, RIM + .1)
FIT = block(-16.3, 16.3, F1, 60, -1, 9)              # tripod block
core = core.cut(pair(door_room(GAP).fuse(block(60, DOOR_X, BY - .3, 37, BZ - .3, 44.8))) + anchor_all('hole') + [block(-9.5, 9.5, 0, 30, *SLOT), block(CABLE_X - 11.5, CABLE_X + 11.5, 0, 30, *SLOT), USB_HOLE, FIT] +
                pair(TOP_ROOM(.25, TOPX)) +
                [cyl(1.1, 0, F1 + 1, *p) for p in NOSE_SCREWS + STANDS] + [cyl(1.25, F1 + 2, 60, *p) for p in BACK_SCREWS] + [cyl(1.25, F0 + .8, F1 + 1, *p) for p in LOW_SCREWS] +
                [cyl(1.05, F0 + 1, 60, x, ZB + z) for x, z in BOARD_SCREWS + MODULE] + [cyl(.9, F0 - 1, F1, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])])
core = core.fuse([p.common(body) for p in anchor_all('post')]).removeSplitter()
step('core')

# ---- back piece
in_keys = [(s * KEYX, ZS + z) for s in (1, -1) for z in (42, 21, 0, -21, -42)]
ROW = [(x, KEYZ) for x in (-60, -30, 0, 30, 60)]
ROCK = [(s * (KEYX - 6), KEYZ) for s in (1, -1)]     # the two rockers in the lower corners, flush with the column's outer edge
KEYS = [(14, *p) for p in in_keys] + [(20, *p) for p in ROW] + [(26, *p) for p in ROCK]      # wide, x, z; for gloves, 7 to 10 apart
KH, KR, CAP = 14, 1.5, 1.1                           # high, corners, above the back
FRAME_UP = 2.2                                       # the frame round the screen stands above glass and keys
GLASS = lambda g, y0, y1: pill(194 + 2 * g, 119 + 2 * g, 2 + g, y0, y1, 0, ZS)
back = back_full.cut(back_outer(WALL))
lip = prism(YC - 1.5, YC + 1.5, HW, HH, SIZE, t=RIM + .15).fuse(prism(YC + .05, YC + 1.5, HW, HH, SIZE, t=1.2)).cut(prism(YC - 2, YC + 2, HW, HH, SIZE, t=RIM + 1.4))
lip = lip.cut([*pair(door_room(1).fuse(block(DOOR_X - 1, 200, 0, 60, -1, 12))), *anchor_all('wall'), block(-17, 32, 0, 60, -1, 9), *pair(block(TOPX - 11, TOPX + 11, 0, 60, H - 9, H)),
               *[cyl(3.6, 0, 60, *p) for p in BACK_SCREWS + NOSE_SCREWS]])
back = back.fuse(lip)
add = [prism(D - 4, D - 1, 99, 62, 2, zc=ZS).common(back_full)] + pair(block(28, DOOR_X - .6, F1 + .3, D - 1, 45, 46.1))
add += [w.common(back_full) for w in anchor_all('wall')]
add += [block(USB_X - 6, USB_X + 6, F1 + .3, YC + 2, 0, RIM).common(body)] + pair(block(TOPX - 10, TOPX + 10, TOPY[1] + .3, YC + 2, H - RIM, H + 1).common(body))
ring = edged(prism(D - 1, D + FRAME_UP, 100.5, 62.9, 5, zc=ZS), D + FRAME_UP, 1)
add += [ring.cut(Part.makeLoft([outline(97.2, 59.7, 2, y=D - 2, zc=ZS).OuterWire, outline(97.2, 59.7, 2, y=D, zc=ZS).OuterWire, outline(98.8, 61.3, 2, y=D + 3, zc=ZS).OuterWire], True, True))]
back = back.fuse(add)
usb = pill(9.4, 3.6, 1.7, -5, 15, 0, 0)
usb.rotate(V(0, 0, 0), V(1, 0, 0), 90)
usb.translate(V(USB_X, 27, 0))
cuts = pair(door_room(GAP).fuse(block(DOOR_X - GAP, 200, 0, 36.9, -9, DOOR_Z + GAP)))
cuts += pair(block(27, 120, 0, 37.3, 4, 45)) + [h.common(block(-200, 200, 0, TIP + .1, 0, 300)) for h in anchor_all('hole')] + [usb, FIT.common(block(-200, 200, 0, 36.9, -9, 99))]
cuts += [GLASS(.2, D - 1.4, 60), prism(30, 60, 92.3, 57.6, 1, zc=ZS)] + [pill(w + .6, KH + .6, KR + .3, 30, 60, *p) for w, *p in KEYS]
cuts += [cyl(1.4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS] + pair(block(KEYX - 4.5, KEYX + 4.5, 37.3, 38.6, 46.5, 64))
back = back.cut(cuts)
step('back piece')

# ---- doors, with the corner of the case on them
door = body.common(door_room(0)).cut(block(0, BX + 1.2, 0, 60, BZ - .6, 45))
step('doors')

# ---- hand straps
def strap(off, thick, pts, a=0, b=1):
    """Along the curve through pts, from a to b of its length."""
    c = Part.BSplineCurve()
    c.interpolate([V(x, 0, z) for x, z in pts])
    at = [c.FirstParameter + (c.LastParameter - c.FirstParameter) * (a + (b - a) * i / 40) for i in range(41)]
    p, tang = [c.value(t) for t in at], [c.tangent(t)[0] for t in at]
    norm = [V(t.z, 0, -t.x) for t in tang]
    shift = lambda k: [a + b * k for a, b in zip(p, norm)]
    a, b = shift(off), shift(off + thick)
    return Part.Face(Part.makePolygon(a + b[::-1] + a[:1]))


(za, xa), (zb, xb) = anchors
LINE = [(xa - 3.2, za + 1), (xa + 7, za + 5), (xa + 23, 72), (xa + 35, (za + zb) / 2), (xa + 23, 127 + zb - 146), (xb + 9, zb - 6), (xb - 3.2, zb - 1)]
web = strap(0, 1.6, LINE).extrude(V(0, TIP - 19.4, 0))
web.translate(V(0, 19.2, 0))
web = web.cut([anchor(z, x, 'post') for z, x in anchors])
cushion = strap(1.65, 4, LINE, .24, .76).extrude(V(0, 27, 0))
cushion.translate(V(0, 15, 0))
step('straps')

# ---- what protects it, grips, latches. Built for the left side, mirrored
OUT = dict(bevel=(6, 4, 20, 5), armour=(6, 4, 22, 6), exo=(5, 4, 15, 3), shield=(6, 4, 18, 5))[STYLE]      # beyond side, beyond top, corner cut, front edge


def hull(t=0):
    """The block that the guards are cut from; inwards by t."""
    a, b, k, c = OUT
    s = prism(-LOW + t, HIGH - t, HW + a, HH + b, k, t=t)
    return edged(edged(s, -LOW + t, c), HIGH - t, 3)


def horn(s, x0, z0, chop):
    """The upper corner of s beyond x0 and z0 (from the middle); its flanks lean back from the front's planes, its inner corner is chopped."""
    for p, n in (((x0, 0, 0), (1, 0, 0)), ((0, 0, ZC + z0), (0, 0, 1)), ((x0, bevel(x0), 0), (1, .95, 0)), ((0, 12, ZC + z0), (0, .6, 1)), ((chop / 2, 6, ZC + chop / 2), (1, .9, 1))):
        s = keep(s, p, n)
    return s


def middle(t=0):
    """armour: the rubber between the corners: it goes on where the plate ends."""
    s = edged(prism(t, HIGH - t, HW + OUT[0], HH + OUT[1], OUT[2], t=t), HIGH - t, 3)
    a = math.radians(14)
    for n in ((-math.sin(a), math.cos(a), 0), (math.sin(a), math.cos(a), 0), (0, .7, -.7), (0, .7, .7)):
        s = keep(s, (-math.copysign(78, n[0]) + n[0] * t if n[0] else 0, n[1] * t, ZC - math.copysign(76.6, n[2]) + n[2] * t if n[2] else 0), n)
    return s


CORNER = dict(bevel=(91.5, 44, 149), armour=(93, 42, 146), exo=(94, 46, 153), shield=(92, 46, 152))[STYLE]
UPPER = (96, 50, 157) if BEVEL else (max(CORNER[0], 95), *CORNER[1:])
half = block(0, 300, -50, 100, -100, 400)
inside = Part.makeLoft([outline(116.2, 77.8, 8, y=D - .5).OuterWire, outline(119, 80.6, 8, y=HIGH + .1).OuterWire], True, True)     # free for screen and keys
slant = lambda s: keep(s, (UPPER[0], 0, H), (1, 0, -1))      # beside the button it falls off
lump, upper = horn(hull(), *CORNER), slant(horn(hull(), *UPPER))
brow = Part.Face(Part.makePolygon([V(-96, y, z) for y, z in ((D - 1, H - 4.4), (D + 6.5, H - 2.5), (D + 6.5, H + 1), (D + 1, H + 4), (D - 1, H + 4), (D - 1, H - 4.4))])).extrude(V(192, 0, 0))
strip = lambda pts, z0, z1: across([(x, bevel(x) + y) for x, y in pts], z0, z1)        # y counted from the front's surface
guard = [upper, upside(lump)]
if SHIELD:                                           # corner to corner in one bracket; the fingers reach over its edge into the window
    edge = keep(keep(hull(), (115, 9, 0), (1, .6, 0)), (77, -2.2, 0), (-math.sin(math.radians(SLOPE)), math.cos(math.radians(SLOPE)), 0))
    edge = edge.common(block(112, 200, -9, 60, 0, H))
    window = [V(HW, y, z) for y, z in ((18, 55), (18, 145), (24, 151), (31, 151), (37, 145), (37, 55), (31, 48), (24, 48), (18, 55))]
    guard = [guard[0].fuse(guard[1]).fuse(edge.cut(Part.Face(Part.makePolygon(window)).extrude(V(20, 0, 0))))]
gate = block(DOOR_X - .3, 200, BY - .3, 37.1, -20, DOOR_Z + .3)      # where the door is
if ARMOUR:                                           # in pieces: fused they make an invalid solid
    guard = [less(g, [gate, middle(), inside]) for g in guard] + [less(middle().common(half), [gate, inside, prism(-9, 9, 77.5, 76.5, 8)])]
    deep = [middle(2.4), horn(hull(2.4), *UPPER), upside(horn(hull(2.4), *CORNER))]
    lugs = [block(x - 3, x + 3, 8, 60, z, z + 30) for z, xs_ in ((H - 9, (0, 20, 38)), (-21, (48, 68, 88))) for x in xs_] + [block(89, 200, -9, 60, z - 3, z + 3) for z in range(46, 120, 18)]
    guard = [less(g, [less(l, deep) for l in lugs]) for g in guard]
    guard += [brow.common(half).cut(guard[-1]), less(strip([(88, .5), (121, .5), (121, 1.95), (88, 1.95)], *IRON_Z), [guard[-1], gate])]
slot = [block(x - 13, 200, F0 + 1, 38.6, z - s, z + 8.5) for (z, x), s in zip(anchors, (8.5, 11))]      # the strap's way
low = block(DOOR_X, 200, BY, 36.8, -20, DOOR_Z)
free = [body, front_outer(1)] + slot + [block(TOPX - 13, TOPX + 13, 15, 35, H, 300), block(EYES - 9, EYES + 9, F0 + 1, 38.6, H, 300), block(-9, 36, -20, 80, -20, .01), gate]
guard = [less(g, (free if ARMOUR else [inside] + free) if i < 3 else free[:1] if i == 3 else []) for i, g in enumerate(guard)]
guard = Part.makeCompound([x for g in guard for x in g.Solids])
cover = hull().common(low).cut(body)                 # the battery door's own guard
lx = HW + OUT[0]
cover = cover.cut(block(lx - 3, 200, 19, 34, 19.5, 42.5))
latch = block(lx - 2.9, lx - 1.2, 19.5, 33.5, 20, 42).fuse(block(lx - 1.3, lx + .6, 24, 29, 21.5, 40.5))
step('guards')

grip = None
END = FLAT + (F0 - 2.2) / math.tan(math.radians(SLOPE))      # from here outwards the core itself lies under the skin
if BEVEL:
    iron = across([(IRON_X + .3, bevel(88.3) + 2), (END, F0 - .2), (END, F0), (IRON_X + .3, F0)], IRON_Z[0] + .3, IRON_Z[1] - .3)
    b = bevel
    grip = across([(88.3, b(88.3) - 1.2), (121, b(121) - 1.2), (124.2, 16.2), (124.2, 31), (122, 33.5), (122, b(122) + 2), (88.3, b(88.3) + 2)], IRON_Z[0] + .3, IRON_Z[1] - .3)
    grip = grip.cut(block(121.9, 200, F0 - .01, 60, 0, 63.5))
    groove = [(80, b(80) - 9), (130, 0), (130, 40), (123, 40), (123, 16.8), (120.6, b(120.6) + .6), (80, b(80) + .6)]
    grip = grip.cut([across(groove, z - 1.9, z + 1.9) for z in range(47, 124, 10)])
elif ARMOUR:
    iron = across([(88.3, bevel(88.3) + 2), (END, F0 - .2), (END, F0), (88.3, F0)], IRON_Z[0] + .3, IRON_Z[1] - .3)
elif EXO:
    iron = across([(88.3, bevel(88.3)), (122, bevel(122)), (122, bevel(122) + 2.2), (END, F0), (88.3, F0)], IRON_Z[0] + .3, IRON_Z[1] - .3)
    iron = iron.cut([strip([(80, -5), (130, -5), (130, 1.5), (80, 1.5)], z - 2, z + 2) for z in range(47, 124, 10)])
else:
    iron = across([(88.3, bevel(88.3) + 2.3), (END - .4, F0 - .05), (END - .4, F0), (88.3, F0)], *IRON_Z)
    bars = [ZC + 21 * i for i in (-1.5, -.5, .5, 1.5)]
    front = front.cut([p for z in bars for p in pair(strip([(92, -2), (111, -2), (111, 1.2), (92, 1.2)], z - 6.5, z + 6.5))])
    grip = Part.makeCompound([strip([(92, 1.2), (92, 0), (93.5, -1.3), (109.5, -1.3), (111, 0), (111, 1.2)], z - 6.5, z + 6.5) for z in bars])
iron = iron.cut(door_room(GAP))
if grip:
    grip = grip.cut(door_room(GAP))
step('grips')

METALS = ['core', 'tripod block', 'grip iron left', 'grip iron right']
DRESS = []                                           # (name, shape, colour, grams)
heads = []
def bolt(x, y, z, r=3.2):
    """Head of a screw, its face at y; with its seat."""
    hexa = Part.Face(Part.makePolygon([V(x + 1.9 * math.cos(a), y - 1, z + 1.9 * math.sin(a)) for a in [math.pi / 3 * i for i in range(7)]])).extrude(V(0, 2.8, 0))
    heads.append(cyl(r, y, y + 3, x, z).cut(hexa))
    return cyl(r + .3, y - 9, y + 3, x, z)


if BEVEL:
    guard = guard.cut([bolt(109, -.8, ZC + s * 64) for s in (1, -1)])
if SHIELD:
    seats = [bolt(85, bevel(85) - .9, ZC + z) for z in (-52, -18, 18, 52)]
    front, iron = front.cut(seats + [other(s) for s in seats]), iron.cut(seats)
if EXO:                                              # metal corners with tips of rubber
    shoe = keep(hull(), (HW, 0, ZC + HH - 23), (1, 0, 1))
    shoes = Part.makeCompound([guard.common(s) for s in (shoe, upside(shoe))])
    guard = guard.cut([shoe, upside(shoe)]).cut([block(0, 200, -9, -LOW + 1.2, -50, 300), block(0, 200, HIGH - 1.2, 90, -50, 300)])
    pad = cover.common(upside(shoe))
    cover = cover.cut(upside(shoe))
    metal_door = door.fuse(cover).removeSplitter()
    DRESS += [('shoes', Part.makeCompound(pair(shoes)), RUBBER, None)]
    bar = block(HW, HW + OUT[0], 16, 34, 63.5, 127.5)    # between the corners a flat bar, the strap's posts at its two ends
    bar = bar.makeChamfer(2.5, [e for e in bar.Edges if e.BoundBox.XMin > HW + 1])
    stud = [Part.makeCylinder(r, 3, V(HW + OUT[0] - d, 25, z), V(1, 0, 0), a) for z in (72, 119) for r, d, a in ((3.5, 1.2, 360),)]
    DRESS += [('side bars', Part.makeCompound(pair(bar.cut(stud))), FRAME, None)]
    poly = lambda pts: Part.Face(Part.makePolygon([V(x, 17, H + z) for x, z in pts + pts[:1]]))
    mirrored = lambda pts: pts + [(-x, z) for x, z in pts[::-1]]
    handle = poly(mirrored([(69, 0), (69, 4), (59, 14), (59, 40), (50, 49)])).cut(poly(mirrored([(36, 4), (46, 14), (46, 32), (42, 36)]))).extrude(V(0, 16, 0))
    handle = handle.makeChamfer(1.5, [e for e in rim(handle, 17) + rim(handle, 33) if e.BoundBox.ZMax > H + 4.1])
    sleeve = block(-38, 38, 14.8, 35.2, H + 34, H + 51)
    sleeve = sleeve.makeChamfer(3.5, [e for e in sleeve.Edges if e.BoundBox.XLength > 70]).cut(handle)
    sleeve = sleeve.cut([block(x - 1.5, x + 1.5, 0, 60, H + 49.8, H + 60) for x in range(-30, 31, 10)])
    DRESS += [('handle', handle, FRAME, None), ('handle sleeve', sleeve, RUBBER, None)]
    METALS += ['handle', 'corners', 'side bars', 'door left', 'door right']
if SHIELD:
    METALS += ['front piece']
if not EXO:
    DRESS += [('guards', Part.makeCompound(pair(guard)), RUBBER, None)]
else:
    DRESS += [('corners', Part.makeCompound(pair(guard)), FRAME, None)]
front = less(front, [q for g in guard.Solids + (shoes.Solids if EXO else []) for q in pair(g)] + pair(door_room(GAP))).removeSplitter()
front = max(front.Solids, key=lambda x: x.Volume)      # without crumbs under the lugs
if heads:
    DRESS += [('screws', Part.makeCompound([q for h in heads for q in pair(h)]), STEEL, 6)]
DRESS += [('port cover', block(USB_X - 8.5, USB_X + 9, 20, 34, -2, -.05), RUBBER, 1)]
for name, f in (('left', lambda s: s), ('right', other)):
    DRESS += [(f'grip iron {name}', f(iron), FRAME, None), (f'latch {name}', f(latch), ORANGE, 2)]
    DRESS += [(f'door guard {name}', f(pad if EXO else cover), RUBBER, None)]
    if grip:
        DRESS += [(f'grip {name}', f(grip), RUBBER, None)]
if EXO:
    door = metal_door
step('dress')

# ---- what goes in
mics = [(-x, ZC + z) for x, z in MICS]
plate = prism(0, .5, *field.values()).cut([cyl(7.5, -1, 1, 0, ZC), Part.makeCompound([cyl(REAL, -1, 1, x, z) for x, z in mics])])
if SHIELD:                                           # there it is the same sheet, thinned over the microphones
    front = front.fuse(plate).removeSplitter()
mesh = prism(.5, .6, *field.values(), t=.3).cut(cyl(8, 0, 3, 0, ZC))
array = prism(1, 2, BOARD_W / 2, BOARD_H / 2, BOARD_CUT).cut(cyl(8, 0, 3, 0, ZC))
array = array.cut([cyl(1.1, 0, 3, *p) for p in STANDS]).cut(Part.makeCompound([cyl(.4, 0, 3, x, z) for x, z in mics]))
rings = Part.makeCompound([cyl(.9, .97, 1, x, z).cut(cyl(.4, 0, 2, x, z)) for x, z in mics])
chips = [block(50, 64, 2, 3.8, ZC - 62, ZC - 48), block(CABLE_X - 12, CABLE_X + 12, 2, 4.2, ZC - 61.8, ZC - 56.8), block(-74, -66, 2, 7, ZC - 50, ZC - 38), *[block(x - 4, x + 4, 2, 5.5, ZC + 64, ZC + 72) for x in (-50, -40, 40, 50)]]
cam = [block(-12.5, 12.5, 9.88, 11, ZC - 9.46, ZC + 14.4).cut([cyl(1.1, 5, 12, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])]), block(-5.4, 5.4, 5.81, 9.88, ZC - 5.4, ZC + 5.4),
       Part.makeCone(3.475, 3.2, 4.23, V(0, 5.81, ZC), V(0, -1, 0)).cut(cyl(2.5, 0, 2.2, 0, ZC)), block(-9.8, 9.8, 11, 13.75, ZC - 9.46, ZC - 3.75), block(-4.45, 4.45, 9.2, 9.88, ZC + 5.4, ZC + 12.7)]
camera = cam[0].fuse(cam[1:])
spacers = [cyl(2.2, 11, F0, x, ZC + z).cut(cyl(1.1, 5, 20, x, ZC + z)) for x, z in both([(10.5, 12.4), (10.5, -.1)])]
lens_ring = cyl(7.3, .1, 5.6, 0, ZC).cut([Part.makeCone(6.3, 3.9, 2.2, V(0, .1, ZC), V(0, 1, 0)), cyl(3.9, 0, 6, 0, ZC)])
foam = prism(7.2, F0 - .1, 74, 74, 6).cut([block(-14, 14, 0, 20, ZC - 12, ZC + 17), block(-12, 12, 0, 20, SLOT[0] - 2, ZC), block(CABLE_X - 13, CABLE_X + 13, 0, 20, 10, SLOT[1] + 2), *[cyl(2.6, 0, 20, *p) for p in STANDS]])
PT = ZB + 36
cam_cable = [block(-8, 8, 12.6, 12.8, SLOT[0] + 2, ZC - 9.4), block(-8, 8, 12.6, YB + 1.6, SLOT[0] + 1.8, SLOT[0] + 2), block(-5.8, 5.8, YB + 1.4, YB + 1.6, SLOT[0] + 2, PT)]
ffc = [block(CABLE_X - 10.2, CABLE_X + 10.2, *s) for s in ((4.5, 4.8, ZC - 64, SLOT[0] + 2), (4.5, YB - 3.6, SLOT[0] + 2, SLOT[0] + 2.3), (YB - 3.9, YB - 3.6, SLOT[0] + 2.3, ZB - 41.2))]
cell = pill(CELL[0], CELL[2], 2, BY, BY + CELL[1], BX - CELL[0] / 2, BZ + CELL[2] / 2)
ctc = [block(28.8, BX - CELL[0] - .2, 17, 36, 12, 42), other(block(28.8, BX - CELL[0] - .2, 17, 36, 6, 42))]
fitting = block(-16, 16, F1 + .1, 36.7, 0, 9.5).fuse(block(-19, 19, F1 + .1, 36.7, 11, 27)).fuse(block(-16, 16, F1 + .1, 36.7, 9, 12)).cut([Part.makeCylinder(3.1, 15, V(0, 27, -1)), *[cyl(1.25, 0, 60, *p) for p in LOW_SCREWS]])
top = [prism(*TOPY, HW, HH, SIZE, t=-1.6).common(block(s * TOPX - 10, s * TOPX + 10, *TOPY, H - 7, H + 9)) for s in (1, -1)]
raised = back_full.copy()                            # key caps: the back's own surface, higher
raised.translate(V(0, CAP, 0))
keys = [raised.common(pill(w, KH, KR, D - 9, D + 2, *p)).cut(back_outer(1.6)) for w, *p in KEYS]
KY = 37.6
keyboard = [b.cut([cyl(4, 30, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]) for b in [block(s * KEYX - 4.2, s * KEYX + 4.2, KY, KY + .8, 47, ZS + 46) for s in (1, -1)] + [block(-98, 98, 37.6, 38.4, 14, 27)]]
screen_el = block(-36.0 - 18, 54, D - 14.2, D - 5.2, ZS - 39.2, ZS + 32.8)
plugs = [block(-109, -86.5, YB + .3, YB + 7.8, ZB + 14.5, ZB + 34), block(2.5, 22.5, D - 14, D - 6.5, ZS + 27.5, ZS + 52)]
screen_el = screen_el.cut(plugs[1])
P = [('front piece', front, FRONT, None), ('core', core, ALU, None), ('back piece', back, BODY, None),
     ('plate', plate, FRONT, round(plate.Volume * .00785)), ('mesh', mesh, (.03, .03, .03), 1), ('array board', array, GREEN, 48), ('sound holes', rings, GOLD, 0),
     ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, 2, z - 1.75) for x, z in mics]), (.9, .9, .88), 8), ('array chips', Part.makeCompound(chips), DARK, 12),
     ('camera', camera, (.05, .12, .07), 4), ('camera spacers', Part.makeCompound(spacers), GOLD, 1), ('spacers', Part.makeCompound([cyl(2, 2, F0, *p).cut(cyl(1.1, 0, 20, *p)) for p in STANDS]), GOLD, 4), ('lens', cyl(2.5, 1.9, 2.1, 0, ZC), (.05, .05, .15), 0), ('lens ring', lens_ring, BLACK, 1),
     ('foam', foam, (.17, .17, .18), 4), ('camera cable', Part.makeCompound(cam_cable), (.9, .9, .88), 2), ('flat cable', Part.makeCompound(ffc), (.9, .9, .88), 3),
     ('heat pad', block(-3, 14.5, F1, F1 + 1, ZB + 14, ZB + 32), (.85, .55, .65), 1), ('tripod block', fitting, STEEL, None),
     ('screen', GLASS(0, D - 1.3, D - .2).fuse(prism(D - 5, D - 1.3, 92.03, 57.33, 1, zc=ZS)), BLACK, 290), ('screen picture', block(-86.1, 86.1, D - .2, D - .15, ZS - 53.8, ZS + 53.8), (.1, .16, .3), 0),
     ('screen electronics', screen_el, DARK, 116), ('cable plugs', Part.makeCompound(plugs), BLACK, 20),
     ('keys', Part.makeCompound(keys), CAPS, 14), ('key board', Part.makeCompound(keyboard), GREEN, 18), ('key freeze', top[0], CAPS, 2), ('key capture', top[1], ORANGE, 2),
     ('battery sheet', Part.makeCompound(pair(block(28, DOOR_X - 2, 36.8, 37.2, 5.7, 44.8))), (.9, .9, .88), 2)]
for name, f in (('left', lambda s: s), ('right', other)):
    P += [(f'door {name}', f(door), FRAME if EXO else BODY, None), (f'battery {name}', f(cell), (.16, .16, .17), 100),
          (f'battery contacts {name}', ctc[name == 'right'], GOLD, 5), (f'strap {name}', f(web), ORANGE, 15), (f'strap pad {name}', f(cushion), RUBBER, 12)]
P += DRESS + carrier(YB, ZB)
step('list')

if SHIELD:
    P = [p for p in P if p[0] != 'plate']

# ---- pulled apart
FAR = {'plate': (0, -262, 0), 'ring': (0, -262, 0), 'mesh': (0, -240, 0), 'front piece': (0, -200, 0), 'array board': (0, -145, 0), 'sound holes': (0, -145, 0), 'microphones': (0, -145, 0), 'array chips': (0, -145, 0),
       'foam': (0, -108, 0), 'lens ring': (0, -76, 0), 'lens': (0, -64, 0), 'camera': (0, -64, 0), 'spacers': (0, -20, 0), 'camera spacers': (0, -20, 0), 'camera cable': (0, 20, 0), 'flat cable': (0, 20, 0), 'heat pad': (0, 25, 0),
       'computer module': (0, 50, 0), 'carrier board': (0, 75, 0), 'carrier parts': (0, 75, 0), 'tripod block': (0, 60, 0), 'battery sheet': (0, 95, 0), 'cable plugs': (0, 110, 0), 'key board': (0, 120, 0), 'keys': (0, 135, 0),
       'key freeze': (0, 0, 35), 'key capture': (0, 0, 35), 'handle': (0, 0, 60), 'handle sleeve': (0, 0, 60), 'screws': (0, -262, 0), 'back piece': (0, 170, 0), 'screen electronics': (0, 225, 0), 'screen': (0, 235, 0), 'screen picture': (0, 235, 0)}
for s, x in (('left', 1), ('right', -1)):
    FAR |= {f'door {s}': (x * 120, 0, 0), f'battery {s}': (x * 95, 0, 0), f'battery contacts {s}': (0, 40, 0), f'strap {s}': (x * 45, 0, 0), f'strap pad {s}': (x * 45, 0, 0),
            f'door guard {s}': (x * 120, 0, 0), f'latch {s}': (x * 120, 0, 0), f'grip iron {s}': (0, -90, 0), f'grip {s}': (0, -130, 0)}
FAR = {n: FAR.get(n, (0, 0, 0)) for n, *_ in P}

# ---- checks
TOUCH = {('camera', 'lens'), ('camera', 'camera spacers'), ('camera', 'camera cable'), ('screen', 'screen electronics'), ('keys', 'key board'), ('array board', 'array chips'), ('array board', 'microphones'), ('array board', 'sound holes'),
         ('computer module', 'carrier board'), ('computer module', 'carrier parts'), ('carrier board', 'carrier parts'), ('core', 'heat pad')}
whole_plate = prism(0, .5, *field.values()).cut(cyl(7.5, -1, 1, 0, ZC))      # without its holes: quicker
solid = [p if p[0] != 'plate' else ('plate', whole_plate, *p[2:]) for p in P]
solid = [q for p in solid for q in ([(p[0], x, *p[2:]) for x in p[1].Solids] if p[0] == 'guards' else [p])]      # a compound gives wrong overlaps
MADE = ('front piece', 'core', 'back piece', 'door left', 'door right')
assert all(s.Volume > 1 for _, s, *_ in solid), [n for n, s, *_ in solid if not s.Volume > 1]
collisions(solid, TOUCH)
loose(P, MADE)
for s in ('left', 'right'):                          # the battery on its way out
    q = dict((n, x) for n, x, *_ in P)
    way = block(BX - CELL[0], 260, BY, BY + CELL[1], BZ, BZ + CELL[2])
    way = way if s == 'left' else other(way)
    for n, x, *_ in solid:
        if n.split()[0] not in ('door', 'latch', 'battery') and (v := x.common(way).Volume) > 1:
            print(f'! battery {s} cannot leave: {n}, {v:.0f} mm3')
step('collisions')
DRESSED = [n for n, *_ in DRESS]
mass, cg = balance(solid, METALS, (*MADE, *DRESSED, 'tripod block'))
extra = 60                                           # cables, screws, small boards [E]
print(f'RESULT {STYLE}: weight {mass + extra:.0f} g with {extra} g for cables and screws; centre of gravity x {cg.x:.1f} y {cg.y:.1f} z {cg.z:.1f}')
hard = Part.makeCompound([s for n, s, *_ in solid if 'strap ' not in n])
b = hard.optimalBoundingBox(False)
print(f'RESULT {STYLE}: overall {b.XLength:.0f} x {b.ZLength:.0f} x {b.YLength:.1f} mm without straps')
whole = [nose_full, body] + [x for n, x, *_ in DRESS if n.startswith(('grip', 'guards', 'corners'))]
def cutline(x, z=100):
    """Front and back of the camera at this place."""
    b = Part.makeCompound([Part.makeLine(V(x, -5, z), V(x, 60, z)).common(s) for s in whole]).BoundBox
    return b.YMin, b.YMax
at = {x: cutline(x) for x in (85, 95, 105, 112, 118, 121)}
print(f'RESULT {STYLE}: front / back / thickness beside the microphones: ' + '; '.join(f'x {x}: {a:.1f} / {b:.1f} / {b - a:.1f}' for x, (a, b) in at.items()))
hull = lambda f, g: sum(math.dist(p, q) for p, q in zip(f, f[1:])) + sum(math.dist(p, q) for p, q in zip(g, g[1:]))
xr = [95 + 27 * k / 60 for k in range(60)]
fr, bk = [(x, cutline(x)[0]) for x in xr], [(x, cutline(x)[1]) for x in xr]
print(f'RESULT {STYLE}: way round the side from x 95 in front to x 95 behind: {hull(fr, bk) + bk[-1][1] - fr[-1][1]:.0f} mm; strap webbing {TIP - 19.4:.0f} mm wide')
print(f'RESULT {STYLE}: strap posts {POSTS[1] - POSTS[0]:.0f} mm apart')
if EXO:
    print(f'RESULT {STYLE}: hangs from the handle (y 25) turned by {math.degrees(math.atan((cg.y - 25) / (H + 40 - cg.z))):.1f} degrees')
for what, sign in (('on its face', 1), ('on its back', -1)):       # what touches first
    ends = lambda x: (lambda b: b.YMin if sign > 0 else -b.YMax)(x.optimalBoundingBox(False))
    low = sorted({(round(ends(x), 1), n) for n, x, *_ in solid if 'strap' not in n})
    print(f'RESULT {STYLE}: lying {what}: ' + ', '.join(f'{n} {abs(y):.1f}' for y, n in low[:7]))
axis = Part.makeLine(V(0, -60, ZC), V(0, 60, ZC))
ahead = [(x.common(block(-300, 300, -60, -.02, -50, 300)), n) for n, x, *_ in solid if x.BoundBox.YMin < -.02]
print(f'RESULT {STYLE}: before the microphones\' plane: ' + ', '.join(f'{n} from {c.distToShape(axis)[0]:.0f} mm off the middle' for c, n in ahead))

if 'MILL' in os.environ:                             # MILL=1: is one side enough?
    notes = {}
    mill('core', core, notes)
    for (n, d, kind, y, deep), at in sorted(notes.items()):
        if kind == 'corner':
            print(f'  {n}: too narrow for a cutter of {d} mm: {len(at)} places, y {y}, {deep} deep, e.g. x z width {at[:3]}')
files(f'out/sandwich-{STYLE}', P, FAR, only=(*MADE, *DRESSED))
step('files')
sys.stdout.flush()
os._exit(0)
