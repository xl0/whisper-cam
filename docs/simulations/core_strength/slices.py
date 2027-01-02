"""The core of hardware/case/sandwich.py as filled and empty cells: CORE=core.brep GRID=grid.npz freecadcmd slices.py   (core_strength.py calls it)
Or another part of a whole model, on lines of its own through the depth, from the core's front: MODEL=x.FCStd PART=front_frame Y=-8,-7,0 (shield_sheet.py)"""
import os
import sys

import FreeCAD as App
import numpy as np
import Part
from FreeCAD import Vector as V
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

FINE = 4                                                   # raster, points a mm
if "MODEL" in os.environ:
    doc = App.openDocument(os.environ["MODEL"])
    s, start = doc.getObject(os.environ["PART"]).Shape, doc.getObject("core").Shape.BoundBox.YMin
else:
    s = Part.read(os.environ["CORE"])
    start = s.BoundBox.YMin
edge = [0, 1.25, 2.5, 3.5]                                  # lines of the grid, closer at the rim
x = np.array([-122 + e for e in edge] + list(range(-116, 117, 2)) + [122 - e for e in edge[::-1]], float)
z = np.array(edge + list(range(6, 159, 2)) + [164 - e for e in edge[::-1]], float)
y = np.array([0, .85, 1.7, 2.5, 3, 4, 5.5, 8, 10.5, 13, 16, 19.5, round(s.BoundBox.YMax - start, 2)])
if "Y" in os.environ:
    y = np.array([float(v) for v in os.environ["Y"].split(",")])
full = np.zeros((len(y) - 1, len(z) - 1, len(x) - 1), bool)
for k, at in enumerate((y[1:] + y[:-1]) / 2):
    im = Image.new("1", (244 * FINE, 164 * FINE), 0)
    for w in s.slice(V(0, 1, 0), start + at):
        one = Image.new("1", im.size, 0)
        ImageDraw.Draw(one).polygon([((p.x + 122) * FINE, p.z * FINE) for p in w.discretize(Deflection=.03)], fill=1)
        im = ImageChops.logical_xor(im, one)
    a = np.array(im, float)
    at_x, at_z = np.round((x + 122) * FINE).astype(int), np.round(z * FINE).astype(int)
    a = np.add.reduceat(np.add.reduceat(a, at_z[:-1], 0), at_x[:-1], 1) / np.outer(np.diff(at_z), np.diff(at_x))
    full[k] = a > .5
label, n = ndimage.label(full)                             # crumbs that hang on by an edge only go
full = label == 1 + np.argmax(np.bincount(label.ravel())[1:])
np.savez(os.environ["GRID"], x=x, y=y, z=z, full=full, volume=s.Volume)
sys.stdout.flush()
os._exit(0)
