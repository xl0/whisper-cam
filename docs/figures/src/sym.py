# SPDX-License-Identifier: MIT
"""Symbols for circuits on top of fig.py, and a check of the connections as drawn.

Sch is a Fig that remembers wires, dots and pins. Every symbol takes a ref, draws itself, registers its pins as "ref.pin" and returns
{pin: (x, y)}. Parts with two ends are drawn between two points, leads included: res(f, "R1", a, b, "1 k"). The text beside a part is a
string or a list of lines, on side "l", "r", "t" or "b".

save(name, nets) reads the connections back from the geometry, by KiCad's rules: wires join where their ends meet or where a dot sits.
A T without a dot, an end on nothing and any difference from `nets` are warnings. nets: strings "pin pin =NET", all that the figure
must join. With board="tile" and refs as on that board, `all.py --board tile=FILE` compares connections and values with its netlist; a ref
"carrier/T1001" belongs to another board and is compared with that one.
"""
import math
import os
from collections import defaultdict

from board_parts import Netlist, compare
from fig import BG, FG, GREY, RAIL, Fig, light


class Sch(Fig):
    def __init__(self, *a):
        super().__init__(*a)
        self.wires, self.dots, self.pins, self.names, self.nc = [], [], {}, [], set()
        self.labels, self.two_ended = {}, set()

    def wire(self, *pts, rail=None, color=FG, width=None, clock=False):
        """rail: the wire carries a supply, in its colour and wide."""
        color = RAIL.get(rail, color)
        self.line(pts, color, width or (5 if rail else 2), arrow=False, dash="2.5 4" if clock else "")
        self.wires += list(zip(pts, pts[1:]))

    def join(self, x, y, rail=None, color=FG):
        self.dot(x, y, RAIL.get(rail, color), 6 if rail else 4.5)
        self.dots.append((x, y))

    def pin(self, ref, **pins):
        for k, v in pins.items():
            self.pins[f"{ref}.{k.lstrip('_')}"] = v
        return pins

    def name(self, net, x, y):
        self.names.append((net, (x, y)))

    def stroke(self, pts, color=FG, width=2, fill="none", close=False):
        """Artwork of a symbol: no wire, but no text may cross it."""
        d = " ".join(f"{'L' if i else 'M'}{x:g},{y:g}" for i, (x, y) in enumerate(pts)) + (" Z" if close else "")
        self.raw(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')
        self.edges += [(p, q, width) for p, q in zip(pts, list(pts[1:]) + (list(pts[:1]) if close else []))]

    def netlist(self):
        """(list of sets of pins and "=NET" that are joined, warnings)"""
        near = lambda p, q: abs(p[0] - q[0]) < .6 and abs(p[1] - q[1]) < .6

        def on(p, wire):
            (a, b), (c, d) = wire
            length = math.hypot(c - a, d - b) or 1
            along = ((p[0] - a) * (c - a) + (p[1] - b) * (d - b)) / length
            return -.6 < along < length + .6 and abs((p[0] - a) * (d - b) - (p[1] - b) * (c - a)) / length < .6
        parent, bad = {}, []

        def find(i):
            while parent.setdefault(i, i) != i:
                i = parent[i]
            return i

        def union(i, j):
            parent[find(i)] = find(j)
        items = [(k, p) for k, p in self.pins.items()] + [("=" + n, p) for n, p in self.names]
        for i, w in enumerate(self.wires):
            for p in w:
                hit = any(near(p, q) for _, q in items)
                for j, v in enumerate(self.wires):
                    if i != j and on(p, v):
                        hit = True
                        if near(p, v[0]) or near(p, v[1]) or any(near(p, d) for d in self.dots):
                            union(i, j)
                        else:
                            bad.append(f"T without a dot at {p}")
                if not hit:
                    bad.append(f"wire ends on nothing at {p}")
        for d in self.dots:
            hits = [i for i, w in enumerate(self.wires) if on(d, w)]
            for i in hits:
                union(hits[0], i)
            arms = sum(1 if near(d, self.wires[i][0]) or near(d, self.wires[i][1]) else 2 for i in hits) + sum(near(d, p) for _, p in items)
            if arms < 3:
                bad.append(f"dot with {arms} branches at {d}")
        for k, p in items:
            find(k)
            hit = k in self.nc
            for i, w in enumerate(self.wires):
                if on(p, w):
                    hit = True
                    if near(p, w[0]) or near(p, w[1]) or any(near(p, d) for d in self.dots):
                        union(k, i)
                    else:
                        bad.append(f"{k} touches a wire without a dot at {p}")
            for other, q in items:
                if other != k and near(p, q):
                    union(k, other)
                    hit = True
            if not hit:
                bad.append(f"{k} is not connected")
        nets = defaultdict(set)
        for i in parent:
            if isinstance(i, str):
                nets[find(i)].add(i)
        return list(nets.values()), bad

    def save(self, name, nets=None, board="", shorted=()):
        """nets=None prints what is drawn instead of checking it."""
        self.want, self.board, self.shorted = nets, board, shorted
        return super().save(name)

    def report(self, name, warnings):
        got, bad = self.netlist()
        drawn = {frozenset(n) for n in got if len(n) > 1}
        if self.want is None:
            print("\n".join("    " + repr(" ".join(sorted(n))) + "," for n in sorted(drawn, key=sorted)))
        else:
            want = {frozenset(n.split()) for n in self.want}
            bad += ["wanted but not drawn: " + " ".join(sorted(n)) for n in want - drawn] + ["drawn but not wanted: " + " ".join(sorted(n)) for n in drawn - want]
        files = dict(b.split("=", 1) for b in os.environ.get("FIG_BOARDS", "").split(os.pathsep) if b)
        for board, path in files.items() if self.board else ():
            own = {ref: ref for ref in self.labels.keys() | {p.split(".")[0] for p in self.pins} if "/" not in ref} if board == self.board else {
                ref: ref.split("/")[1] for ref in self.labels.keys() | {p.split(".")[0] for p in self.pins} if ref.startswith(board + "/")}
            drawn_here = [{own[i.split(".")[0]] + "." + i.split(".")[1] if i[0] != "=" else i for i in net if i.split(".")[0] in own or i[0] == "=" and board == self.board} for net in got]
            if own:
                bad += compare(drawn_here, {own[k]: v for k, v in self.labels.items() if k in own}, {own[k] for k in self.two_ended if k in own},
                               Netlist(path, self.shorted if board == self.board else ()))
        warnings += list(dict.fromkeys(bad))
        super().report(name, warnings)


# ---------------------------------------------------------------- text beside a part
def beside(f, x, y, text, side="r", off=14, color=FG, size=15):
    lines = [text] if isinstance(text, str) else list(text or ())
    step, n = size + 3, len(lines)
    y0 = {"t": y - off - step * (n - 1), "b": y + off + size * .75}.get(side, y + size * .36 - step * (n - 1) / 2)
    x0, anchor = {"l": (x - off, "end"), "r": (x + off, "start")}.get(side, (x, "middle"))
    for i, t in enumerate(lines):
        if t:
            f.text(x0, y0 + step * i, t, anchor, size, color=color)


# ---------------------------------------------------------------- parts with two ends, from point a to point b
def _two(f, ref, a, b, half, label, side, off, color, names="12"):
    length = math.dist(a, b)
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    assert length >= 2 * half, f"{ref}: only {length} px for the part"
    at = lambda t, n: (c[0] + u[0] * t - u[1] * n, c[1] + u[1] * t + u[0] * n)      # t along a-b, n across
    f.stroke([a, at(-half, 0)], color)
    f.stroke([at(half, 0), b], color)
    beside(f, *c, label, side or ("r" if abs(u[1]) > .5 else "t"), off)
    f.labels[ref] = label if isinstance(label, str) else " ".join(label or ())
    if names == "12":
        f.two_ended.add(ref)
    return at, f.pin(ref, **{"_" + names[0]: a, "_" + names[1]: b})


def res(f, ref, a, b, label="", side=None, color=FG, off=14):
    at, pins = _two(f, ref, a, b, 18, label, side, off, color)
    f.stroke([at(-18, -7), at(18, -7), at(18, 7), at(-18, 7)], color, close=True)
    return pins


def cap(f, ref, a, b, label="", side=None, color=FG, off=19):
    at, pins = _two(f, ref, a, b, 4, label, side, off, color)
    for t in (-4, 4):
        f.stroke([at(t, -14), at(t, 14)], color, 3)
    return pins


def ind(f, ref, a, b, label="", side=None, color=FG, off=18, turns=4):
    half = 8 * turns
    at, pins = _two(f, ref, a, b, half, label, side, off, color)
    f.stroke([at(-half + 16 * i + 8 - 8 * math.cos(k * math.pi / 8), -11 * math.sin(k * math.pi / 8)) for i in range(turns) for k in range(9)], color, 3)
    return pins


def diode(f, ref, a, k, label="", side=None, color=FG, off=16):
    """a: anode, k: cathode."""
    at, pins = _two(f, ref, a, k, 9, label, side, off, color, "AK")
    f.stroke([at(-9, -10), at(-9, 10), at(9, 0)], color, fill=color, close=True)
    f.stroke([at(9, -11), at(9, 11)], color, 2.5)
    return pins


# ---------------------------------------------------------------- transistors, centred on (x, y); turn counts counter-clockwise
def _mos(f, ref, x, y, turn, color, p, pins):
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[turn]
    at = lambda a, b: (x + a * c + b * s, y - a * s + b * c)
    draw = lambda *q, **k: f.stroke([at(*i) for i in q], color, **k)
    draw((-44, 0), (-19, 0)), draw((-19, -17), (-19, 17), width=3)
    for a, b in ((-19, -8), (-5, 5), (8, 19)):
        draw((-12, a), (-12, b), width=3)
    draw((-12, -13), (0, -13), (0, -38)), draw((-12, 13), (0, 13), (0, 38)), draw((-12, 0), (0, 0), (0, -13 if p else 13))
    draw(*((-1, 0), (-8, -5), (-8, 5)) if p else ((-11, 0), (-4, -5), (-4, 5)), fill=color, close=True)
    top, bottom = ("S", "D") if p else ("D", "S")
    where = {"G": at(-44, 0), top: at(0, -38), bottom: at(0, 38)}
    return f.pin(ref, **{"_" + n: where[k] for k, n in zip("GSD", pins)}) and where


def nmos(f, ref, x, y, turn=0, color=FG, pins="123"):
    """Unturned: gate left, drain on top, source at the bottom. pins: numbers of gate, source, drain."""
    return _mos(f, ref, x, y, turn, color, False, pins)


def pmos(f, ref, x, y, turn=0, color=FG, pins="123"):
    """Unturned: gate left, source on top, drain at the bottom."""
    return _mos(f, ref, x, y, turn, color, True, pins)


# ---------------------------------------------------------------- chips, gates, coils
def ic(f, ref, x, y, w, h, title, pins, color=GREY, stub=18, size=15, title_y=None):
    """Block with pins = [(side, offset along it, name, number)]: name inside, number above the stub. A pin registers by its number, or by its name
    if it has none."""
    f.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="5" fill="{color}" fill-opacity="0.2" stroke="{color}" stroke-width="2"/>')
    f.outline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    out = {}
    for side, o, name, number in pins:
        edge, end, inside, anchor, above, number_anchor = {
            "l": ((x, y + o), (x - stub, y + o), (x + 7, y + o + 5), "start", (x - 4, y + o - 5), "end"),
            "r": ((x + w, y + o), (x + w + stub, y + o), (x + w - 7, y + o + 5), "end", (x + w + 4, y + o - 5), "start"),
            "t": ((x + o, y), (x + o, y - stub), (x + o, y + 19), "middle", (x + o + 5, y - 5), "start"),
            "b": ((x + o, y + h), (x + o, y + h + stub), (x + o, y + h - 8), "middle", (x + o + 5, y + h + 15), "start")}[side]
        f.stroke([edge, end], color)
        if name:
            f.text(*inside, name, anchor, size)
        if number:
            f.text(*above, str(number), number_anchor, 13, color=GREY)
        out[name or str(number)] = end
        f.pin(ref, **{"_" + str(number or name.replace("/", "n")): end})
    for i, t in enumerate(title):
        f.text(x + w / 2, (title_y or y + h / 2 + 5) + 19 * (i - (len(title) - 1) / 2), t, "middle", 15, "normal" if i else "bold")
    f.labels[ref] = " ".join(title)
    return out


def gate(f, ref, x, y, label="", color=FG, left=False, enable=False, pins=("A", "Y", "OE"), stub=16):
    """Buffer: a triangle that points right (left=True: left), its middle at (x, y). enable: a third pin with a ring below (active low)."""
    s = -1 if left else 1
    f.stroke([(x - 18 * s, y - 18), (x - 18 * s, y + 18), (x + 18 * s, y)], color, close=True)
    f.stroke([(x - 18 * s, y), (x - (18 + stub) * s, y)], color), f.stroke([(x + 18 * s, y), (x + (18 + stub) * s, y)], color)
    out = {"_" + pins[0]: (x - (18 + stub) * s, y), "_" + pins[1]: (x + (18 + stub) * s, y)}
    if enable:
        f.raw(f'<circle cx="{x:g}" cy="{y + 13:g}" r="4" fill="{BG}" stroke="{color}" stroke-width="2"/>')
        f.stroke([(x, y + 17), (x, y + 32)], color)
        out["_" + pins[2]] = (x, y + 32)
    if label:
        beside(f, x, y, label, "t", 24)
    f.pin(ref, **out)
    return {k[1:]: v for k, v in out.items()}


def windings(f, ref, x, y, h, pins):
    """Transformer: two upright coils of height h with the core at (x, y); pins: left top, middle, bottom, right top, middle, bottom."""
    n, out = 4, {}
    for s, (top, tap, bottom) in ((-1, pins[:3]), (1, pins[3:])):
        f.stroke([(x + s * 26, y - h / 2), (x + s * 12, y - h / 2)] + [(x + s * (12 - 8 * math.sin(k * math.pi / 8)), y - h / 2 + h / n * (i + (1 - math.cos(k * math.pi / 8)) / 2))
                                                                       for i in range(n) for k in range(9)] + [(x + s * 26, y + h / 2)], width=2.5)
        f.stroke([(x + s * 12, y), (x + s * 26, y)], width=2.5)
        out |= {"_" + str(top): (x + s * 26, y - h / 2), "_" + str(tap): (x + s * 26, y), "_" + str(bottom): (x + s * 26, y + h / 2)}
    for d in (-1.5, 1.5):
        f.stroke([(x + d, y - h / 2), (x + d, y + h / 2)], width=1.5)
    f.pin(ref, **out)
    return {k[1:]: v for k, v in out.items()}


# ---------------------------------------------------------------- nets
def gnd(f, x, y, color=FG):
    f.stroke([(x, y), (x, y + 8)], color)
    for i, w in enumerate((13, 8, 3)):
        f.stroke([(x - w, y + 8 + 5 * i), (x + w, y + 8 + 5 * i)], color, 2.5)
    f.name("GND", x, y)


def rail(f, x, y, net, down=False, side="t", text=None):
    """Supply symbol: a bar with the rail's name in its colour. text: other words than the net's name."""
    color, s = RAIL.get(net, RAIL.get((text or net).split()[0], FG)), 1 if down else -1
    f.stroke([(x, y), (x, y + 8 * s)], color), f.stroke([(x - 14, y + 8 * s), (x + 14, y + 8 * s)], color, 3.5)
    if side == "t":
        f.text(x, y + (27 if down else -15), text or net, "middle", 15, "bold", light(color))
    else:
        f.text(x + (20 if side == "r" else -20), y + 8 * s + 5, text or net, "start" if side == "r" else "end", 15, "bold", light(color))
    f.name(net, x, y)


def netlabel(f, x, y, net, side="l", color=FG, size=15, text=None):
    """Flag like KiCad's global label; its tip touches (x, y). side "l": the flag lies left of the point."""
    t, s = text or net, -1 if side == "l" else 1
    w = sum(.3 if c in "ijl.,|I " else .72 if c.isupper() or c in "_%" else .56 for c in t) * size + 14
    f.stroke([(x, y), (x + 9 * s, y - 12), (x + (9 + w) * s, y - 12), (x + (9 + w) * s, y + 12), (x + 9 * s, y + 12)], color, 1.5, close=True)
    f.text(x + (9 + w / 2 - 2) * s, y + 5, t, "middle", size, color=light(color) if color != FG else FG)
    f.name(net, x, y)
