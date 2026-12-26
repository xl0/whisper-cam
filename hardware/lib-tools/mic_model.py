# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D model of the Knowles bottom-port microphones SPH0655LM4H-1 and SPH0641LU4H-1 (one body), from
the dimensions in their datasheets. Origin: the port, on the board's surface; z up, y towards the pads.

    QT_QPA_PLATFORM=offscreen freecad lib-tools/mic_model.py    (in hardware/; FreeCAD 0.21)

Simplified: a solid can, no flange, no contacts underneath."""
import os

import FreeCAD as App
import ImportGui
import Part
from FreeCAD import Vector as V

OUT = os.environ.get("MIC_OUT", "tile/wcam.3dshapes/Knowles_LGA-5_3.5x2.65mm.step")
L, W, H, T = 3.50, 2.65, 0.98, 0.307       # length, width, height, its own circuit board
CAN_L, CAN_W, CORNER, TOP = 3.282, 2.432, 0.279, 0.250
PORT, PORT_TO_EDGE = 0.325, 1.040

doc = App.newDocument("mic")
middle = L / 2 - PORT_TO_EDGE
board = Part.makeBox(W, L, T, V(-W / 2, -PORT_TO_EDGE, 0))
board = board.cut(Part.makeCylinder(PORT / 2, T))
can = Part.makeBox(CAN_W, CAN_L, H - T, V(-CAN_W / 2, middle - CAN_L / 2, T))
can = can.makeFillet(CORNER, [e for e in can.Edges if abs(e.tangentAt(e.FirstParameter).z) > 0.9])
can = can.makeFillet(TOP, [e for e in can.Edges if all(abs(v.Point.z - H) < 1e-6 for v in e.Vertexes)])
parts = []
for name, shape, colour in (("board", board, (0.10, 0.25, 0.12)), ("can", can, (0.78, 0.77, 0.74))):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.ViewObject.ShapeColor = colour
    parts.append(o)
doc.recompute()
os.makedirs(os.path.dirname(OUT), exist_ok=True)
ImportGui.export(parts, OUT)
box = Part.makeCompound([o.Shape for o in parts]).BoundBox
print("box", [round(x, 3) for x in (box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)],
      "valid", all(o.Shape.isValid() for o in parts), flush=True)
os._exit(0)
