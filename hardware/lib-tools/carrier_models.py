# SPDX-License-Identifier: CERN-OHL-S-2.0
"""3D models of the carrier's parts that KiCad has none of: simple blocks of true size, from the makers' drawings.
Origin and axes as in the footprint (`carrier_lib.py`): below, y is given as in KiCad (down), and turned here.

    QT_QPA_PLATFORM=offscreen freecad lib-tools/carrier_models.py    (in hardware/; FreeCAD 0.21)"""
import os

import FreeCAD as App
import ImportGui
import Part
from FreeCAD import Vector as V

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../carrier/wcam.3dshapes")
BLACK, GOLD, METAL, BEIGE, GREEN = (0.12, 0.12, 0.13), (0.85, 0.70, 0.30), (0.75, 0.75, 0.76), (0.85, 0.80, 0.65), (0.05, 0.35, 0.15)


def box(x1, y1, x2, y2, z1, z2):
    """Corners as in the footprint (y down), heights above the board."""
    return Part.makeBox(x2 - x1, y2 - y1, z2 - z1, V(x1, -y2, z1))


def cyl(x, y, d, z1, z2):
    return Part.makeCylinder(d / 2, z2 - z1, V(x, -y, z1))


def save(name, *shapes):
    doc = App.newDocument(name.replace("-", "_").replace(".", "_"))
    parts = []
    for i, (shape, colour) in enumerate(shapes):
        o = doc.addObject("Part::Feature", f"s{i}")
        o.Shape = shape
        o.ViewObject.ShapeColor = colour
        parts.append(o)
    doc.recompute()
    ImportGui.export(parts, f"{OUT}/{name}.step")


def many(boxes):
    return Part.makeCompound(boxes)


# Hirose DF40C-100DS: 22.6 x 3.38 x 1.45; XA and XB stand, XJ lies
ys = [-9.8 + 0.4 * i for i in range(50)]
body = box(-1.69, -11.3, 1.69, 11.3, 0, 1.45).cut(box(-0.8, -10.4, 0.8, 10.4, 0.45, 1.5))
save("DF40C-100DS_V", (body, BEIGE), (many([box(s * 1.89 - 0.35, y - 0.06, s * 1.89 + 0.35, y + 0.06, 0, 0.15) for s in (-1, 1) for y in ys]), GOLD))
body = box(-11.3, -1.69, 11.3, 1.69, 0, 1.45).cut(box(-10.4, -0.8, 10.4, 0.8, 0.45, 1.5))
save("DF40C-100DS_H", (body, BEIGE), (many([box(y - 0.06, s * 1.89 - 0.35, y + 0.06, s * 1.89 + 0.35, 0, 0.15) for s in (-1, 1) for y in ys]), GOLD))
# the module: its board (1.41 thick) at the connectors' 1.5 mm, the chip's top 1.66 above it (Radxa's STEP); origin the chip's middle
pcb = box(-16.51, -22.34, 24.49, 33.66, 1.5, 2.91)
for x in (-12.5, 20.5):
    for y in (-18.3, 29.65):
        pcb = pcb.cut(cyl(x, y, 2.6, 1.4, 3.0))
save("CM5_module_board", (pcb, GREEN), (box(-8.5, -8.5, 8.5, 8.5, 2.91, 4.57), BLACK))
# TI RPW0010A, 2 x 2 x 1; RHL0014A, 3.5 x 3.5 x 1
save("TI_RPW0010A", (box(-1, -1, 1, 1, 0.02, 1.0), BLACK), (cyl(-0.6, -0.6, 0.3, 1.0, 1.01), METAL))
save("TI_RHL0014A", (box(-1.75, -1.75, 1.75, 1.75, 0.02, 1.0), BLACK), (cyl(-1.1, -1.1, 0.4, 1.0, 1.01), METAL))
# XUNPU HDMI-001S: shell 14.95 wide, 6.2 high, mouth at +y
shell = box(-7.48, 0.5, 7.48, 11.1, 0, 6.17).cut(box(-7.0, 3.0, 7.0, 11.2, 0.8, 5.35))
legs = many([box(s * 7.25 - 0.25, y - h, s * 7.25 + 0.25, y + h, -1.66, 0.1) for s in (-1, 1) for y, h in ((0.76, 1.2), (6.72, 0.7))])
save("HDMI_A_XUNPU_HDMI-001S", (shell, METAL), (box(-5, 3.0, 5, 10.0, 2.6, 3.6), BLACK), (legs, METAL),
     (many([box(4.5 - 0.5 * i - 0.1, -0.9, 4.5 - 0.5 * i + 0.1, 0.6, 0, 0.2) for i in range(19)]), GOLD))
# Lotes APCI0085 M.2 E socket: 22 x 7.15 x 3.0, the card goes in from +y
body = box(-11, -3.5, 11, 2.6, 0, 3.0).cut(box(-10.1, -0.8, 10.1, 2.7, 1.45, 2.35))
save("M.2_E_Lotes_APCI0085", (body, BLACK), (cyl(-10, 1.5, 0.95, -0.65, 0.01), BLACK), (cyl(10, 1.5, 1.45, -0.65, 0.01), BLACK))
# Sinhoo SMTSO2515: 5.56 across, 1.5 above the board, 1.53 in the hole
nut = cyl(0, 0, 5.56, 0, 1.5).fuse(cyl(0, 0, 4.09, -1.5, 0.01)).cut(cyl(0, 0, 2.3, -2, 3))
save("SMT_Nut_M2.5x1.5", (nut, METAL))
# Q&J CR1220-2: 14.8 across, 4.0 high
holder = cyl(0, 0, 14.8, 0, 4.0).cut(cyl(0, 0, 12.9, 1.0, 4.1))
save("CR1220_QJ_CR1220-2", (holder, BLACK), (many([box(5.0, -1.15, 9.9, 1.15, 0, 0.2), box(-10.1, -1.15, -5.0, 1.15, 0, 0.2)]), GOLD))
# HRO TF-01A: shell 14.8 x 14.5 x 1.9, card from +y
shell = box(-5.2, 0.35, 9.6, 14.8, 0, 1.85).cut(box(-4.2, 2.0, 7.2, 15.0, 0.45, 1.45))
save("microSD_HRO_TF-01A", (shell, METAL), (many([box(4.4 - 1.1 * i - 0.2, -0.5, 4.4 - 1.1 * i + 0.2, 0.5, 0, 0.2) for i in range(9)]), GOLD))
# Keystone 5015 test loop
loop = box(-1.7, -0.5, -1.0, 0.5, 0, 0.25).fuse(box(1.0, -0.5, 1.7, 0.5, 0, 0.25))
loop = loop.fuse(box(-1.3, -0.5, -0.8, 0.5, 0, 1.8)).fuse(box(0.8, -0.5, 1.3, 0.5, 0, 1.8)).fuse(box(-1.3, -0.5, 1.3, 0.5, 1.3, 1.8))
save("Keystone_5015", (loop, METAL))
# XKB X1270WVS-2x05B (as the array's): 5.5 x 12.65 x 5.6, pins along y
body = box(-2.75, -6.325, 2.75, 6.325, 0, 5.6).cut(box(-2.1, -5.7, 2.1, 5.7, 1.2, 6.2)).cut(box(-3.5, -1.1, -1.5, 1.1, 1.2, 6.2))
pins = [box(x - 0.2, 1.27 * i - 0.2, x + 0.2, 1.27 * i + 0.2, 0.2, 4.6).fuse(box(x - (2.6 if x < 0 else 0), 1.27 * i - 0.2,
        x + (2.6 if x > 0 else 0), 1.27 * i + 0.2, 0, 0.2)) for x in (-0.635, 0.635) for i in range(-2, 3)]
save("BoxHeader_2x05_P1.27mm_SMD", (body, BLACK), (many(pins), GOLD))
# STM32's UFQFPN28, 4 x 4 x 0.55, and the tact switch XKB TS-1187A, 5.1 x 5.1 x 1.5: KiCad ships neither
save("QFN-28_4x4x0.55", (box(-2, -2, 2, 2, 0.02, 0.57), BLACK), (cyl(-1.3, -1.3, 0.4, 0.57, 0.58), METAL))
cap = box(-2.55, -2.55, 2.55, 2.55, 0, 1.2)
leads = [box(x - 0.5, y - 0.25, x + 0.5, y + 0.25, 0, 0.3) for x in (-3.0, 3.0) for y in (-1.85, 1.85)]
save("SW_XKB_TS-1187A", (cap, METAL), (cyl(0, 0, 3.0, 1.2, 1.5), BLACK), (many(leads), GOLD))
# CND-tek G2406S: body 15.1 x 7.1, top at 4.0 (4.38 at most), 24 bent leads 10.0 over all
body = box(-7.55, -3.55, 7.55, 3.55, 0.25, 4.0)
leads = [box(-5.5 + i - 0.2, s * 4.0 - 0.5 if s > 0 else -5.0, -5.5 + i + 0.2, 5.0 if s > 0 else s * 4.0 + 0.5, 0, 0.3)
         .fuse(box(-5.5 + i - 0.2, 3.5 if s > 0 else -3.8, -5.5 + i + 0.2, 3.8 if s > 0 else -3.5, 0, 1.4))
         .fuse(box(-5.5 + i - 0.2, 3.55 if s > 0 else -4.0, -5.5 + i + 0.2, 4.0 if s > 0 else -3.55, 1.1, 1.4))
         for i in range(12) for s in (-1, 1)]
save("Transformer_CND_G2406S", (body, BLACK), (many(leads), GOLD), (cyl(-6.6, 2.6, 0.8, 4.0, 4.01), METAL))
# Hirose FH34SRJ-22S-0.5SH: 13 x 3.8 x 1.0, mouth at +y
body = box(-6.5, -0.4, 6.5, 3.03, 0, 1.0).cut(box(-5.8, 0.9, 5.8, 3.1, 0.3, 0.75))
save("FFC_22P_0.5mm_FH34SRJ", (body, BEIGE), (box(-6.4, -0.77, 6.4, 0.7, 0.55, 1.0), BLACK),
     (many([box(-5.4 + 0.5 * i, -0.3, -5.1 + 0.5 * i, 0.1, 0, 0.2) for i in range(22)]), GOLD))
os._exit(0)
