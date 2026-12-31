# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Depths, mm from the front face: hardware/case/body.py. Not to scale across, true along the depth (13 px a millimetre)."""
from wcfig import KIND, Fig

f = Fig("case-stack", 500, "Through the case, from the front to the back")
f.text(24, 34, "Through the case, from the front to the back", 17, bold=True)
X = lambda mm: 90 + 13 * mm
T, B = 110, 360                                   # top, bottom of the section
def slab(y0, y1, t, b, kind):
    f.rect(X(y0), t, max(13 * (y1 - y0), 3), b - t, kind, r=1, width=1)
def note(mm, y, t, text, up=True, anchor="middle"):
    f.line([(X(mm), y), (X(mm), t)], width=1)
    lines = [text] if isinstance(text, str) else text
    for i, s in enumerate(lines):
        f.text(X(mm), (t - 6 - 15 * (len(lines) - 1 - i)) if up else t + 14 + 15 * i, s, 12.5, anchor=anchor)
# aluminium: front half with its floor, back half
for t, b in ((T - 14, T - 2), (B + 2, B + 14)):
    slab(0, 33.7, t, b, "plain")
    slab(34, 49, t, b, "plain")
slab(24, 26, T, B, "plain")
slab(26, 26.8, 205, 245, "plain")
slab(.1, .6, T, B, "bad")
slab(1, 2, T, B, "digital")
for y in range(T + 14, B, 34):
    if not 200 < y < 262:
        slab(2, 3, y, y + 14, "sound")
f.out.append(f'<rect x="{X(.05)}" y="222" width="{13 * 2.1}" height="26" fill="#fbfaf7"/>')
slab(0, 24.5, 218, 252, "sound")
f.text(X(12), 240, "video camera", 13, anchor="middle")
slab(26.8, 27.8, 205, 245, "bad")
slab(27.8, 31, 196, 254, "compute")
slab(31.7, 33.3, T + 8, B - 8, "digital")
slab(35, 43.6, 160, 310, "compute")
slab(43.6, 47.7, T + 6, B - 6, "compute")
slab(47.7, 48.8, T, B, "compute")
slab(49, 55, T - 14, T + 26, "plain")
slab(49, 55, B - 26, B + 14, "plain")
f.text(30, 240, "sound", 13, KIND["sound"][1], bold=True)
f.arrow([(30, 250), (84, 250)], color=KIND["sound"][1])
f.text(X(55) + 14, 240, "user", 13, "#5b6470", bold=True)
note(.35, T - 14, 74, ["steel plate 0.5 mm,", "mesh, gasket"], anchor="start")
note(25, T, 74, ["floor of the", "front half"])
note(32.5, T + 8, 74, ["carrier"])
note(39, 160, 74, ["screen's", "electronics"])
note(48.2, T, 74, ["screen"])
note(2.5, B, 396, ["array board 1 mm, with microphones", "behind their holes"], up=False, anchor="start")
note(27.3, 245, 396, ["pad 1 mm on", "a raised spot "], up=False, anchor="end")
note(30, 254, 396, ["computer module"], up=False, anchor="start")
note(52, B + 14, 396, ["rubber corners"], up=False)
f.line([(X(0), 462), (X(49), 462)], width=1.2, head=True, tail=True)
f.text(X(24.5), 482, "49 mm of milled aluminium in two halves; the heat of the computer goes through the pad into the front half", 12.5, "#5b6470", "middle")
f.save()
