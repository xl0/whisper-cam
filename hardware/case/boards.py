# SPDX-License-Identifier: MIT
"""Takes a board's STEP export into the case: keeps what is big enough to collide, as board.brep beside case.py. After a board has
changed, in its folder (KiCad's 3D models: KICAD10_3DMODEL_DIR), then here:

    kicad-cli pcb export step --force --no-dnp --subst-models --user-origin 150x100mm -o ../case/out/carrier.step carrier.kicad_pcb
    freecadcmd boards.py carrier

Frame of the result: the board's own, seen on its parts side: x right, y up, z towards the viewer; the board's back is z = 0."""
import os
import sys

import Part

HERE = os.path.dirname(os.path.abspath(__file__))
name = sys.argv[-1]
solids = Part.read(f'{HERE}/out/{name}.step').Solids
big = [s for s in solids if s.Volume > 4]
Part.makeCompound(big).exportBrep(f'{HERE}/{name}.brep')
print(f'{name}: {len(big)} of {len(solids)} solids kept')
sys.exit(0)
