# SPDX-License-Identifier: CERN-OHL-S-2.0
"""case-stack.svg: section through the case, true along the depth (hardware/case/body.py; mm from the front face), not across."""
from fig import FG, GREY, RAIL, Fig, light

R, METAL = RAIL, "#8b939e"
f = Fig(1100, 566, "Through the case, from the front to the back", "True in depth, 49 mm in all. Height not to scale.")
PX, X0, T, B = 15.5, 130, 168, 428
X = lambda mm: X0 + PX * mm


def slab(a, b, top, bottom, color, op=0.6):
    w = max(PX * (b - a), 3)
    f.raw(f'<rect x="{X(a):.1f}" y="{top}" width="{w:.1f}" height="{bottom - top}" rx="2" fill="{color}" fill-opacity="{op}" stroke="{color}" stroke-width="1.2"/>')
    f.outline([(X(a), top), (X(a) + w, top), (X(a) + w, bottom), (X(a), bottom)], 1)


def note(mm, y, lines, up=True, anchor="middle", to=None):
    end = to or (142 if up else 458)
    f.guide([(X(mm), y), (X(mm), end)], FG, 1.2, op=0.7)
    f.texts(X(mm), end - 7 - 19 * (len(lines) - 1) if up else end + 17, lines, anchor)


for top, bottom in ((T - 16, T - 3), (B + 3, B + 16)):
    slab(0, 33.7, top, bottom, METAL), slab(34, 49, top, bottom, METAL)
slab(24, 26, T, B, METAL), slab(26, 26.8, 270, 326, METAL)
hole = (276, 320)
for top, bottom in ((T, hole[0] - 3), (hole[1] + 3, B)):
    slab(.1, .6, top, bottom, FG), slab(1, 2, top, bottom, R["1V1"])
for y in list(range(T + 12, 262, 30)) + list(range(334, B - 12, 30)):
    slab(2, 3, y, y + 14, R["1V8"], 0.9)
slab(0, 24, *hole, R["5V"])
f.text(X(12), 303, "video camera", "middle")
slab(26.8, 27.8, 270, 326, "#cf7fb5", 0.9), slab(27.8, 31, 256, 340, R["VM"], 0.9)
slab(31.7, 33.3, T + 10, B - 10, R["3V3"]), slab(35, 43.6, 220, 370, R["5V"], 0.35), slab(43.6, 48.8, T + 4, B - 4, R["5V"])
slab(49, 55, T - 16, T + 26, GREY, 0.4), slab(49, 55, B - 26, B + 16, GREY, 0.4)
f.text(24, 286, "sound"), f.signal([(24, 298), (112, 298)])
f.text(X(51), 304, "user", color=FG)
note(.35, T, ["steel plate, mesh, gasket"], anchor="middle", to=142)
note(25, T, ["floor of the", "front half"]), note(32.5, T + 10, ["carrier"]), note(39.3, 220, ["electronics", "of the screen"]), note(46.2, T + 4, ["screen"])
note(2.5, B, ["array: board 1 mm thick, microphones", "behind their holes"], False, "start")
note(27.3, 326, ["soft pad"], False, "end"), note(29.6, 340, ["computer module"], False, "start"), note(52, B + 16, ["rubber", "corners"], False)
for pts in ([(X(28.6), 262 + 36), (X(25), 298), (X(25), T - 9), (X(14), T - 9)], [(X(25), 298), (X(25), B + 9), (X(14), B + 9)]):
    f.line(pts, R["BUS"], 3, on_blocks=True)
f.legend(30, 540, [("BUS", "way of the heat: from the computer's chip through the soft pad into the front half, and from the body to air and hands")])
f.save("case-stack")
