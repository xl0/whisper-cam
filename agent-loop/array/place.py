#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A placement of the array board's parts round the microphones that fits, and its check.

    python3 agent-loop/array/place.py           find, write docs/array-208-placement.csv, check
    python3 agent-loop/array/place.py --check   check the written file only

Placed: 208 microphones (turned about their ports, which do not move), a capacitor each, per clock
net a series resistor and a supply link, 13 buffers with a capacitor each. All on the back face.
Coordinates are those of array-208.csv: mm, seen from the front, angles anticlockwise.

Checked: courtyards do not overlap; none comes within the fab's hole-to-copper distance of another
microphone's port, or under a screw head or the camera hole; parts stay on the board; buffers stay
near their csv position and capacitors near pin 5. Not checked: pads one by one, traces, vias.
Expected: a placement exists with no overlap (seed and settings below find one).
"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/array-208-placement.csv"
SEED = 34

# ---- courtyards, mm: (across, along) at angle 0; KiCad's footprints, `wcam` for the microphone ----
MIC = (2.95, 3.80)              # body 2.65 x 3.5 plus 0.15 a side
MIC_CENTRE = 0.71               # body's centre from the port, along +y
MIC_PIN5 = (-0.8375, 2.074)     # seen from the front (through the board)
CAP = (4.62, 2.32)              # 1206; pad centres at +-1.475 along x
CAP_PAD = 1.475
CHIP = (1.90, 1.00)             # 0402
BUF = (7.72, 3.52)              # TSSOP-8 with its leads, long side along the leads' span
# the buffer's supply pin 6 (VDD) at angle 0, seen from the front: the part is on the back, so
# pin 1 is at +x, +y and pin 6 at -x, one 0.65 mm pitch below the middle
BUF_PIN6 = (-2.85, -0.325)

# ---- holes and board, mm ----
PORT_HOLE = 0.8                 # non-plated, under each microphone
RING_ID = 1.2                   # its ground ring, opened
NPTH_COPPER = 0.2               # JLCPCB: non-plated hole to copper
CAMERA_HOLE = 16.0
MOUNT_OD = 6.6                  # kept free round a mounting hole: screw head, nut, washer
HOLE_MARGIN = 0.2               # courtyard to that or to the camera hole
RIM_HOLES = [(29.3, 60.3), (-53.4, 40.5), (-50.6, -44.0), (60.4, -28.9)]
INNER_HOLES = [(37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17.0, -44.75)]
TAB_HOLES = [(-55.0, -95.0), (55.0, -95.0)]
DISC_R = 72.5
TAB = (-60.0, 60.0, -100.0)     # x from, x to, lowest y
EDGE = 0.5                      # courtyard to board edge

# ---- limits of the placement ----
BUF_MAX = 7.0                   # buffer from its csv position
CAP_REACH = 1.85                # mic pin 5 to the capacitor's nearer pad, centres
RS_MAX = 9.0                    # series resistor from its buffer
LINK_MAX = 12.0                 # supply link from the middle of its four microphones

assert (RING_ID - PORT_HOLE) / 2 >= NPTH_COPPER - 1e-9, "ground ring too close to the port hole"
PORT_R = PORT_HOLE / 2 + NPTH_COPPER

# capacitor beside its mic, at angle 0: (centre x, y, angle), all with a pad at pin 5
_px, _py = MIC_PIN5
_above = MIC_CENTRE + MIC[1] / 2 + CAP[1] / 2
_left = -(MIC[0] / 2 + CAP[1] / 2)
CAP_SPOTS = [(x, y, a) for x, y, a in
             [(_px - CAP_PAD, _above, 0), (_px + CAP_PAD, _above, 0), (0.0, _above, 0),
              (_px, _above + CAP[0] / 2 - CAP[1] / 2, 90),
              (_left, _py - CAP_PAD, 90), (_left, _py + CAP_PAD, 90)]
             if min(math.dist((_px, _py), (x + s * CAP_PAD * math.cos(math.radians(a)),
                                           y + s * CAP_PAD * math.sin(math.radians(a))))
                    for s in (-1, 1)) <= CAP_REACH]


def read():
    rows = [r.split(",") for r in (ROOT / "docs/array-208.csv").read_text().splitlines()
            if r[:1] not in ("#", "x", "")]
    wiring = [r.split(",") for r in (ROOT / "docs/array-208-wiring.csv").read_text().splitlines()
              if r[:1].isdigit()]
    ports = [(float(r[0]), float(r[1])) for r in rows]
    net = [int(r[4]) for r in rows]
    buffers = {int(w[1]): (float(w[5]), float(w[6])) for w in wiring}
    return ports, net, buffers


def turn(x, y, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return c * x - s * y, s * x + c * y


def rect(x, y, size, deg):
    """A courtyard: (centre x, y, half width, half height, cos, sin, radius)."""
    w, h = size[0] / 2, size[1] / 2
    return (x, y, w, h, math.cos(math.radians(deg)), math.sin(math.radians(deg)), math.hypot(w, h))


def depth(a, b):
    """Penetration of two rectangles by separating axes, 0 if apart."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx * dx + dy * dy >= (a[6] + b[6]) ** 2:
        return 0.0
    least = 1e9
    for p, q in ((a, b), (b, a)):
        for ax, ay, own in ((p[4], p[5], p[2]), (-p[5], p[4], p[3])):
            other = q[2] * abs(ax * q[4] + ay * q[5]) + q[3] * abs(-ax * q[5] + ay * q[4])
            over = own + other - abs(dx * ax + dy * ay)
            if over <= 0:
                return 0.0
            least = min(least, over)
    return least


def gap(r, x, y):
    """Distance from the point to the rectangle."""
    dx, dy = x - r[0], y - r[1]
    u, v = dx * r[4] + dy * r[5], -dx * r[5] + dy * r[4]
    return math.hypot(max(0.0, abs(u) - r[2]), max(0.0, abs(v) - r[3]))


def corners(r):
    return [(r[0] + i * r[2] * r[4] - j * r[3] * r[5], r[1] + i * r[2] * r[5] + j * r[3] * r[4])
            for i in (-1, 1) for j in (-1, 1)]


def off_board(r):
    out = 0.0
    for x, y in corners(r):
        in_tab = TAB[0] + EDGE <= x <= TAB[1] - EDGE and TAB[2] + EDGE <= y < 0
        if not in_tab:
            out += max(0.0, math.hypot(x, y) - (DISC_R - EDGE))
    return out


class Board:
    def __init__(self):
        self.ports, self.net, self.csv = read()
        self.holes = [(x, y, MOUNT_OD / 2 + HOLE_MARGIN)
                      for x, y in RIM_HOLES + INNER_HOLES + TAB_HOLES]
        self.holes.append((0.0, 0.0, CAMERA_HOLE / 2 + HOLE_MARGIN))
        self.mid = [tuple(sum(p[k] for p, n in zip(self.ports, self.net) if n == c) / 4
                          for k in (0, 1)) for c in range(52)]

    def shapes(self, key, s):
        """(reference, type, x, y, angle, courtyard) of the parts of one movable object."""
        kind, i = key
        if kind == "mic":           # s = (angle, capacitor spot); the port stays
            x, y = self.ports[i]
            a, spot = s
            bx, by = turn(0.0, MIC_CENTRE, a)
            cx, cy, ca = CAP_SPOTS[spot]
            cx, cy = turn(cx, cy, a)
            return [(f"M{i}", "MIC", x, y, a, rect(x + bx, y + by, MIC, a)),
                    (f"CM{i}", "CM", x + cx, y + cy, a + ca, rect(x + cx, y + cy, CAP, a + ca))]
        if kind == "buf":           # s = (x, y, angle, capacitor spot)
            x, y, a, spot = s
            dx, dy = turn((0.0, 1.2, -1.2)[spot // 2], (BUF[1] + CAP[1]) / 2 * (1 if spot % 2 else -1), a)
            return [(f"U{i}", "BUF", x, y, a, rect(x, y, BUF, a)),
                    (f"CB{i}", "CB", x + dx, y + dy, a, rect(x + dx, y + dy, CAP, a))]
        x, y, a = s
        ref, typ = (f"RS{i}", "RS") if kind == "rs" else (f"LK{i}", "LK")
        return [(ref, typ, x, y, a, rect(x, y, CHIP, a))]

    def fixed(self, key, shapes):
        """Penetration into holes and over the edge, not counting other parts."""
        total = 0.0
        for _, typ, _, _, _, r in shapes:
            total += off_board(r)
            for x, y, radius in self.holes:
                if (x - r[0]) ** 2 + (y - r[1]) ** 2 < (radius + r[6]) ** 2:
                    total += max(0.0, radius - gap(r, x, y))
            for i, (x, y) in enumerate(self.ports):
                if (x - r[0]) ** 2 + (y - r[1]) ** 2 < (PORT_R + r[6]) ** 2:
                    if not (typ == "MIC" and key[1] == i):
                        total += max(0.0, PORT_R - gap(r, x, y))
        if key[0] == "mic":
            total += depth(shapes[0][5], shapes[1][5])
        return total


def place(seed):
    rnd = random.Random(seed)
    board = Board()
    keys = ([("mic", i) for i in range(208)] + [("buf", b) for b in sorted(board.csv)]
            + [(k, c) for c in range(52) for k in ("rs", "lk")])
    state, shapes, grid, cells = {}, {}, {}, {}

    def near(centre, radius):
        r = radius * math.sqrt(rnd.random())
        a = rnd.uniform(0, 2 * math.pi)
        return (centre[0] + r * math.cos(a), centre[1] + r * math.sin(a))

    def propose(key):
        kind, i = key
        if kind == "mic":
            a = 15 * rnd.randrange(24)
            if key in state and rnd.random() < 0.2:
                a = state[key][0]
            return (a, rnd.randrange(len(CAP_SPOTS)))
        if kind == "buf":
            return (*near(board.csv[i], BUF_MAX), 15 * rnd.randrange(12), rnd.randrange(6))
        if kind == "rs":
            centre, radius = state[("buf", i // 4)][:2], RS_MAX
        else:
            centre, radius = board.mid[i], LINK_MAX
        return (*near(centre, radius), 45 * rnd.randrange(4))

    def put(key, s):
        state[key] = s
        shapes[key] = board.shapes(key, s)
        for c in cells.get(key, ()):
            grid[c].discard(key)
        cells[key] = {(int(r[0] // 8), int(r[1] // 8)) for *_, r in shapes[key]}
        for c in cells[key]:
            grid.setdefault(c, set()).add(key)

    def penalty(key, parts):
        total = board.fixed(key, parts)
        kind, i = key       # a series resistor stays by its buffer, whichever of the two moves
        x, y = parts[0][2:4]
        if kind == "rs":
            total += max(0.0, math.dist((x, y), state[("buf", i // 4)][:2]) - RS_MAX)
        elif kind == "buf":
            total += sum(max(0.0, math.dist((x, y), state[("rs", c)][:2]) - RS_MAX)
                         for c in range(4 * i, 4 * i + 4) if ("rs", c) in state)
        others = set()
        for *_, r in parts:
            cx, cy = int(r[0] // 8), int(r[1] // 8)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    others |= grid.get((cx + dx, cy + dy), set())
        others.discard(key)
        for other in sorted(others):
            for *_, r in parts:
                for *_, q in shapes[other]:
                    total += depth(r, q)
        return total

    for key in keys:
        put(key, propose(key))
    for sweep in range(400):
        bad = [k for k in keys if penalty(k, shapes[k]) > 1e-9]
        if sweep % 5 == 0 or not bad:
            print(f"sweep {sweep}: {len(bad)} objects overlap", flush=True)
        if not bad:
            break
        rnd.shuffle(bad)
        for key in bad:
            best = penalty(key, shapes[key]), state[key]
            if best[0] < 1e-9:
                continue
            other = 1e9, state[key]
            for _ in range(150 if key[0] == "buf" else 60):
                s = propose(key)
                p = penalty(key, board.shapes(key, s))
                if s != state[key] and p < other[0]:
                    other = p, s
                if p < best[0] - 1e-9:
                    best = p, s
                if p < 1e-9:
                    break
            if best[1] == state[key] and rnd.random() < 0.4:
                best = other                    # stuck: the least bad other place, the others make room
            put(key, best[1])
    parts = [part[:5] for k in keys for part in shapes[k]]
    # a buffer's courtyard is the same turned by 180: face pin 6 to its capacitor
    at = {p[0]: p[2:4] for p in parts}
    for n, (ref, typ, x, y, a) in enumerate(parts):
        if typ == "BUF":
            cap = at["CB" + ref[1:]]
            parts[n] = (ref, typ, x, y, min((a, a + 180), key=lambda t: supply_way((x, y, t), cap,
                                                                                  state[("buf", int(ref[1:]))][2])))
    return board, parts


def supply_way(buf, cap, cap_angle):
    """From a buffer's pin 6 to the nearer pad of its capacitor; buf = (x, y, angle)."""
    px, py = turn(*BUF_PIN6, buf[2])
    ex, ey = turn(CAP_PAD, 0.0, cap_angle)
    return min(math.dist((buf[0] + px, buf[1] + py), (cap[0] + s * ex, cap[1] + s * ey))
               for s in (-1, 1))


def write(parts):
    lines = ["# Proposed placement, back face; the layout may change it. By agent-loop/array/place.py.",
             "# x, y seen from the front (as array-208.csv), angles anticlockwise in that view. KiCad "
             "counts the angle of a part on the back",
             "# differently: convert once, then check one microphone and one buffer by their pads.",
             "# MIC: x, y = port, angle = body's direction from it, 0 = +y.",
             "# BUF at 0: leads along +-x, pin 1 at +x, +y; pin 6 (VDD) at -x, below the middle "
             "(mirrored, being on the back).",
             "# CM, CB, RS, LK: two pads along x at 0, either way round.",
             "ref,type,x_mm,y_mm,angle_deg"]
    lines += [f"{ref},{typ},{x:.3f},{y:.3f},{a % 360}" for ref, typ, x, y, a in parts]
    OUT.write_text("\n".join(lines) + "\n")


def check():
    """Every pair, from the file alone."""
    board = Board()
    size = {"CM": CAP, "CB": CAP, "BUF": BUF, "RS": CHIP, "LK": CHIP}
    parts = []
    for line in OUT.read_text().splitlines():
        if line.startswith(("#", "ref")):
            continue
        ref, typ, x, y, a = line.split(",")
        x, y, a = float(x), float(y), float(a)
        if typ == "MIC":
            bx, by = turn(0.0, MIC_CENTRE, a)
            r = rect(x + bx, y + by, MIC, a)
        else:
            r = rect(x, y, size[typ], a)
        parts.append((ref, typ, x, y, a, r))
    count = {t: sum(p[1] == t for p in parts) for t in ("MIC", "CM", "BUF", "CB", "RS", "LK")}
    assert count == {"MIC": 208, "CM": 208, "BUF": 13, "CB": 13, "RS": 52, "LK": 52}, count
    by_ref = {p[0]: p for p in parts}
    errors = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            if depth(a[5], b[5]) > 2e-3:        # the file's rounding
                errors.append(f"{a[0]} overlaps {b[0]}")
    port_gap = 1e9
    for ref, typ, *_, r in parts:
        if off_board(r) > 2e-3:
            errors.append(f"{ref} is off the board")
        for x, y, radius in board.holes:
            if gap(r, x, y) < radius - 2e-3:
                errors.append(f"{ref} under the hole at {x}, {y}")
        for i, (x, y) in enumerate(board.ports):
            if not (typ == "MIC" and ref == f"M{i}"):
                port_gap = min(port_gap, gap(r, x, y) - PORT_HOLE / 2)
    if port_gap < NPTH_COPPER - 2e-3:
        errors.append(f"a courtyard is {port_gap:.3f} mm from a port hole")
    move = max(math.dist(by_ref[f"U{b}"][2:4], p) for b, p in board.csv.items())
    reach = 0.0
    for i, port in enumerate(board.ports):
        _, _, x, y, a, _ = by_ref[f"M{i}"]
        px, py = turn(*MIC_PIN5, a)
        _, _, cx, cy, ca, _ = by_ref[f"CM{i}"]
        ex, ey = turn(CAP_PAD, 0.0, ca)
        reach = max(reach, min(math.dist((x + px, y + py), (cx + s * ex, cy + s * ey))
                               for s in (-1, 1)))
    supply = []
    for b in board.csv:
        _, _, x, y, a, _ = by_ref[f"U{b}"]
        _, _, cx, cy, ca, _ = by_ref[f"CB{b}"]
        supply.append(supply_way((x, y, a), (cx, cy), ca))
        if supply[-1] > supply_way((x, y, a + 180), (cx, cy), ca) + 2e-3:
            errors.append(f"U{b} has its supply pin turned away from CB{b}")
    rs = max(math.dist(by_ref[f"RS{c}"][2:4], by_ref[f"U{c // 4}"][2:4]) for c in range(52))
    link = max(math.dist(by_ref[f"LK{c}"][2:4], board.mid[c]) for c in range(52))
    if (move > BUF_MAX + 2e-3 or reach > CAP_REACH + 2e-3 or rs > RS_MAX + 2e-3
            or link > LINK_MAX + 2e-3):
        errors.append("a buffer, capacitor, resistor or link is too far")
    hole_port = min(math.dist(h[:2], p) for h in board.holes[:-1] for p in board.ports)
    hole_part = min(gap(p[5], *h[:2]) for h in board.holes[:-1] for p in parts)
    print(f"{len(parts)} parts, {len(errors)} errors")
    print(f"buffers moved at most {move:.1f} mm; pin 5 to capacitor pad at most {reach:.2f} mm; "
          f"resistor from buffer {rs:.1f}, link from group {link:.1f} mm")
    print(f"buffer pin 6 to its capacitor's pad {min(supply):.1f}-{max(supply):.1f} mm")
    print(f"port hole edge to nearest other courtyard {port_gap:.2f} mm; mounting hole centre to "
          f"nearest port {hole_port:.1f}, to nearest courtyard {hole_part:.1f} mm")
    print("\n".join(errors[:20]))
    return not errors


if __name__ == "__main__":
    if "--check" not in sys.argv:
        write(place(SEED)[1])
    sys.exit(0 if check() else 1)
