# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D model of the USB-C socket HRO TYPE-C-31-M-12, which KiCad has a footprint for but no model. In hardware/:

    freecadcmd lib-tools/tile_models.py

Origin as the footprint's: middle of the body, on the board; the opening at -y (KiCad's +y). Simplified: shell, tongue, four legs, a
block for the contacts' tails. Body 8.94 x 7.3 x 3.16 mm."""
import Part
from FreeCAD import Vector as V

W, D, H, T = 8.94, 7.30, 3.16, 0.3


def pill(w, h, y, depth, z):
    """A box with half-round sides, along y from `y`, its lowest line at z."""
    solid = Part.makeBox(w, depth, h, V(-w / 2, y, z))
    return solid.makeFillet(h / 2 - 0.01, [e for e in solid.Edges if abs(e.tangentAt(e.FirstParameter).y) > 0.99])


shell = pill(W, H, -D / 2, D, 0).cut(pill(W - 2 * T, H - 2 * T, -D / 2 - 0.1, D - 1.0, T))
tongue = Part.makeBox(6.7, D - 1.0, 0.7, V(-3.35, -D / 2 + 0.6, H / 2 - 0.35))
tails = Part.makeBox(6.9, 0.9, 0.3, V(-3.45, D / 2, 0))
legs = [Part.makeBox(0.25, 1.2, 1.9, V(x - 0.125, y - 0.6, -0.9)) for x in (-4.32, 4.32) for y in (3.13, -1.05)]
Part.makeCompound([shell, tongue, tails, *legs]).exportStep("tile/wcam.3dshapes/USB_C_Receptacle_HRO_TYPE-C-31-M-12.step")
