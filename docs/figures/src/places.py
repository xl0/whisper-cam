# SPDX-License-Identifier: CERN-OHL-S-2.0
"""small-board-places.svg, array-places.svg, carrier-places.svg: where things are, read from the KiCad boards on every run."""
import csv
import math
import sys
from pathlib import Path

from fig import FG, GREY, RAIL, Fig

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agent-loop/board"))
from look import Board, every, get, nums, parse  # noqa: E402

R = RAIL
SMALL = {f"MK{i}": (r["part"], r["hole"]) for i, r in enumerate(csv.DictReader(
    r for r in (ROOT / "docs/array-32.csv").read_text().splitlines() if r[0] != "#"), 1)}       # the small board's microphones: type, hole
OF = lambda part: " ".join(m for m, (p, _) in SMALL.items() if p == part)


def bodies(path):
    """{ref: ([four corners], side)}: the outline on the fab layer, or the courtyard where there is none, turned with the part."""
    out = {}
    for part in every(parse(path.read_text()), "footprint"):
        ref = next(p[2] for p in every(part, "property") if p[1] == "Reference")
        place, side = get(part, "transform"), get(part, "layer")[1][0]
        (x0, y0), angle = nums(get(place, "translate")), nums(get(place, "rotate"))[0]
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        for layer in (side + ".Fab", side + ".CrtYd"):
            points = [nums(get(g, end)) for g in part if isinstance(g, list) and g[0] in ("fp_line", "fp_rect") and get(g, "layer")[1] == layer for end in ("start", "end")]
            points += [nums(q) for g in every(part, "fp_poly") if get(g, "layer")[1] == layer for q in every(get(g, "pts"), "xy")]
            if points:
                xs, ys = zip(*points)
                corners = ((min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys)))
                out[ref] = [(x0 + x * c + y * s, y0 - x * s + y * c) for x, y in corners], side
                break
    return out


def mouth(corners, edges, way=None):
    """The side of a plug where the cable goes in: the one nearest the board's edge, or the farthest in the direction `way`."""
    sides = list(zip(corners, corners[1:] + corners[:1]))
    middle = lambda s: ((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)
    if way:
        return max(sides, key=lambda s: middle(s)[0] * way[0] + middle(s)[1] * way[1])

    def far(s):
        (x, y), best = middle(s), 1e9
        for e in edges:
            for (a, b), (c, d) in zip(e, e[1:]):
                t = max(0, min(1, ((x - a) * (c - a) + (y - b) * (d - b)) / ((c - a) ** 2 + (d - b) ** 2 or 1)))
                best = min(best, math.hypot(x - a - t * (c - a), y - b - t * (d - b)))
        return best
    return min(sides, key=far)


def draw(name, folder, width, scale, x0, title, sub, blocks, mm, ways={}):
    """blocks: (refs, colour, side of the label "l" or "r", title, more words). A ref ending in * stands for all that begin so, one in brackets is
    drawn over the others without a label's line. Refs J... are plugs and get a bar at their mouth; ways: where the nearest edge misleads."""
    path = ROOT / f"hardware/{folder}/{folder}.kicad_pcb"
    board, body = Board(path), bodies(path)
    left, top, right, bottom = board.box
    at = lambda x, y: (x0 + (x - left) * scale, 100 + (y - top) * scale)
    f = Fig(width, round(100 + (bottom - top) * scale + 62), title, sub)
    svg = lambda q: "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in q)
    edges = sorted(board.edge, key=lambda e: -len(e) - 1000 * (max(p[0] for p in e) - min(p[0] for p in e) > 25))
    for e in edges:
        f.raw(f'<path d="{svg([at(*p) for p in e])}" fill="none" stroke="{FG}" stroke-width="2"/>')
    holes = {}
    for x, y, *_, drill, _, pin in board.pads:                    # of screws and pins; the vias round them are smaller
        if drill and pin[0] == "H" and pin[1:].split(".")[0].isdigit():
            holes[pin.split(".")[0]] = max(holes.get(pin.split(".")[0], (0,)), (drill[0], x, y))
    for drill, x, y in holes.values():
        f.raw('<circle cx="{:.1f}" cy="{:.1f}" r="{:.1f}" fill="none" stroke="{}" stroke-width="1.5"/>'.format(*at(x, y), drill * scale / 2, GREY))
    labels = {"l": [], "r": []}
    for refs, color, side, head, *more in blocks:
        centres = []
        for ref in [r for want in refs.split() for r in sorted(body) if r == want.strip("()") or want[-1] == "*" and r.startswith(want[:-1])]:
            if folder != "carrier" and ref[:2] == "MK":          # a microphone: its sound port is the footprint's origin; hollow: hole of 0.6 mm
                x, y = next(at(a, b) for a, b, r, _ in board.refs if r == ref)
                f.raw(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{1.35 * scale:.1f}" fill="{color}" fill-opacity="{0 if folder == "tile" and SMALL[ref][1] == "0.6" else 0.6}" stroke="{color}"{' stroke-width="2"' if folder == "tile" else ""}/>')
                centres.append((x, y))
                continue
            corners, layer = body[ref]
            fill = "#6b2a2d" if f"({ref})" in refs else color
            q = [at(*p) for p in corners]
            f.raw(f'<path d="{svg(q)} Z" fill="{fill}" stroke="{fill}" stroke-width="1.5" stroke-linejoin="round" opacity="{0.35 if layer == "B" else 0.8}"/>')
            if ref[0] == "J" and ref not in ways or ways.get(ref):
                f.raw(f'<path d="{svg([at(*p) for p in mouth(corners, board.edge, ways.get(ref))])}" fill="none" stroke="#ffffff" stroke-width="4"/>')
            if f"({ref})" not in refs:
                centres.append((sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4))
        assert centres, refs
        labels[side].append((min(centres) if side == "l" else max(centres), color, head, more))
    for side, x, anchor in (("l", x0 - 34, "end"), ("r", x0 + (right - left) * scale + 34, "start")):
        rows, y = sorted(labels[side], key=lambda r: r[0][1]), 0
        heights = [19 * (1 + len(r[3])) + 9 for r in rows]
        places = []
        for r, h in zip(rows, heights):
            y = max(y, r[0][1] - h / 2, 96)
            places.append(y)
            y += h
        over = max(0, y - (f.H - 40))
        for i in range(len(places) - 1, -1, -1):                 # push up what would leave the canvas
            limit = (places[i + 1] if i + 1 < len(places) else f.H - 40) - heights[i]
            places[i] = min(places[i], limit)
        for (point, color, head, more), y in zip(rows, places):
            f.guide([point, (x + (6 if anchor == "end" else -6), y + 10)], FG, 1.2, op=0.7)
            f.dot(*point, r=2.5)
            f.text(x, y + 15, head, anchor, weight="bold")
            f.texts(x, y + 34, more, anchor, color=GREY)
    xs, ys = (x0 + 0, x0 + (right - left) * scale), f.H - 36
    f.line([(xs[0], ys), (xs[1], ys)], GREY, 1.5, both=True)
    f.text(sum(xs) / 2, ys + 20, f"{round(right - left, 1):g} x {round(bottom - top, 1):g} mm, seen from the side with the parts. {mm}", "middle", color=GREY)
    f.save(name)


draw("small-board-places", "tile", 1100, 4.6, 334, "Where things are on the small board", "Quiet at the top, loud at the bottom: the microphones stand far from everything that switches.", (
    (OF("SPH0655LM4H-1"), R["1V8"], "r", "16 x SPH0655LM4H-1", "full: sound hole 0.8 mm,", "hollow: 0.6 mm"),
    (OF("SPH0641LU4H-1"), R["VM"], "r", "16 x SPH0641LU4H-1", "full and hollow as above;", "large hole: for a camera"), ("U1 U2", R["1V8"], "l", "Clock buffers", "among the microphones"),
    ("U20", R["1V1"], "l", "FPGA", "microphone lines come from above"), ("U3", R["2V2"], "r", "Regulator 1.8 V", "for the microphones"),
    ("U40", R["1V8"], "l", "USB chip for the sound"), ("J6", R["USB"], "l", "USB-C, Data"), ("U21", R["3V3"], "l", "Flash"), ("J4", GREY, "l", "Pin row", "JTAG, serial line"),
    ("U33 U34", R["USB"], "l", "USB chip to program"), ("J1", R["USB"], "l", "USB-C, Program"), ("U31 U36 U37", R["5V"], "r", "eFuses", "one for each source"),
    ("U38 U39", R["5V"], "r", "Switches", "carrier first"), ("J3", R["5V"], "r", "Laboratory supply"), ("U32 L1", R["5V"], "r", "Converter 2.3 V", "the only one here that switches"),
    ("U26", R["5V"], "r", "Regulator 3.3 V"), ("U23", R["3V3"], "r", "Network chip"), ("T1", GREY, "r", "Transformer"), ("J5", R["5V"], "r", "Flat cable", "to the carrier"),
    ("J2", GREY, "r", "Network jack")), "White bar: where the cable goes in.", {"J4": None, "J5": (0, 1)})
draw("array-places", "array", 1100, 4.0, 260, "Where things are on the array", "The disc listens; everything else sits on the tab below it.", (
    ("MK*", R["1V8"], "r", "208 microphones", "hole for the camera", "in the middle"),
    ("U1 U2 U3 U4 U5 U6 U7 U8 U9 U10 U11 U12 U13", R["1V8"], "l", "13 clock buffers", "each amid its patch"),
    ("U24 U25", R["2V2"], "l", "Regulators 1.8 V", "for the microphones"), ("U28", R["2V2"], "l", "Regulator 1.1 V"), ("U26", R["5V"], "l", "Regulator 3.3 V", "the warmest part"),
    ("U38 U39", R["5V"], "l", "Switches", "carrier first"), ("U32 L1", R["5V"], "l", "Converter 2.3 V", "for use at a PC"), ("J3", R["USB"], "l", "USB-C, Program"),
    ("U33 U34", R["USB"], "l", "USB chip to program"), ("U20", R["1V1"], "r", "FPGA", "turned by 45 degrees"), ("U23", R["3V3"], "r", "Network chip"), ("T1", GREY, "r", "Transformer"),
    ("J1", R["5V"], "r", "Flat cable", "to the carrier"), ("J2", GREY, "r", "Network jack"), ("U30", R["3V3"], "r", "Temperature sensor")), "White bar: where the cable goes in.", {"J1": (0, 1)})
draw("carrier-places", "carrier", 1100, 3.7, 232, "Where things are on the carrier", "The module lies over the middle; what switches large currents stands at the right end.", (
    ("MK1 (XA1) (XB1) (XJ1)", R["VM"], "l", "Computer module", "on three connectors"), ("J3", GREY, "l", "J3: HDMI", "on the back"), ("U801", R["5V"], "l", "USB hub"), ("U902", R["3V3"], "l", "Clock chip"),
    ("J902", R["3V3"], "l", "microSD", "on the back"), ("J7", R["5V"], "l", "J7: key board"), ("J10", GREY, "l", "J10: power key"), ("J2", R["USB"], "l", "J2: port board"),
    ("J8", R["5V"], "l", "J8: flat cable"), ("T1001", GREY, "l", "Transformer"), ("J13", R["3V3"], "r", "J13: camera head", "on the back"), ("J901", R["3V3"], "r", "Wi-Fi card"), ("U301 U401 U501 L301 L401 L501", R["BUS"], "r", "Three converters", "with their coils"),
    ("U204 L201", R["5V"], "r", "Converter 2.3 V"), ("U201 U202", R["5V"], "r", "Output eFuses"), ("U11 U12 U13", R["BUS"], "r", "Input eFuses"), ("J1", R["BUS"], "r", "J1: batteries", "on the back"),
    ("U601", R["3V3"], "r", "Controller"), ("J4 J6 J9", R["5V"], "r", "J4, J6, J9", "screen, USB camera, spare")), "White bar: where the cable goes in. Faint: on the back.", {"J901": (1, 0), "J13": (0, 1)})
