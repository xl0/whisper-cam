# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D models of parts KiCad has none of, from their drawings: the flat cable connector JUSHUO AFC01-S40FCA-00, the jack HanRun
HR911130C, the 1.27 mm box header XKB X1270WVS-2x05B and a 3.2 x 2.5 mm oscillator (height guessed: 1 mm). The connector:
origin in the middle of the body, the flex enters at -y (KiCad's +y), the flap closed; no contacts inside. The jack: origin between the two posts, on the board's surface; z up, the
opening at +y (KiCad's -y).

    QT_QPA_PLATFORM=offscreen freecad lib-tools/array_models.py    (in hardware/; FreeCAD 0.21)

Simplified: a shell with a plain opening, no contacts, LEDs or spring fingers."""
import os

import FreeCAD as App
import ImportGui
import Part
from FreeCAD import Vector as V

OUT = "array/wcam.3dshapes/RJ45_Hanrun_HR911130C.step"
W, H, FRONT, BACK, TAIL = 16.0, 13.3, 10.80, -10.40, 3.5
box = lambda w, d, h, x, y, z: Part.makeBox(w, d, h, V(x - w / 2, y, z))
shell = box(W, FRONT - BACK, H, 0, BACK, 0)
shell = shell.cut(box(11.9, 12.0, 7.0, 0, FRONT - 12.0, 3.6)).cut(box(6.2, 12.0, 2.6, 0, FRONT - 12.0, 1.4))
for x in (-7.745, 7.745):
    shell = shell.fuse(box(0.3, 1.4, TAIL, x, -3.05 - 0.7, -TAIL + 0.01))
posts = [Part.makeCylinder(1.55, 3.0, V(x, 0, -3.0)) for x in (-5.715, 5.715)]
at = [(5.715 - 1.27 * (n - 1), -(8.89 if n % 2 else 6.35)) for n in range(1, 11)] + [(x, 4.90) for x in (6.625, 4.085, -4.085, -6.625)]
pins = [Part.makeBox(0.5, 0.5, TAIL + 1, V(x - 0.25, y - 0.25, -TAIL)) for x, y in at]


def save(name, out, shapes):
    doc = App.newDocument(name)
    parts = []
    for label, shape, colour in shapes:
        o = doc.addObject("Part::Feature", label)
        o.Shape = shape
        o.ViewObject.ShapeColor = colour
        parts.append(o)
    doc.recompute()
    ImportGui.export(parts, out)


BLACK, GOLD = (0.12, 0.12, 0.13), (0.85, 0.70, 0.30)
save("jack", OUT, [("shell", shell, (0.75, 0.75, 0.76)), ("posts", Part.makeCompound(posts), BLACK), ("pins", Part.makeCompound(pins), GOLD)])

# box header: origin in the middle, pins along y; the walls' thickness is guessed
body = box(5.5, 12.65, 5.6, 0, -12.65 / 2, 0).cut(box(4.2, 11.4, 5.0, 0, -11.4 / 2, 1.2)).cut(box(2.0, 2.2, 5.0, -2.5, -1.1, 1.2))
pins = [box(0.4, 0.4, 4.4, x, 1.27 * i - 0.2, 0.2).fuse(box(2.6, 0.4, 0.2, x + (1.3 if x > 0 else -1.3), 1.27 * i - 0.2, 0))
        for x in (-0.635, 0.635) for i in range(-2, 3)]
save("jtag", "array/wcam.3dshapes/BoxHeader_2x05_P1.27mm_SMD.step", [("body", body, BLACK), ("pins", Part.makeCompound(pins), GOLD)])

# FFC connector, 40 ways: body 24.4 x 5.34 x 2.0, slot for the 20.5 mm flex, flap, solder tails at +y, fitting nails
body = box(24.4, 5.34, 2.0, 0, -2.67, 0).cut(box(20.6, 2.8, 0.45, 0, -2.67, 0.7)).cut(box(22.0, 1.3, 0.6, 0, -2.67, 1.4))
flap = box(22.0, 1.3, 0.6, 0, -2.67, 1.4)
tails = [box(0.2, 0.9, 0.15, -9.75 + 0.5 * i, 2.57, 0) for i in range(40)]
nails = [box(1.5, 1.0, 0.2, x, -0.2, 0) for x in (-11.7, 11.7)]
save("ffc", "array/wcam.3dshapes/FFC_40P_0.5mm_AFC01.step",
     [("body", body, (0.90, 0.87, 0.78)), ("flap", flap, BLACK), ("contacts", Part.makeCompound(tails + nails), (0.75, 0.75, 0.76))])

# oscillator, 4 pads: origin in the middle
body, lid = box(3.2, 2.5, 0.75, 0, -1.25, 0.02), box(2.9, 2.2, 0.23, 0, -1.1, 0.77)
pads = [box(0.9, 0.8, 0.05, x, y - 0.4, 0) for x in (-1.05, 1.05) for y in (-0.8, 0.8)]
save("osc", "array/wcam.3dshapes/Oscillator_SMD_3.2x2.5mm.step", [("body", body, BLACK), ("lid", lid, (0.75, 0.75, 0.76)), ("pads", Part.makeCompound(pads), GOLD)])
os._exit(0)
