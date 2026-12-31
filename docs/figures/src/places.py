# SPDX-License-Identifier: CERN-OHL-S-2.0
"""small-board-places.svg, array-places.svg, carrier-places.svg: where things are, read from the KiCad boards on every run."""
import sys
from collections import defaultdict
from pathlib import Path

from fig import FG, GREY, RAIL, Fig

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agent-loop/board"))
from look import Board  # noqa: E402

R = RAIL


def hull(points):
    """Convex hull, counter-clockwise."""
    points = sorted(set(points))

    def half(ps):
        out = []
        for p in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points) + half(points[::-1]) or points


def draw(name, folder, width, scale, x0, title, sub, blocks, mm):
    """blocks: (refs, colour, side of the label "l" or "r", title, more words). A ref ending in * stands for all that begin so."""
    board = Board(ROOT / f"hardware/{folder}/{folder}.kicad_pcb")
    left, top, right, bottom = board.box
    at = lambda x, y: (x0 + (x - left) * scale, 100 + (y - top) * scale)
    f = Fig(width, round(100 + (bottom - top) * scale + 62), title, sub)
    path = lambda q: "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in q)
    edges = sorted(board.edge, key=lambda e: -len(e) - 1000 * (max(p[0] for p in e) - min(p[0] for p in e) > 25))
    for e in edges:
        f.raw(f'<path d="{path([at(*p) for p in e])}" fill="none" stroke="{FG}" stroke-width="2"/>')
    pads = defaultdict(list)
    for x, y, w, h, angle, shape, layers, drill, net, pin in board.pads:
        pads[pin.split(".")[0]].append((x, y, w, h, drill, net))
    for x, y, w, h, drill, _ in (p for ref, q in pads.items() if ref[0] == "H" and ref[1:].isdigit() for p in q[:1]):
        if drill:
            f.raw('<circle cx="{:.1f}" cy="{:.1f}" r="{:.1f}" fill="none" stroke="{}" stroke-width="1.5"/>'.format(*at(x, y), drill[0] * scale / 2, GREY))
    labels, sides = {"l": [], "r": []}, {r: s for _, _, r, s in board.refs}
    for refs, color, side, head, *more in blocks:
        centres = []
        if "+" in refs:                                          # one thing on several plugs
            pads[refs] = [q for ref in refs.split("+") for q in pads[ref]]
        for ref in [r for want in refs.split() for r in sorted(pads) if r == want or want[-1] == "*" and r.startswith(want[:-1])]:
            if refs == "MK*":                                    # a microphone: its sound port is the footprint's origin
                x, y = next(at(a, b) for a, b, r, _ in board.refs if r == ref)
                f.raw(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{1.35 * scale:.1f}" fill="{color}" fill-opacity="0.6" stroke="{color}"/>')
                centres.append((x, y))
                continue
            q = hull([at(x, y) for x, y, *_ in pads[ref]])
            if len(q) == 2:
                q = [q[0], q[1], q[1]]
            behind = sides.get(ref) == "B"
            f.raw(f'<path d="{path(q)} Z" fill="{color}" stroke="{color}" stroke-width="{1.8 * scale:.1f}" stroke-linejoin="round" opacity="{0.3 if behind else 0.75}"/>')
            centres.append((sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)))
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
    ("MK*", R["1V8"], "r", "32 microphones", "the hole in the middle is", "for a camera"), ("U1 U2", R["1V8"], "l", "Clock buffers", "among the microphones"),
    ("U20", R["1V1"], "l", "FPGA", "microphone lines come from above"), ("U3", R["2V2"], "r", "Regulator 1.8 V", "for the microphones"),
    ("U40", R["1V8"], "l", "USB chip for the sound"), ("J6", R["USB"], "l", "USB-C, Data"), ("U21", R["3V3"], "l", "Flash"), ("J4", GREY, "l", "Pin row", "JTAG, serial line"),
    ("U33 U34", R["USB"], "l", "USB chip to program"), ("J1", R["USB"], "l", "USB-C, Program"), ("U31 U36 U37", R["5V"], "r", "eFuses", "one for each source"),
    ("U38 U39", R["5V"], "r", "Switches", "carrier first"), ("J3", R["5V"], "r", "Laboratory supply"), ("U32 L1", R["5V"], "r", "Converter 2.3 V", "the only one here that switches"),
    ("U26", R["5V"], "r", "Regulator 3.3 V"), ("U23", R["3V3"], "r", "Network chip"), ("T1", GREY, "r", "Transformer"), ("J5", R["5V"], "r", "Flat cable", "to the carrier"),
    ("J2", GREY, "r", "Network jack")), "Grey circles: holes for screws and pins.")
draw("array-places", "array", 1100, 4.0, 260, "Where things are on the array", "The disc listens; everything else sits on the tab below it.", (
    ("MK*", R["1V8"], "r", "208 microphones", "hole for the camera", "in the middle"),
    ("U1 U2 U3 U4 U5 U6 U7 U8 U9 U10 U11 U12 U13", R["1V8"], "l", "13 clock buffers", "each amid its patch"),
    ("U24 U25", R["2V2"], "l", "Regulators 1.8 V", "for the microphones"), ("U28", R["2V2"], "l", "Regulator 1.1 V"), ("U26", R["5V"], "l", "Regulator 3.3 V", "the warmest part"),
    ("U38 U39", R["5V"], "l", "Switches", "carrier first"), ("U32 L1", R["5V"], "l", "Converter 2.3 V", "for use at a PC"), ("J3", R["USB"], "l", "USB-C, Program"),
    ("U33 U34", R["USB"], "l", "USB chip to program"), ("U20", R["1V1"], "r", "FPGA", "turned by 45 degrees"), ("U23", R["3V3"], "r", "Network chip"), ("T1", GREY, "r", "Transformer"),
    ("J1", R["5V"], "r", "Flat cable", "to the carrier"), ("J2", GREY, "r", "Network jack"), ("U30", R["3V3"], "r", "Temperature sensor")), "Jack, USB-C and converter: only in the build for the PC.")
draw("carrier-places", "carrier", 1100, 3.7, 232, "Where things are on the carrier", "The module lies over the middle; what switches large currents stands at the right end.", (
    ("XA1+XB1+XJ1", R["VM"], "l", "Computer module", "on three connectors"), ("J3", GREY, "l", "J3: HDMI", "on the back"), ("U801", R["5V"], "l", "USB hub"), ("U902", R["3V3"], "l", "Clock chip"),
    ("J902", R["3V3"], "l", "microSD", "on the back"), ("J7", R["5V"], "l", "J7: key board"), ("J10", GREY, "l", "J10: power key"), ("J2", R["USB"], "l", "J2: port board"),
    ("J8", R["5V"], "l", "J8: flat cable"), ("T1001", GREY, "l", "Transformer"), ("J901", R["3V3"], "r", "Wi-Fi card"), ("U301 U401 U501 L301 L401 L501", R["BUS"], "r", "Three converters", "with their coils"),
    ("U204 L201", R["5V"], "r", "Converter 2.3 V"), ("U201 U202", R["5V"], "r", "Output eFuses"), ("U11 U12 U13", R["BUS"], "r", "Input eFuses"), ("J1", R["BUS"], "r", "J1: batteries", "on the back"),
    ("U601", R["3V3"], "r", "Controller"), ("J4 J6 J9", R["5V"], "r", "J4, J6, J9", "screen, camera, spare")), "Faint: on the back.")
