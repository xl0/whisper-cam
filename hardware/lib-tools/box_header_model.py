# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D model of the keyed 2 x 15 SMT box header LAIL-SI-2.54-2X15P-LT (LCSC C56131774), from its drawing.
Origin: the middle, on the board; z up; the notch and pin 1's row at -y, pin 1 at -x.

    QT_QPA_PLATFORM=offscreen freecad lib-tools/box_header_model.py    (in hardware/; FreeCAD 0.21)

Not in the drawing, guessed: the floor's thickness and the pins' length inside."""
import os

import FreeCAD as App
import ImportGui
import Part
from FreeCAD import Vector as V

OUT = "tile/wcam.3dshapes/BoxHeader_2x15_P2.54mm_SMD.step"
L, W, H = 45.70, 8.70, 8.90
IN_L, IN_W, FLOOR = 43.70, 6.70, 2.0
KEY, FEET, PIN, PITCH, N = 4.50, 9.50, 0.64, 2.54, 15
RAISED = 0.15                                       # the body stands on its feet: 9.05 over all

centred = lambda x, y, z, z0, dx=0, dy=0: Part.makeBox(x, y, z, V(dx - x / 2, dy - y / 2, z0))
body = centred(L, W, H, RAISED).cut(centred(IN_L, IN_W, H, RAISED + FLOOR))
body = body.cut(centred(KEY, (W - IN_W) / 2 + 0.2, H, RAISED + 1.9, 0, -(W + IN_W) / 4))
pins = []
for i in range(N):
    x = (i - (N - 1) / 2) * PITCH
    for s in (-1, 1):
        up = centred(PIN, PIN, 8.0, RAISED + 0.3, x, s * PITCH / 2)
        length = FEET / 2 - PITCH / 2 + PIN / 2
        foot = centred(PIN, length, PIN, 0, x, s * (FEET / 2 - length / 2))
        pins.append(up.fuse(foot))
doc = App.newDocument("header")
parts = []
for name, shape, colour in (("body", body, (0.12, 0.12, 0.13)), ("pins", Part.makeCompound(pins), (0.85, 0.70, 0.30))):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.ViewObject.ShapeColor = colour
    parts.append(o)
doc.recompute()
ImportGui.export(parts, OUT)
os._exit(0)
