# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D model of the jack HanRun HR911130C, from its drawing. Origin between the two posts, on the board's surface; z up, the
opening at +y (KiCad's -y).

    QT_QPA_PLATFORM=offscreen freecad lib-tools/jack_model.py    (in hardware/; FreeCAD 0.21)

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
doc = App.newDocument("jack")
parts = []
for name, shape, colour in (("shell", shell, (0.75, 0.75, 0.76)), ("posts", Part.makeCompound(posts), (0.12, 0.12, 0.13)),
                            ("pins", Part.makeCompound(pins), (0.85, 0.70, 0.30))):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.ViewObject.ShapeColor = colour
    parts.append(o)
doc.recompute()
ImportGui.export(parts, OUT)
os._exit(0)
