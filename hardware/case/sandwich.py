# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The camera as three layers: front piece (holds the microphone board), core (aluminium, one pocket from behind), back piece (plastic, screen
and controls), and what protects them. One layout, four rugged shapes to choose from by eye: in none do the microphones stand out. Shapes and fit, no details.
In hardware/case:

    STYLE=bevel freecadcmd sandwich.py     bevel, armour, exo, shield. FreeCAD 0.21; writes out/sandwich-STYLE.FCStd and .step (the made pieces);
                                           prints collisions, weight, balance, thickness in the hand, what touches first when it lies

    bevel   plastic in planes; the corners are blocks of rubber that end in the same planes
    armour  a jacket of rubber all round, a few broad lugs; the core is hardly seen
    exo     the aluminium shows: sides, corners, doors, a carrying handle; rubber only where it lands
    shield  the front is one folded aluminium sheet of 1 mm, from the microphones to the sides, between two brackets of rubber
    shield-deep  the same with 2.5 mm more between microphone board and core: steeper folds

mm. X to the user's LEFT (seen from the front: to the right), Y from the microphones' plane (0) to the user, Z up from the bottom.
Stack: plate from 0, mesh, gasket, board B0 to B1 with parts up to 5 behind it, core's floor F0 to F1, camera head and carrier behind it, screen.
The front piece lies on the core's front, which is flat: all stand-offs and the spot for the computer's chip are milled from behind, in the one pocket.
Beside the board the front folds back to the core's edge; under the fingers a wedge of aluminium ("grip iron") lies between, for the core's heat.
Nothing stands before the microphones' plane but the four corners (up to LOW), on which the camera lies on its face.
The tripod's thread is in an island of the core, with a steel insert. The camera head hangs upside down on four bosses on the core's BACK; its lens reaches through the core and the hole of the microphone board. Only the microphone
board's flat cable passes the core (SLOT). Each battery lies in a
closed well of plastic, open only to its door at the side; the core is cut out round it, floor and rim, with air between. Door, strap posts, eyes, top keys and the
bottom fitting all sit in notches of the rim that are open to the back: the core needs no cut from the side. Plastic is 1.5 thick or more."""
import math
import os
import sys
import time

import FreeCAD as App
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
sys.path.insert(0, HERE)
from shapes import ALU, BLACK, DARK, GOLD, GREEN, KEY, MICS, STEEL, balance, box, carrier, collisions, cyl, files, loose, mill, rim, rrect

T0 = time.time()
step = lambda what: print(f'  {time.time() - T0:5.1f} s  {what}', flush=True)
STYLE = os.environ.get('STYLE', 'bevel')
assert STYLE in ('bevel', 'armour', 'exo', 'shield', 'shield-deep')
BEVEL, ARMOUR, EXO, SHIELD, DEEPER = (STYLE.startswith(s) for s in ('bevel', 'armour', 'exo', 'shield', 'shield-deep'))

# ---- the layout, one for all. Everything behind the core's front is measured from there
PLATE = 1. if SHIELD else .5                         # before the microphones: the folded sheet, or a steel plate
B0 = PLATE + .5                                      # microphone board: mesh and gasket before it
B1 = B0 + 1
F0 = B1 + (8 if DEEPER else 5.5)                     # the core's floor. 5.5 is for the foam and the look: the parts on the board are 2.2 high at most
FLOOR, RIM = float(os.environ.get('FLOOR', 4)), float(os.environ.get('RIM', 3.5))      # the core's thickness; docs/simulations/core_strength tells why
RIBS = os.environ.get('RIBS', '') == '1'             # a grid of ribs on the floor instead of thickness, for that comparison
F1 = F0 + FLOOR
CAM_Y = F0 + 2.5                                     # the camera head's board: four bosses carry it over a recess of the floor; its lens must not go back
DEEP = F0 + 2.5                                      # floor of the pockets round the strap posts
W, H, D = 244, 164, F0 + 30.2                        # the camera without guards, handle, straps, keys
SIZE, YC = 16, F0 + 23.7                             # corners cut; seam between core and back piece
LOW, HIGH = 3, D + 3.5                               # the corners: so far before the microphones, and the depth they reach behind
ZC = H / 2                                           # camera's axis, middle of the microphones
ZB = ZC + 21.5                                       # carrier's middle
CHIP = 5.5                                           # from the carrier's back to the top of the module's chip, measured in carrier.brep
YB = F0 + 12                                         # carrier's back. The camera's cable passes its highest part (4.3) with 1.6 to spare
BOARD_W, BOARD_H, BOARD_CUT = 150, 150, 6            # microphone board (trial placement of 2026-12-31), corners cut at 45 degrees
WALL, GAP = 2.2, .3
SKIN = PLATE if SHIELD else 1.6                      # the front's thickness beside the microphones
JACKET = 2. if ARMOUR else 0                         # rubber over it
ZS = H - 67.5                                        # screen's middle
CELL, BX, BZ, BY = (70.8, 20.6, 38.4), 104.3, 8.5, F0 + 2.7     # NP-F550 lying: size; its outer end, underside, front
FOOT = 6.5                                           # bottom rim, thicker than the others: it carries the lower corners. with 3.5 they bear half
WELL, AIR = 2, .3                                    # the batteries' wells: wall (above, below and behind 1.5), and from there to the core: more air keeps no heat out (docs/simulations/case_heat_3d)
WELL_X, WELL_Y, WELL_Z, WELL_B = 26.6, BY - .2 - WELL, BZ + 40.1, BY + 22.3       # their inner end, front, top, back: outsides
CUT_X, CUT_Z = WELL_X - AIR, WELL_Z + AIR            # the core's floor has a window before each well: beyond this x, below this z,
STRIP, SILL, THIN = 113, FOOT, 2.5                   # inside of a strip at the side, so thick that the battery slides out behind it, and above the floor's lower edge
SOLE = BZ - .6                                       # the core's lower corners are solid up to here, just below the battery's way
DOOR_X, DOOR_Z, DOOR_Y = 105.2, CUT_Z - .05 if SHIELD else WELL_Z + .1, WELL_B + .05      # shield's bears on the core above; the door: everything of the corner outside x, below z, before y, behind the strip
POSTS = (CUT_Z + 10, H - 12)                               # strap posts, z
KEYX, KEYZ = 108, 20.5                               # column of keys beside the screen, row below it; controls are provisional
USB_X = 24.8                                         # USB-C below, its plug just beside a tripod plate of 38 mm
SLOT = (CUT_Z + .4, CUT_Z + 7.4)                                      # the microphone board's flat cable passes the core here, between batteries and carrier
CABLE_X = -54.7                                      # its plug at its board's z -61.8 (the carrier's J8 is still at -42)
TIP = YC + .5                                        # how far back the strap posts reach
EYES = 55                                            # posts in the top edge for a neck strap or a hook, x
RUBBER, ORANGE = (.085, .085, .09), (.93, .33, .03)
GRAPHITE, CAPS = (.27, .285, .30), (.47, .49, .51)
FRAME = (.60, .61, .62) if EXO else ALU              # exo: frame blasted and grey, the core behind it bright
BODY = (.22, .23, .24) if EXO else GRAPHITE
FRONT = (.36, .375, .39) if SHIELD else BODY
# the front's planes: flat to x FLAT and z +-FLAT_Z from the middle, then down to the core's edge
FLAT, FLAT_Z = 88 if SHIELD else 92 if ARMOUR else 90, 76.4
def reach(run, t, to):
    """Angle at which a skin of thickness t, folded `run` before the edge, meets the edge at depth `to`."""
    a = 0
    while run * math.tan(a) + t / math.cos(a) < to:
        a += .0005
    return a


SLOPE = reach(W / 2 - FLAT, SKIN + JACKET, F0)
STEEP = reach(H / 2 - FLAT_Z, SKIN + JACKET, F0)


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


REAL = 1.25                                          # holes over the microphones, radius


def xs(shape, z, y):
    """How far the side of a shape reaches at this height and depth."""
    return Part.makeLine(V(0, y, z), V(200, y, z)).common(shape).BoundBox.XMax


# ---- outer shapes
HW, HH = W / 2, H / 2
bevel = lambda x: max(x - FLAT, 0) * math.tan(SLOPE)      # the front's depth beside the microphones
SIDE_Y = bevel(HW)


def fronts(s, t, only_sides=False):
    """What of s lies behind the front's planes, moved back by t: the bevels to the sides, those above and below, in plastic one over each corner
    (the sheet has a mitre there)."""
    planes = [((i * FLAT, 0, 0), (-i * math.sin(SLOPE), math.cos(SLOPE), 0)) for i in (1, -1)]
    if not only_sides:
        planes += [((0, 0, ZC + i * FLAT_Z), (0, math.cos(STEEP), -i * math.sin(STEEP))) for i in (1, -1)]
        if not SHIELD:
            q, d = (FLAT + FLAT_Z - 10) / 2, min(SIDE_Y, 5)
            planes += [((i * q, 0, ZC + j * q), (-i * d, HW + HH - SIZE - 2 * q, -j * d)) for i in (1, -1) for j in (1, -1)]
    for p, n in planes:
        s = keep(s, V(*p) + V(*n).normalize() * t, n)
    return s


def front_outer(t=0):
    """The whole face, as wide as the camera; t: the hollow behind it, wall t; the sheet has none at the sides."""
    return fronts(prism(t, F0 + 1, HW, HH, SIZE, t=-t if SHIELD else t), t)


def back_outer(t=0):
    y1 = D - t
    return edged(prism(YC - (1 if t else 0), y1, HW, HH, SIZE, t=t), y1, 4 - t * (2 - math.sqrt(2)))


side = prism(0, D + 5, HW, HH, SIZE)                 # what all sides are measured on
core_outer = prism(F0, YC, HW, HH, SIZE)
core_outer = core_outer.makeChamfer(.5, rim(core_outer, YC))
back_full = back_outer()
body = core_outer.fuse(back_full)                    # the outer shape behind the front piece
step('outer shapes')

# ---- front piece
IRON_X, IRON_Z = 88, (CUT_Z + .5, 138) if SHIELD else (CUT_Z + .5, 124)        # the grip iron, from this x outwards
field = (FLAT, FLAT_Z, 1) if SHIELD else (77, FLAT_Z, 8)        # the plate; in plastic it lies in a step and covers the board
nest = prism(-1, 30, BOARD_W / 2 + .3, BOARD_H / 2 + .3, BOARD_CUT)      # the microphone board's room
NOSE_SCREWS = both([(81, z) for z in (CUT_Z + 4, ZC + 11.5, H - 26)]) if not SHIELD else []      # from behind; shield is screwed from the front
HOLES = [(69, -69), (-69, -69), (69, 68), (-62, 62), (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75), (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9)]      # the board's, from its middle
STANDS = [(x, ZC + z) for x, z in HOLES if (x, z) not in ((-50.6, -44), (69, -69), (-69, -69), (-35.75, -31.75), (60.4, -28.9))]      # screws from the core's back through spacers into nuts soldered to the board; not at the one in the flat cable's way; the two lower corners stand on the wells, two lie over the windows
beside = pair(block(IRON_X, 200, -9, 30, *IRON_Z))
frame = None
if SHIELD:                                           # the sheet, folded round 1 mm; a frame behind it holds it on the core
    def folded(t):
        s = front_outer(t)
        folds = [e for e in s.Edges if e.BoundBox.YLength < .01 and abs(e.BoundBox.YMin - t) < .01]
        return s.makeFillet(1 + PLATE - t, folds)
    front = folded(0).cut(folded(SKIN)).cut(core_outer)
    # one piece of aluminium between sheet and core: wedges under the fingers, bars along the upper and lower edge, ring round the board
    frame = front_outer(SKIN + .02).common(prism(0, F0, HW, HH, SIZE)).cut(nest)
    FRAME_AT = [(x, H - 4.8) for x in (20, 40, 97)] + [(x, 2.6) for x in (36, 68, 99)] + [(96, z) for z in (66, 98, 130)] + [(116, 17), (117.5, 43)]      # its screws into the core, from the front, under the sheet
    hollows = [(77.5, 86, a, b) for a, b in ((22, 44.5), (54.5, 77), (87, 109.5), (119.5, 142))] + [(92, 118, 142, 157), (90, 112, 9, 45), (90, 111, 53, 136)]
    frame = less(frame, pair(block(CUT_X, STRIP - 1.5, F0 - 1, 30, SILL, CUT_Z)))      # air before the wells
    posts = [cyl(4, 0, 30, *p) for p in FRAME_AT]
    frame = less(frame, [q for x0, x1, a, b in hollows for q in pair(fronts(block(x0, x1, SKIN + 1.5, 30, a, b), SKIN + 1.5).cut(posts))])
else:
    nose_full = front_outer(JACKET)
    if ARMOUR:                                       # under the jacket; only round the plate it comes up to the front
        nose_full = nose_full.fuse(front_outer().common(prism(-1, F0, 78.6, 78.2, 8)))
    hollow = front_outer(SKIN + JACKET).cut(prism(-1, 30, 77.2, 90, 0))       # above, below and beside the board a solid wall
    front = nose_full.cut([hollow, nest, prism(-1, PLATE, *field)]).cut(core_outer).common(prism(-1, F0, HW, HH, SIZE))
    front = front.fuse([cyl(3.2, 1, F0, x, z).common(nose_full).cut(nest) for x, z in NOSE_SCREWS]).cut([cyl(1.25, 2.2, F0 + 1, x, z) for x, z in NOSE_SCREWS])
    front = front.cut(beside).removeSplitter()
step('front piece')

# ---- core
def door_room(g=0.):
    return block(DOOR_X - g, 200, F0 + THIN + .2 - g, DOOR_Y + g, SOLE + .3 - g, DOOR_Z + g)


anchors = [(z, xs(side, z, 20)) for z in POSTS]
def anchor(z, x, what):
    """Strap post and its pocket, 4.2 mm free all round for a 4 mm cutter."""
    return dict(wall=block(x - 14, 200, F0 + 1, 60, z - 10, z + 10), hole=block(x - 10.6, 200, DEEP, 60, z - 6.8, z + 6.8), post=pill(5.2, 5.2, 1.2, F0 + 1, TIP, x - 3.7, z))[what]


def eye(what):
    """The same in the top edge."""
    return dict(wall=block(EYES - 8.5, EYES + 8.5, F0 + 1, 60, H - 12.6, 300), hole=block(EYES - 6.8, EYES + 6.8, DEEP, 60, H - 10.6, 300), post=pill(5.2, 5.2, 1.2, F0 + 1, TIP, EYES, H - 3.7))[what]


anchor_all = lambda what: [p for z, x in anchors for p in pair(anchor(z, x, what))] + ([] if EXO else pair(eye(what)))      # exo has its handle
BACK_SCREWS = both([(KEYX, ZS - 17), (KEYX, ZS + 17)])      # under the key caps beside the middle one; the back piece has no seats for them yet
LOW_SCREWS = [(0, KEYZ + 1)]                         # under the middle key of the row below
BOARD_SCREWS = both([(82.5, 37.5), (82.5, -37.5), (23.5, -37.5)])
MODULE = both([(24, 35.5), (24, 2.5)])
GUARD_SCREWS = [(117.5, 27)]                         # lower guards, into the strip
FRAME_SCREWS = FRAME_AT if SHIELD else []
TOPX, TOPY = 80, (F0 + 4.5, F0 + 18.5)                            # the two keys on the top edge, 20 wide
corner = block(103.6, 300, F0, 60, -9, SOLE).cut([cyl(5, 0, 90, 103.6, FOOT + 5), block(108, 111.2, YC - 8, 90, SOLE - 1.2, 90)])      # solid, hollowed round inside (r 5); a groove into which the door hooks
room = prism(F1, 60, W / 2, H / 2, SIZE, t=RIM).cut([block(-200, 200, 0, 90, -1, FOOT), *pair(corner)])
stays = [cyl(3, F0 + 1, YC, *p) for p in BACK_SCREWS] + [w.common(core_outer) for w in anchor_all('wall') + pair(block(TOPX - 17, TOPX + 14, F0 + 1, 60, H - 12.6, 300))]      # walls where a pocket breaks the rim
room = room.cut(stays)
core = core_outer.cut(room)
spot = (-3, 14.5, ZB + 14, ZB + 32)                  # the computer's chip: x, z
TOP = YB - CHIP - 1                                  # raised from the chip to the top rim and both side rims, so that the heat gets there; 2 mm clear of the module's board
raised = [*pair(block(13.8, 17, F1 - .5, TOP, 60, 98)), block(-29, 41, F1 - .5, TOP, ZC + 15.5, H - 1), block(-HW + 1, HW - 1, F1 - .5, TOP, 104, POSTS[1] - 8)]
if RIBS:
    raised += [block(x - 1.5, x + 1.5, F1 - .5, TOP, CUT_Z, 142) for x in (-95, -70, -30, 30, 70, 95)] + [block(-HW + 1, HW - 1, F1 - .5, TOP, z - 1.5, z + 1.5) for z in (68, 86)]
    raised = [r.cut(pill(30, 48, 3, 0, 60, 0, 73)) for r in raised]
raised = [r.cut(w).common(core_outer) for r in raised for w in [Part.makeCompound(anchor_all('wall'))]]
core = core.fuse(raised + [cyl(3, F1 - .5, YB - 1.51, x, ZB + z) for x, z in BOARD_SCREWS] + [cyl(2.6, F1 - .5, YB - 1.51 - 2.8, x, ZB + z) for x, z in MODULE]).removeSplitter()
TOP_ROOM = lambda g, x: block(x - 10 - g, x + 10 + g, TOPY[0] - g, 60, H - 9, H + 9)
USB_HOLE = block(USB_X - 6.3, USB_X + 6.3, F0 + 9.5, F0 + 16.5, -1, FOOT + .1)      # from below, like the thread: open to the back it would cut the bottom rim through
FIT = block(-16.3, 16.3, F1, 60, -1, 27)             # room in the back piece for the tripod's island
island = [block(-16, 16, F1 - .5, YC - .2, 0, 16), block(-6, 6, F1 - .5, YC - .2, 15, 26.5)] + pair(block(13, 16, F1 - .5, F0 + 13, 15, 61))      # with two ribs up the tongue
def gusset(g):
    """The window's outer lower corner stays filled, 45 degrees; g: larger by that."""
    return Part.Face(Part.makePolygon([V(x, -50, z) for x, z in ((STRIP + 9, SILL - 9), (STRIP + 9, SILL + 8 + g * 1.414 + 9), (STRIP - 8 - g * 1.414 - 9, SILL - 9), (STRIP + 9, SILL - 9))])).extrude(V(0, 200, 0))


gone = block(CUT_X, STRIP, 0, 60, SILL, CUT_Z)       # the window; above its lower edge and behind the strip everything is open to the back
gone = gone.makeFillet(3.1, [e for e in gone.Edges if e.BoundBox.YLength > 59 and not (e.BoundBox.XMin > STRIP - 1 and e.BoundBox.ZMax < SILL + 1)]).cut(gusset(0))
gone = gone.fuse([block(CUT_X, 300, F1, 60, FOOT, CUT_Z), block(STRIP - 12, 300, F0 + THIN, 60, SILL, CUT_Z), block(DOOR_X, 300, F0 + THIN, 60, FOOT, CUT_Z)])
gone = gone.cut(corner)
CAM_BOSS = both([(10.5, 12.4), (10.5, -.1)])
recess = pill(27, 25.4, 3.1, CAM_Y - .8, 30, 0, ZC + 2.4).cut([cyl(2.3, 0, CAM_Y, x, ZC + z) for x, z in CAM_BOSS])
if F1 > F0 + 3:                                      # the camera's cable leaves downwards
    recess = recess.fuse(pill(19, 30, 3.1, F0 + 3, 30, 0, 66))
core = core.cut(pair(gone) + anchor_all('hole') + [pill(12.4, 12.4, 2, 0, 30, 0, ZC), recess, block(CABLE_X - 11.5, CABLE_X + 11.5, 0, 30, CUT_Z - 1, SLOT[1]), *pair(Part.makeCompound([cyl(1.25, 0, F0 + 4.5, *p) for p in FRAME_SCREWS + GUARD_SCREWS])), USB_HOLE] +
                pair(TOP_ROOM(.25, TOPX)) +
                [cyl(1.1, 0, TOP + 1, *p) for p in NOSE_SCREWS + STANDS] + [cyl(1.25, F1 + 2, 60, *p) for p in BACK_SCREWS] +
                [cyl(1.05, F0 + 1, 60, x, ZB + z) for x, z in BOARD_SCREWS + MODULE] + [cyl(.8, F0 + .5, CAM_Y, x, ZC + z) for x, z in CAM_BOSS])
core = core.cut([cyl(1, F0 + .8, F1, x, z) for x, z in both([(36, CUT_Z + 2.5), (89.5, CUT_Z + 3)])]).fuse([p.common(body) for p in anchor_all('post')] + island)
core = core.cut([Part.makeCylinder(4, 16, V(0, F0 + 13, -1))] + [cyl(1.25, F0 + 12, 60, *p) for p in LOW_SCREWS]).removeSplitter()
if 'CORE' in os.environ:                             # only the core, for docs/simulations/core_strength
    core.exportBrep(os.environ['CORE'])
    sys.stdout.flush()
    os._exit(0)
step('core')

# ---- battery wells; two ears above screw them to the core
ears = [(36, CUT_Z + 2.5), (89.5, CUT_Z + 3)]
low = BZ - 1.7                                      # underside
well = block(WELL_X, DOOR_X - 1.2, WELL_Y, WELL_B, 11.5, WELL_Z).fuse([block(33.4 - WELL, DOOR_X - 1.2, WELL_Y, WELL_B, low, 12.5)] + [block(x - 4, x + 4, F1, F1 + 2.5, WELL_Z - 2, z + 3.8) for x, z in ears])
well = well.cut([block(WELL_X + WELL, 200, BY - .2, BY + CELL[1] + .2, 13, WELL_Z - 1.5), block(33.4, 200, BY - .2, BY + CELL[1] + .2, BZ - .2, WELL_Z - 1.5)] + [cyl(1.3, 0, 60, *p) for p in ears])
well = well.makeFillet(2.4, [e for e in well.Edges if e.BoundBox.YLength > 20 and e.BoundBox.XMax < WELL_X + .1 and e.BoundBox.ZMin > WELL_Z - .1])
well = well.fuse(cyl(2.5, B1, WELL_Y + .1, 69, ZC - 69)).removeSplitter()
seal = block(DOOR_X - 1.15, DOOR_X - .05, WELL_Y, WELL_B, low, WELL_Z).cut(block(0, 200, BY - .4, BY + CELL[1] + .4, BZ - .4, WELL_Z - 1.4))
step('wells')

# ---- back piece
in_keys = [(s * KEYX, ZS + z) for s in (1, -1) for z in (42, 21, 0, -21, -42)]
ROW = [(x, KEYZ) for x in (-60, -30, 0, 30, 60)]
ROCK = [(s * (KEYX - 6), KEYZ) for s in (1, -1)]     # the two rockers in the lower corners, flush with the column's outer edge
KEYS = [(14, *p) for p in in_keys] + [(20, *p) for p in ROW] + [(26, *p) for p in ROCK]      # wide, x, z; for gloves, 7 to 10 apart
KH, KR, CAP = 14, 1.5, 1.1                           # high, corners, above the back
FRAME_UP = 2.2                                       # the frame round the screen stands above glass and keys
GLASS = lambda g, y0, y1: pill(194 + 2 * g, 119 + 2 * g, 2 + g, y0, y1, 0, ZS)
back = back_full.cut(back_outer(WALL))
lip = prism(YC - 1.5, YC + 1.5, HW, HH, SIZE, t=RIM + .15).fuse(prism(YC + .05, YC + 1.5, HW, HH, SIZE, t=1.2)).cut(prism(YC - 2, YC + 2, HW, HH, SIZE, t=RIM + 1.7))
lip = lip.cut([block(-200, 200, 0, 60, -1, FOOT + .1), *pair(door_room(1).fuse(block(100, 200, 0, 60, -1, 20))), *anchor_all('wall'), block(-17, 32, 0, 60, -1, 9), *pair(block(TOPX - 17.1, TOPX + 14.1, 0, 60, H - 12.7, H)),
               *[cyl(3.6, 0, 60, *p) for p in BACK_SCREWS + NOSE_SCREWS]])
back = back.fuse(lip)
add = [prism(D - 4, D - 1, 99, 62, 2, zc=ZS).common(back_full)]
add += [w.common(back_full) for w in anchor_all('wall')]
add += pair(block(TOPX - 10, TOPX + 10, TOPY[1] + .3, YC + 2, H - RIM, H + 1).common(body))
ring = edged(prism(D - 1, D + FRAME_UP, 100.5, 62.9, 5, zc=ZS), D + FRAME_UP, 1)
add += [ring.cut(Part.makeLoft([outline(97.2, 59.7, 2, y=D - 2, zc=ZS).OuterWire, outline(97.2, 59.7, 2, y=D, zc=ZS).OuterWire, outline(98.8, 61.3, 2, y=D + 3, zc=ZS).OuterWire], True, True))]
back = back.fuse(add)
usb = pill(9.4, 3.6, 1.7, -5, 15, 0, 0)
usb.rotate(V(0, 0, 0), V(1, 0, 0), 90)
usb.translate(V(USB_X, F0 + 13, 0))
cuts = pair(door_room(GAP).fuse(block(DOOR_X - GAP, 200, 0, YC, SOLE, DOOR_Z + GAP)))
cuts += pair(block(WELL_X - .2, 120, 0, WELL_B + .1, low - .1, WELL_Z + .2)) + [h.common(block(-200, 200, 0, TIP + .1, 0, 300)) for h in anchor_all('hole')] + [usb, FIT.common(block(-200, 200, 0, YC, -9, 99))]
cuts += [GLASS(.2, D - 1.4, 60), prism(D - 13, 60, 92.3, 57.6, 1, zc=ZS)] + [pill(w + .6, KH + .6, KR + .3, D - 13, 60, *p) for w, *p in KEYS]
cuts += [cyl(1.4, D - 13, 60, *p) for p in BACK_SCREWS + LOW_SCREWS] + pair(block(KEYX - 4.5, KEYX + 4.5, F0 + 25, F0 + 26.3, 46.9, 72))
back = back.cut(cuts)
step('back piece')

# ---- doors, with the corner of the case on them. Two edges hook into the core: a nose reaches forward into the window, inside the strip, a toe down
# into the groove of the solid corner. So a battery that pushes outwards in a fall pushes on metal; the latch, above and behind, only keeps it shut
door = body.common(door_room(0)).fuse([block(DOOR_X, STRIP - .3, WELL_Y, F0 + 4, SOLE + .3, CUT_Z - 3.5).cut(gusset(.3)),
                                       block(108.2, 111, YC - 7.8, YC - .2, SOLE - 1, SOLE + 1)]).removeSplitter()
wedge_key = None
if SHIELD:                                           # of aluminium, hollow; a prop between the solid corner and the core above, without play: see `wedge_key`
    door = door.fuse(block(DOOR_X, 106.2, WELL_Y, DOOR_Y, low + .3, SOLE + 1)).cut(corner)
    hollow = prism(F0 + THIN + 3.2, DOOR_Y - 3, HW, HH, SIZE, t=3).common(block(DOOR_X - 1, HW, 0, 60, SOLE + 4.6, DOOR_Z - 3))
    slope = lambda g: Part.Face(Part.makePolygon([V(107.2, y, z) for y, z in ((F0 + 4.5, SOLE + .05), (F0 + 15, SOLE + .05), (F0 + 15, SOLE + 1.6 + g), (F0 + 4.5, SOLE + .8 + g), (F0 + 4.5, SOLE + .05))])).extrude(V(6, 0, 0))
    door = door.cut([hollow, slope(.02).fuse(block(107.2, 113.2, F0 + 4.5, F0 + 15, SOLE - 1, SOLE + .1))]).common(prism(0, 60, HW, HH, SIZE)).removeSplitter()
    wedge_key = slope(0).common(prism(0, 60, HW, HH, SIZE, t=.5))      # steel, 1:13; the latch pulls it backwards under the door and so lifts the door against the core above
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
LINE = [(xa - 3.2, za + 1), (xa + 7, za + 5), (xa + 23, za + 15), (xa + 35, (za + zb) / 2), (xa + 23, 127 + zb - 146), (xb + 9, zb - 6), (xb - 3.2, zb - 1)]
web = strap(0, 1.6, LINE).extrude(V(0, TIP - DEEP - .6, 0))
web.translate(V(0, DEEP + .4, 0))
web = web.cut([anchor(z, x, 'post') for z, x in anchors])
cushion = strap(1.65, 4, LINE, .24, .76).extrude(V(0, 27, 0))
cushion.translate(V(0, F0 + 1, 0))
step('straps')

# ---- what protects it, grips, latches. Built for the left side, mirrored
OUT = dict(bevel=(6, 4, 20, 5), armour=(6, 4, 22, 6), exo=(5, 4, 15, 3), shield=(6, 4, 13, 5))[STYLE[:6]]      # shield: 9 mm of rubber on the slanted corners, to give way by 6; beyond side, beyond top, corner cut, front edge


def hull(t=0):
    """The block that the guards are cut from; inwards by t."""
    a, b, k, c = OUT
    s = prism(-LOW + t, HIGH - t, HW + a, HH + b, k, t=t)
    return edged(edged(s, -LOW + t, c), HIGH - t, 3)


def horn(s, x0, z0, chop):
    """The upper corner of s beyond x0 and z0 (from the middle); its flanks lean back from the front's planes, its inner corner is chopped."""
    for p, n in (((x0, 0, 0), (1, 0, 0)), ((0, 0, ZC + z0), (0, 0, 1)), ((x0, bevel(x0), 0), (1, .95, 0)), ((0, SIDE_Y, ZC + z0), (0, .6, 1)), ((chop / 2, SIDE_Y / 2, ZC + chop / 2), (1, .9, 1))):
        s = keep(s, p, n)
    return s


def middle(t=0):
    """armour: the jacket between the corners: it goes on where the plate ends."""
    return fronts(edged(prism(t, HIGH - t, HW + OUT[0], HH + OUT[1], OUT[2], t=t), HIGH - t, 3), t)


CORNER = dict(bevel=(91.5, 44, 149), armour=(93, 42, 146), exo=(94, 46, 153), shield=(92, 46, 152))[STYLE[:6]]
UPPER = (96, 50, 157) if BEVEL else (max(CORNER[0], 95), *CORNER[1:])
half = block(0, 300, -50, 100, -100, 400)
inside = Part.makeLoft([outline(116.2, 77.8, 8, y=D - .5).OuterWire, outline(119, 80.6, 8, y=HIGH + .1).OuterWire], True, True)     # free for screen and keys
slant = lambda s: keep(s, (UPPER[0], 0, H), (1, 0, -1))      # beside the button it falls off
lump, upper = horn(hull(), *CORNER), slant(horn(hull(), *UPPER))
brow = Part.Face(Part.makePolygon([V(-96, y, z) for y, z in ((D - 1, H - 4.4), (D + 6.5, H - 2.5), (D + 6.5, H + 1), (D + 1, H + 4), (D - 1, H + 4), (D - 1, H - 4.4))])).extrude(V(192, 0, 0))
def strip(pts, z0, z1):
    """Like across(), y counted from the front's surface, along its fold too."""
    out = []
    for (x0, a), (x1, b) in zip(pts, pts[1:] + pts[:1]):
        out.append((x0, bevel(x0) + a))
        if (x0 - FLAT) * (x1 - FLAT) < 0:
            out.append((FLAT, a + (b - a) * (FLAT - x0) / (x1 - x0)))
    return across(out, z0, z1)


guard = [upper, upside(lump)]
if SHIELD:                                           # corner to corner in one bracket; the fingers reach over its edge into the window
    edge = keep(keep(hull(), (115, bevel(115), 0), (1, .6, 0)), (FLAT, -2.2, 0), (-math.sin(SLOPE), math.cos(SLOPE), 0))
    edge = edge.common(block(112, 200, -9, 60, 0, H))
    window = [V(HW, y, z) for y, z in ((DEEP - .2, 61), (DEEP - .2, 145), (DEEP + 6, 151), (TIP - 6, 151), (TIP - .2, 145), (TIP - .2, 61), (TIP - 6, 54), (DEEP + 6, 54), (DEEP - .2, 61))]
    guard = [guard[0].fuse(guard[1]).fuse(edge.cut(Part.Face(Part.makePolygon(window)).extrude(V(20, 0, 0))))]
gate = block(DOOR_X - .3, 200, F0 + THIN - .1, DOOR_Y + .3, SOLE, DOOR_Z + .3)      # where the door is
if ARMOUR:                                           # in pieces: fused they make an invalid solid
    guard = [less(g, [gate, middle(), inside]) for g in guard] + [less(middle().common(half), [gate, inside, prism(-9, F0, 78.6, 78.2, 8)])]
    deep = [middle(1.4), horn(hull(1.4), *UPPER), upside(horn(hull(1.4), *CORNER))]
    lugs = [block(x - 3, x + 3, F0, 60, z, z + 30) for z, xs_ in ((H - 9, (0, 20, 38)), (-21, (48, 68, 88))) for x in xs_] + [block(89, 200, -9, 60, z - 3, z + 3) for z in range(56, 120, 17)]
    guard = [less(g, [less(l, deep) for l in lugs]) for g in guard]
    guard += [brow.common(half).cut(guard[-1])]
slot = [block(x - 13, 200, F0 + 1, TIP + 1.2, z - s, z + 8.5) for (z, x), s in zip(anchors, (8.5, 11))]      # the strap's way
below = block(DOOR_X, 200, F0 + THIN + .2, DOOR_Y, SOLE + .3, DOOR_Z)
free = [body, front_outer(JACKET)] + slot + [block(TOPX - 13, TOPX + 13, F0 + 1, F0 + 21, H, 300), block(EYES - 9, EYES + 9, F0 + 1, TIP + 1.2, H, 300), block(-9, 36, -20, 80, -20, .01), gate]
guard = [less(g, (free if ARMOUR else [inside] + free) if i < 3 else free[:1] if i == 3 else []) for i, g in enumerate(guard)]
guard = Part.makeCompound([x for g in guard for x in g.Solids])
cover = hull().common(below).cut(body)                 # the battery door's own guard
lx = HW + OUT[0]
cover = cover.cut(block(lx - 3, 200, F0 + 5, F0 + 20, 21.5, 44.5))
latch = block(lx - 2.9, lx - 1.2, F0 + 5.5, F0 + 19.5, 22, 44).fuse(block(lx - 1.3, lx + .6, F0 + 10, F0 + 15, 23.5, 42.5))
step('guards')

grip = None
IZ = IRON_Z[0] + .3, IRON_Z[1] - .3
def wedge(t):
    """The grip iron: between the core's front and the front's surface less t."""
    end = min(FLAT + (F0 - t / math.cos(SLOPE) - .05) / math.tan(SLOPE), HW - JACKET)
    return fronts(block(IRON_X + .3, end, t, F0, *IZ), t, True)


if BEVEL:
    iron = wedge(2)
    b, E = bevel, HW - 1
    wrap = [(122, F0 + 19.5), (124.2, F0 + 17), (124.2, b(E) + 2.5), (E, b(E) - 1.2), (FLAT, -1.2)]
    grip = across([(88.3, -1.2), (88.3, 2), (FLAT, 2), (122, b(122) + 2)] + wrap, *IZ).cut(core_outer).cut(iron).cut(block(0, 200, -9, 0, 0, H))
    grip = grip.cut(block(121.9, 200, F0 - .01, 60, 0, POSTS[0] + 9))
    groove = [(80, -9), (130, -9), (130, 40), (123, 40), (123, b(E) + 3), (E - .4, b(E) + .6), (FLAT, .6), (80, .6)]
    grip = grip.cut([across(groove, z - 1.9, z + 1.9) for z in range(58, 124, 10)])
elif ARMOUR:
    iron = wedge(JACKET)
elif EXO:
    iron = wedge(0).cut([strip([(80, -5), (130, -5), (130, 1), (80, 1)], z - 2, z + 2) for z in range(58, 124, 10)])
else:                                                # bars of rubber on the iron, through windows in the sheet
    iron = None                                      # part of the frame
    bars, (a, b) = (60, 79.5, 99, 118.5), (94, 113)
    front = front.cut([p for z in bars for p in pair(strip([(a, -2), (b, -2), (b, 3), (a, 3)], z - 6.5, z + 6.5))])
    grip = Part.makeCompound([strip([(a + .1, 1), (a + .1, 0), (a + 1.5, -1.3), (b - 1.5, -1.3), (b - .1, 0), (b - .1, 1)], z - 6.4, z + 6.4) for z in bars])
if iron:
    iron = iron.cut(door_room(GAP))
if grip:
    grip = grip.cut(door_room(GAP))
step('grips')

METALS = ['core', 'grip iron left', 'grip iron right']
DRESS = []                                           # (name, shape, colour, grams)
heads = []
def bolt(x, y, z, r=3.2):
    """Head of a screw, its face at y; with its seat."""
    hexa = Part.Face(Part.makePolygon([V(x + 1.9 * math.cos(a), y - 1, z + 1.9 * math.sin(a)) for a in [math.pi / 3 * i for i in range(7)]])).extrude(V(0, 2.8, 0))
    heads.append(cyl(r, y, y + 3, x, z).cut(hexa))
    return cyl(r + .3, y - 9, y + 3, x, z)


def sunk(p, n):
    """A countersunk screw at p, square to the front's plane with the normal n (into the camera), flush; the sheet is dimpled round it. Adds the head, returns its seat."""
    def turn(s):
        s.Placement = App.Placement(V(*p), App.Rotation(V(0, 1, 0), V(*n)))
        return s
    cone = lambda g: Part.makeCone(2.8 + g, 1.5 + g, 1.6, V(0, .05, 0), V(0, 1, 0))
    hexa = Part.Face(Part.makePolygon([V(1.1 * math.cos(a), 0, 1.1 * math.sin(a)) for a in [math.pi / 3 * i for i in range(7)]])).extrude(V(0, 1.2, 0))
    heads.append(turn(cone(0).cut(hexa)))
    return turn(Part.makeCompound([cone(.12).fuse(cyl(2.92, -1, .06, 0, 0)).fuse(cyl(1.25, 1, 5, 0, 0))]))


if BEVEL:
    guard = guard.cut(bolt(109, -.8, ZC + 64))
if not EXO:                                          # the lower guards are held by the strip of metal behind them
    hole = bolt(*GUARD_SCREWS[0][:1], -.8, GUARD_SCREWS[0][1]).fuse(cyl(1.6, 0, F0, *GUARD_SCREWS[0]))
    guard, front = guard.cut(hole), front.cut(pair(hole))
    if frame:
        frame = frame.cut(pair(hole))
if SHIELD:
    lip = H - 2.9                                    # middle of the folds above and below; every 32 to 35 mm a screw, through the sheet into the frame
    deep = (lip - ZC - FLAT_Z) * math.tan(STEEP)
    half_row = [sunk((83, 0, z), (0, 1, 0)) for z in (17, 49.5, 82, 114.5, 147)]
    for s in (1, -1):
        half_row += [sunk((x, deep, ZC + s * (lip - ZC)), (0, math.cos(STEEP), -s * math.sin(STEEP))) for x in (17.5, 52.5)]
    seats = half_row + [other(q) for q in half_row]
    front = less(front, seats + pair(door_room(GAP)))
    frame = less(frame, seats + [q for p in FRAME_SCREWS for q in pair(cyl(1.7, 0, F0, *p).fuse(cyl(3, 0, F0 - 2.5, *p)))]).cut(front)
    DRESS += [('front frame', frame, ALU, None)]
if EXO:                                              # metal corners with tips of rubber
    shoe = keep(hull(), (HW, 0, ZC + HH - 23), (1, 0, 1))
    shoes = Part.makeCompound([guard.common(s) for s in (shoe, upside(shoe))])
    guard = guard.cut([shoe, upside(shoe)]).cut([block(0, 200, -9, -LOW + 1.2, -50, 300), block(0, 200, HIGH - 1.2, 90, -50, 300)])
    pad = cover.common(upside(shoe))
    cover = cover.cut(upside(shoe))
    metal_door = door.fuse(cover).removeSplitter()
    DRESS += [('shoes', Part.makeCompound(pair(shoes)), RUBBER, None)]
    bar = block(HW, HW + OUT[0], F0 + 2, F0 + 20, 70, 127.5)    # between the corners a flat bar, the strap's posts at its two ends
    bar = bar.makeChamfer(2.5, [e for e in bar.Edges if e.BoundBox.XMin > HW + 1])
    stud = [Part.makeCylinder(r, 3, V(HW + OUT[0] - d, F0 + 11, z), V(1, 0, 0), a) for z in (78, 119) for r, d, a in ((3.5, 1.2, 360),)]
    DRESS += [('side bars', Part.makeCompound(pair(bar.cut(stud))), FRAME, None)]
    poly = lambda pts: Part.Face(Part.makePolygon([V(x, F0 + 3, H + z) for x, z in pts + pts[:1]]))
    mirrored = lambda pts: pts + [(-x, z) for x, z in pts[::-1]]
    handle = poly(mirrored([(69, 0), (69, 4), (59, 14), (59, 40), (50, 49)])).cut(poly(mirrored([(36, 4), (46, 14), (46, 32), (42, 36)]))).extrude(V(0, 16, 0))
    handle = handle.makeChamfer(1.5, [e for e in rim(handle, F0 + 3) + rim(handle, F0 + 19) if e.BoundBox.ZMax > H + 4.1])
    sleeve = block(-38, 38, F0 + .8, F0 + 21.2, H + 34, H + 51)
    sleeve = sleeve.makeChamfer(3.5, [e for e in sleeve.Edges if e.BoundBox.XLength > 70]).cut(handle)
    sleeve = sleeve.cut([block(x - 1.5, x + 1.5, 0, 60, H + 49.8, H + 60) for x in range(-30, 31, 10)])
    DRESS += [('handle', handle, FRAME, None), ('handle sleeve', sleeve, RUBBER, None)]
    METALS += ['handle', 'corners', 'side bars', 'door left', 'door right']
if SHIELD:
    METALS += ['front piece', 'front frame', 'door left', 'door right']
if not EXO:
    DRESS += [('guards', Part.makeCompound(pair(guard)), RUBBER, None)]
else:
    DRESS += [('corners', Part.makeCompound(pair(guard)), FRAME, None)]
if not SHIELD:                                       # crumbs of plastic beside the grips
    front = max(front.Solids, key=lambda x: x.Volume)
if heads:
    DRESS += [('screws', Part.makeCompound([q for h in heads for q in pair(h)]), STEEL, 6)]
DRESS += [('port cover', block(USB_X - 8.5, USB_X + 9, F0 + 6, F0 + 20, -2, -.05), RUBBER, 1)]
for name, f in (('left', lambda s: s), ('right', other)):
    DRESS += [(f'latch {name}', f(latch), ORANGE, 2)] + ([(f'door wedge {name}', f(wedge_key), STEEL, 1)] if wedge_key else []) + ([(f'grip iron {name}', f(iron), FRAME, None)] if iron else [])
    DRESS += [(f'door guard {name}', f(pad if EXO else cover), RUBBER, None)]
    if grip:
        DRESS += [(f'grip {name}', f(grip), RUBBER, None)]
if EXO:
    door = metal_door
step('dress')

# ---- what goes in
mics = [(-x, ZC + z) for x, z in MICS]
sound = Part.makeCompound([cyl(7.5, -1, 2, 0, ZC)] + [cyl(REAL, -1, 2, x, z) for x, z in mics])
plate = prism(0, PLATE, *field, t=.05)
bare = front                                         # without its holes: quicker to check
if SHIELD:
    front = front.cut(sound)
mesh = prism(PLATE, PLATE + .1, 74.5, 74.5, 6).cut(cyl(8, 0, 3, 0, ZC))
array = prism(B0, B1, BOARD_W / 2, BOARD_H / 2, BOARD_CUT).cut(cyl(8, 0, 3, 0, ZC))
array = array.cut([cyl(1.1, 0, 3, *p) for p in STANDS]).cut(Part.makeCompound([cyl(.4, 0, 3, x, z) for x, z in mics]))
rings = Part.makeCompound([cyl(.9, B0 - .03, B0, x, z).cut(cyl(.4, 0, 2, x, z)) for x, z in mics])
FPGA = (50, 64, ZC - 62, ZC - 48)
chips = [block(*FPGA[:2], B1, B1 + 1.8, *FPGA[2:]), block(CABLE_X - 12, CABLE_X + 12, B1, B1 + 2.2, ZC - 61.8, ZC - 56.8)]
LENS = CAM_Y - 8.3                                      # where the camera's lens ends
cam = [block(-12.5, 12.5, CAM_Y, CAM_Y + 1.12, ZC - 9.46, ZC + 14.4).cut([cyl(1.1, 5, 15, x, ZC + z) for x, z in both([(10.5, 12.4), (10.5, -.1)])]), block(-5.4, 5.4, CAM_Y - 4.07, CAM_Y, ZC - 5.4, ZC + 5.4),
       Part.makeCone(3.475, 3.2, 4.23, V(0, CAM_Y - 4.07, ZC), V(0, -1, 0)).cut(cyl(2.5, 0, LENS + .6, 0, ZC)), block(-9.8, 9.8, CAM_Y + 1.12, CAM_Y + 3.87, ZC - 9.46, ZC - 3.75), block(-4.45, 4.45, CAM_Y - .68, CAM_Y, ZC + 5.4, ZC + 12.7)]
camera = cam[0].fuse(cam[1:])
lens_ring = cyl(7.3, .1, LENS + 4, 0, ZC).cut([Part.makeCone(6.5, 3.9, LENS + .4, V(0, .1, ZC), V(0, 1, 0)), cyl(3.9, 0, 9, 0, ZC)])
foam = prism(F0 - 3.1, F0 - .1, 74, 74, 6).cut([cyl(9, 0, 20, 0, ZC), block(CABLE_X - 13, CABLE_X + 13, 0, 20, 10, SLOT[1] + 2), *[cyl(2.6, 0, 20, *p) for p in STANDS], *pair(block(WELL_X - .5, 200, WELL_Y - .1, 20, 0, WELL_Z + .5)), *pair(cyl(3, 0, 20, 69, ZC - 69))])
PT = ZB + 36
cam_cable = [block(-8, 8, CAM_Y + 1.9, CAM_Y + 2.1, SLOT[0] + 2, ZC - 9.5), block(-8, 8, CAM_Y + 1.9, YB + 1.6, SLOT[0] + 1.8, SLOT[0] + 2), block(-5.8, 5.8, YB + 1.4, YB + 1.6, SLOT[0] + 2, PT)]
ffc = [block(CABLE_X - 10.2, CABLE_X + 10.2, *s) for s in ((B1 + 2.5, B1 + 2.8, ZC - 64, SLOT[0] + 2), (B1 + 2.5, YB - 3.6, SLOT[0] + 2, SLOT[0] + 2.3), (YB - 3.9, YB - 3.6, SLOT[0] + 2.3, ZB - 41.2))]
cell = pill(CELL[0], CELL[2], 2, BY, BY + CELL[1], BX - CELL[0] / 2, BZ + CELL[2] / 2)
ctc = [block(28.8, BX - CELL[0] - .2, F0 + 3.5, F0 + 22.5, 15.5, 44), other(block(28.8, BX - CELL[0] - .2, F0 + 3.5, F0 + 22.5, 15.5, 44))]
insert = Part.makeCylinder(4, 14, V(0, F0 + 13, .3)).cut(Part.makeCylinder(3.1, 20, V(0, F0 + 13, -1)))      # steel, 1/4-20 inside
top = [prism(*TOPY, HW, HH, SIZE, t=-1.6).common(block(s * TOPX - 10, s * TOPX + 10, *TOPY, H - 7, H + 9)) for s in (1, -1)]
raised = back_full.copy()                            # key caps: the back's own surface, higher
raised.translate(V(0, CAP, 0))
keys = [raised.common(pill(w, KH, KR, D - 9, D + 2, *p)).cut(back_outer(1.6)) for w, *p in KEYS]
KY = F0 + 25.3
keyboard = [b.cut([cyl(4, D - 13, 60, *p) for p in BACK_SCREWS + LOW_SCREWS]) for b in [block(s * KEYX - 4.2, s * KEYX + 4.2, KY, KY + .8, 47, ZS + 46) for s in (1, -1)] + [block(-98, 98, KY, KY + .8, 14, 27)]]
screen_el = block(-36.0 - 18, 54, D - 14.2, D - 5.2, ZS - 39.2, ZS + 32.8)
plugs = [block(-109, -86.5, YB + .3, YB + 7.8, ZB + 14.5, ZB + 34), block(2.5, 22.5, D - 14, D - 6.5, ZS + 27.5, ZS + 52)]
screen_el = screen_el.cut(plugs[1])
P = [('front piece', front, FRONT, None), ('core', core, ALU, None), ('back piece', back, BODY, None),
     ('plate', plate.cut(sound), FRONT, round(plate.Volume * .00785)), ('mesh', mesh, (.03, .03, .03), 1), ('array board', array, GREEN, 48), ('sound holes', rings, GOLD, 0),
     ('microphones', Part.makeCompound([box(2.65, 1, 3.5, x, 2, z - 1.75) for x, z in mics]), (.9, .9, .88), 8), ('array chips', Part.makeCompound(chips), DARK, 12),
     ('camera', camera, (.05, .12, .07), 4), ('spacers', Part.makeCompound([cyl(2, B1, F0, *p).cut(cyl(1.1, 0, 20, *p)) for p in STANDS]), GOLD, 4), ('lens', cyl(2.5, LENS + .3, LENS + .5, 0, ZC), (.05, .05, .15), 0), ('lens ring', lens_ring, BLACK, 1),
     ('foam', foam, (.17, .17, .18), 4), ('camera cable', Part.makeCompound(cam_cable), (.9, .9, .88), 2), ('flat cable', Part.makeCompound(ffc), (.9, .9, .88), 3),
     ('heat pad', block(*spot[:2], YB - CHIP - 1, YB - CHIP, *spot[2:]), (.85, .55, .65), 1), ('tripod insert', insert, STEEL, 3),
     ('screen', GLASS(0, D - 1.3, D - .2).fuse(prism(D - 5, D - 1.3, 92.03, 57.33, 1, zc=ZS)), BLACK, 290), ('screen picture', block(-86.1, 86.1, D - .2, D - .15, ZS - 53.8, ZS + 53.8), (.1, .16, .3), 0),
     ('screen electronics', screen_el, DARK, 116), ('cable plugs', Part.makeCompound(plugs), BLACK, 20),
     ('keys', Part.makeCompound(keys), CAPS, 14), ('key board', Part.makeCompound(keyboard), GREEN, 18), ('key freeze', top[0], CAPS, 2), ('key capture', top[1], ORANGE, 2)]
for name, f in (('left', lambda s: s), ('right', other)):
    P += [(f'door {name}', f(door), FRAME if EXO else FRONT, None), (f'battery {name}', f(cell), (.16, .16, .17), 100),
          (f'battery contacts {name}', ctc[name == 'right'], GOLD, 5), (f'well {name}', f(well), (.55, .56, .58), None), (f'well seal {name}', f(seal), RUBBER, 2), (f'strap {name}', f(web), ORANGE, 15), (f'strap pad {name}', f(cushion), RUBBER, 12)]
P += DRESS + carrier(YB, ZB)
step('list')

if SHIELD:
    P = [p for p in P if p[0] != 'plate']

# ---- pulled apart
FAR = {'plate': (0, -262, 0), 'ring': (0, -262, 0), 'mesh': (0, -240, 0), 'front piece': (0, -200, 0), 'array board': (0, -145, 0), 'sound holes': (0, -145, 0), 'microphones': (0, -145, 0), 'array chips': (0, -145, 0),
       'foam': (0, -108, 0), 'lens ring': (0, -76, 0), 'lens': (0, 20, 0), 'camera': (0, 20, 0), 'spacers': (0, -20, 0), 'front frame': (0, -175, 0), 'camera cable': (0, 30, 0), 'flat cable': (0, 20, 0), 'heat pad': (0, 25, 0),
       'computer module': (0, 50, 0), 'carrier board': (0, 75, 0), 'carrier parts': (0, 75, 0), 'tripod insert': (0, 60, 0), 'cable plugs': (0, 110, 0), 'key board': (0, 120, 0), 'keys': (0, 135, 0),
       'key freeze': (0, 0, 35), 'key capture': (0, 0, 35), 'handle': (0, 0, 60), 'handle sleeve': (0, 0, 60), 'screws': (0, -262, 0), 'back piece': (0, 170, 0), 'screen electronics': (0, 225, 0), 'screen': (0, 235, 0), 'screen picture': (0, 235, 0)}
for s, x in (('left', 1), ('right', -1)):
    FAR |= {f'door {s}': (x * 120, 0, 0), f'battery {s}': (x * 95, 0, 0), f'battery contacts {s}': (0, 40, 0), f'well {s}': (x * 25, 60, 0), f'well seal {s}': (x * 105, 0, 0), f'strap {s}': (x * 45, 0, 0), f'strap pad {s}': (x * 45, 0, 0),
            f'door guard {s}': (x * 120, 0, 0), f'latch {s}': (x * 120, 0, 0), f'grip iron {s}': (0, -90, 0), f'grip {s}': (0, -130, 0)}
FAR = {n: FAR.get(n, (0, 0, 0)) for n, *_ in P}

# ---- checks
TOUCH = {('camera', 'lens'), ('camera', 'camera cable'), ('screen', 'screen electronics'), ('keys', 'key board'), ('array board', 'array chips'), ('array board', 'microphones'), ('array board', 'sound holes'),
         ('computer module', 'carrier board'), ('computer module', 'carrier parts'), ('carrier board', 'carrier parts'), ('core', 'heat pad')}
swap = {'plate': plate.cut(cyl(7.5, -1, 2, 0, ZC)), **({'front piece': bare.cut(cyl(7.5, -1, 2, 0, ZC))} if SHIELD else {})}
solid = [(p[0], swap.get(p[0], p[1]), *p[2:]) for p in P]
solid = [q for p in solid for q in ([(p[0], x, *p[2:]) for x in p[1].Solids] if p[0] == 'guards' else [p])]      # a compound gives wrong overlaps
MADE = ('front piece', 'core', 'back piece', 'door left', 'door right', 'well left', 'well right')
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
mass, cg = balance(solid, METALS, (*MADE, *DRESSED, 'tripod insert'))
extra = 60                                           # cables, screws, small boards [E]
print(f'RESULT {STYLE}: weight {mass + extra:.0f} g with {extra} g for cables and screws; centre of gravity x {cg.x:.1f} y {cg.y:.1f} z {cg.z:.1f}')
print(f'RESULT {STYLE}: this with the screen at 406 g, as its shop says; by its parts it would weigh 180 to 245 (docs/research/screen-options.md): then {mass + extra - 226:.0f} to {mass + extra - 161:.0f} g')
hard = Part.makeCompound([s for n, s, *_ in solid if 'strap ' not in n])
b = hard.optimalBoundingBox(False)
print(f'RESULT {STYLE}: overall {b.XLength:.0f} x {b.ZLength:.0f} x {b.YLength:.1f} mm without straps')
whole = [front_outer(JACKET), body] + [x for n, x, *_ in DRESS if n.startswith(('grip', 'guards', 'corners'))]
def cutline(x, z=100):
    """Front and back of the camera at this place."""
    b = Part.makeCompound([Part.makeLine(V(x, -5, z), V(x, 60, z)).common(s) for s in whole]).BoundBox
    return b.YMin, b.YMax
at = {x: cutline(x) for x in (85, 95, 105, 112, 118, 121)}
print(f'RESULT {STYLE}: front / back / thickness beside the microphones: ' + '; '.join(f'x {x}: {a:.1f} / {b:.1f} / {b - a:.1f}' for x, (a, b) in at.items()))
hull = lambda f, g: sum(math.dist(p, q) for p, q in zip(f, f[1:])) + sum(math.dist(p, q) for p, q in zip(g, g[1:]))
xr = [95 + 27 * k / 60 for k in range(60)]
fr, bk = [(x, cutline(x)[0]) for x in xr], [(x, cutline(x)[1]) for x in xr]
print(f'RESULT {STYLE}: way round the side from x 95 in front to x 95 behind: {hull(fr, bk) + bk[-1][1] - fr[-1][1]:.0f} mm; strap webbing {TIP - DEEP - .6:.0f} mm wide')
print(f'RESULT {STYLE}: strap posts {POSTS[1] - POSTS[0]:.0f} mm apart')
if EXO:
    print(f'RESULT {STYLE}: hangs from the handle (y {F0 + 11:.0f}) turned by {math.degrees(math.atan((cg.y - F0 - 11) / (H + 40 - cg.z))):.1f} degrees')
for what, sign in (('on its face', 1), ('on its back', -1)):       # what touches first
    ends = lambda x: (lambda b: b.YMin if sign > 0 else -b.YMax)(x.optimalBoundingBox(False))
    low = sorted({(round(ends(x), 1), n) for n, x, *_ in solid if 'strap' not in n})
    print(f'RESULT {STYLE}: lying {what}: ' + ', '.join(f'{n} {abs(y):.1f}' for y, n in low[:7]))
axis = Part.makeLine(V(0, -60, ZC), V(0, 60, ZC))
ahead = [(x.common(block(-300, 300, -60, -.02, -50, 300)), n) for n, x, *_ in solid if x.BoundBox.YMin < -.02]
print(f'RESULT {STYLE}: before the microphones\' plane: ' + ', '.join(f'{n} from {c.distToShape(axis)[0]:.0f} mm off the middle' for c, n in ahead))

glass, hole = 2.5, 6.5                               # the lens' front glass and the ring before it, radii: every ray of the picture passes?
for what, half in (('to the sides', 51), ('up and down', 33.5), ('into the corners', 60)):
    print(f'RESULT {STYLE}: lens ends {LENS:.1f} behind the front; view {what} needs a hole of radius {glass + (LENS - .1) * math.tan(math.radians(half)):.1f} there, free are {hole}')
print(f'RESULT {STYLE}: front flat to x {FLAT}, then {math.degrees(SLOPE):.1f} degrees down to y {SIDE_Y:.1f}; above and below {math.degrees(STEEP):.0f} degrees; whole depth {D:.1f}, core {F0:.1f} to {YC:.1f}')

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
