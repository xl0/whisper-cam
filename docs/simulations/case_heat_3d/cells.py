"""The whole camera on a grid of bricks: which part fills how much of each, which air is inside, and how the outside really lies where the grid makes steps.
case_heat_3d.py calls it: MODEL=sandwich-shield.FCStd GRID=grid.npz SIZE=2.5 freecadcmd cells.py

Writes: x, y, z lines of the grid, mm; names of the parts; part [n, y, z, x] how much of a brick each fills, 0 to 255; outside [y, z, x] bricks of open air;
normal [3, y, z, x] of the outer surface near a brick (x, y, z), smoothed: a slanting face made of steps has too much area, by |nx| + |ny| + |nz|."""
import os
import sys

import FreeCAD
import numpy as np
import Part
from FreeCAD import Vector as V
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

FINE = 8                                                   # raster, points a mm
SIZE = float(os.environ.get("SIZE", 2.5))                  # largest brick, mm
LEFT_OUT = ("mesh", "sound holes", "microphones", "lens", "screws", "screen picture", "flat cable", "camera cable", "strap", "latch", "cable plugs", "tripod insert")
BOXES = ("carrier parts",)                                 # hundreds of faces: each piece as the box round it
FIRST = ("heat pad", "battery left", "battery right", "well left", "well right", "core", "array board", "foam", "module board", "chip", "carrier board", "screen", "screen electronics")
LATER = ("front piece", "plate", "door left", "door right", "back piece", "front frame", "grip iron left", "guards")


def parts():
    out = {}
    if "TILT" in os.environ:                               # for the check: a strip of 1 mm, 120 long, 40 wide, leaning
        s = Part.makeBox(120, 1, 40)
        s.rotate(V(0, 0, 0), V(0, 0, 1), float(os.environ["TILT"]))
        return {"core": [s]}
    for o in FreeCAD.openDocument(os.environ["MODEL"]).Objects:
        if not hasattr(o, "Shape") or o.Label.startswith(LEFT_OUT) and o.Label != "screen electronics" and not o.Label.startswith("lens ring"):
            continue
        s = o.Shape
        if o.Label == "computer module":
            chip, board = sorted(s.Solids, key=lambda q: q.Volume)[-2:]
            out |= {"module board": [board], "chip": [chip]}
        elif o.Label == "array chips":
            out["FPGA"] = [max(s.Solids, key=lambda q: q.BoundBox.XMin)]
        else:
            out[o.Label] = list(s.Solids)
    return out


def lines(all_, axis, low, high, size, near, extra=()):
    """Lines of the grid on one axis: on the flat faces of the parts, larger faces first, none closer than `near`; then filled up to `size` (a function)."""
    found = []
    for names, weight in ((FIRST, 1e6), (LATER, 1)):
        for n in names:
            for s in all_.get(n, []):
                for f in s.Faces:
                    b = f.BoundBox
                    lo, hi = (b.XMin, b.XMax) if axis == 0 else (b.YMin, b.YMax) if axis == 1 else (b.ZMin, b.ZMax)
                    if hi - lo < .01 and f.Area > 60:
                        found.append((-f.Area * weight, round((lo + hi) / 2, 3)))
    kept = [low, high]
    for _, at in sorted(found) + [(0, e) for e in extra]:
        if low < at < high and min(abs(at - k) for k in kept) > near:
            kept.append(at)
    kept.sort()
    out = [low]
    for a, b in zip(kept, kept[1:]):
        n = int(np.ceil((b - a) / size((a + b) / 2) - 1e-6))
        out += list(np.linspace(a, b, max(n, 1) + 1)[1:])
    return np.array(out)


P = parts()
box = [s.BoundBox for p in P.values() for s in p]
lim = [(min(getattr(b, a + "Min") for b in box), max(getattr(b, a + "Max") for b in box)) for a in "XYZ"]
F0 = P["core"][0].BoundBox.YMin if len(P) > 1 else 999
H = P["core"][0].BoundBox.ZMax
x = lines(P, 0, *lim[0], lambda v: SIZE, .35)
y = lines(P, 1, *lim[1], lambda v: (.5 if "TILT" in os.environ else min(SIZE * .2, .6)) if 0 < v < F0 else min(SIZE, 2), .15, (0,))
z = lines(P, 2, *lim[2], lambda v: SIZE * .3 if 0 < v < 7 or H - 7 < v < H else SIZE, .35)     # fine where the front is steep
shape = len(y) - 1, len(z) - 1, len(x) - 1
W, HH = int(np.ceil((x[-1] - x[0]) * FINE)) + 1, int(np.ceil((z[-1] - z[0]) * FINE)) + 1
at_x, at_z = (np.round((v - v[0]) * FINE).astype(int) for v in (x, z))
area = np.outer(np.diff(at_z), np.diff(at_x))
part = np.zeros((len(P), *shape), np.uint8)
for p, (name, solids) in enumerate(P.items()):
    for k in range(shape[0]):
        levels = [(y[k] + y[k + 1]) / 2] if y[k + 1] - y[k] < .45 else [y[k] + q * (y[k + 1] - y[k]) for q in (.25, .75)]
        for at in levels:
            im = None
            for s in solids:
                b = s.BoundBox
                if not b.YMin < at < b.YMax:
                    continue
                if name in BOXES:
                    loops = [[(b.XMin, b.ZMin), (b.XMax, b.ZMin), (b.XMax, b.ZMax), (b.XMin, b.ZMax)]]
                else:
                    loops = [[(q.x, q.z) for q in w.discretize(Deflection=.05)] for w in s.slice(V(0, 1, 0), at)]
                whole = Image.new("1", (W, HH), 0)
                for w in loops:
                    one = Image.new("1", (W, HH), 0)
                    if len(w) > 2:
                        ImageDraw.Draw(one).polygon([((a - x[0]) * FINE - .5, (c - z[0]) * FINE - .5) for a, c in w], fill=1)
                    whole = ImageChops.logical_xor(whole, one)
                im = whole if im is None else ImageChops.logical_or(im, whole)
            if im is not None:
                a = np.add.reduceat(np.add.reduceat(np.array(im, np.int32)[:at_z[-1], :at_x[-1]], at_z[:-1], 0), at_x[:-1], 1) / area
                part[p, k] += np.round(a * 255 / len(levels) - 1e-6).astype(np.uint8)
    v = np.einsum("yzx,y,z,x", part[p] / 255., np.diff(y), np.diff(z), np.diff(x))
    print(f"CELLS {name:24} {sum(s.Volume for s in solids) / 1000:8.2f} cm3, in bricks {v / 1000:8.2f}", flush=True)

# ---- open air: what a ball of BALL mm radius reaches from outside (smaller openings count as closed). On an even raster with a margin
MARGIN, STEP, BALL = 8, .5, 3.6
mid = [(v[1:] + v[:-1]) / 2 for v in (y, z, x)]
even = [np.arange(v[0] - MARGIN + STEP / 2, v[-1] + MARGIN, STEP) for v in (y, z, x)]
solid = part.astype(int).sum(0) > 127
find = [np.clip(np.searchsorted(v, e) - 1, 0, len(v) - 2) for v, e in zip((y, z, x), even)]
inside = [(e > v[0]) & (e < v[-1]) for v, e in zip((y, z, x), even)]
s = solid[np.ix_(*find)] & inside[0][:, None, None] & inside[1][None, :, None] & inside[2][None, None, :]
free = ndimage.distance_transform_edt(~s, sampling=STEP) > BALL           # where the ball's middle can be
label, _ = ndimage.label(free)
reach = ndimage.distance_transform_edt(label != label[0, 0, 0], sampling=STEP) <= BALL + .9 * STEP      # up to the surface, in spite of the raster
much = np.minimum(part.astype(int).sum(0), 255)[np.ix_(*find)] / np.float32(255) * s
smooth = ndimage.gaussian_filter(np.where(reach, much, 1).astype(np.float32), 1.5 / STEP)
n = np.stack([-g for g in np.gradient(smooth)])            # y, z, x; points outwards
n /= np.maximum(np.linalg.norm(n, axis=0), 1e-9)
back = [np.clip(((m - e[0]) / STEP).round().astype(int), 0, len(e) - 1) for m, e in zip(mid, even)]
outside = reach[np.ix_(*back)] & ~solid
normal = n[(slice(None), *np.ix_(*back))][[2, 0, 1]].astype(np.float32)
np.savez_compressed(os.environ["GRID"], x=x, y=y, z=z, names=np.array(list(P)), part=part, outside=outside, normal=normal)
print(f"CELLS grid {shape[2]} x {shape[1]} x {shape[0]}, {int((~outside).sum())} bricks")
sys.stdout.flush()
os._exit(0)
