# SPDX-License-Identifier: MIT
"""Run by build.py in FreeCAD: MODEL=x.FCStd RAW=x.npz freecadcmd mesh.py. Coarse triangles of every part, each face of the solid on its
own (so that its edges stay sharp), with normals smooth within the face. Small things many times over are left to the page."""
import json
import os
import sys

import FreeCAD as App
import MeshPart
import numpy as np
import Part

FINE = {'microphones': None, 'sound_holes': None, 'carrier_parts': .4, 'computer_module': .3, 'carrier_board': .5}      # mm; None: drawn by the page
doc = App.openDocument(os.environ['MODEL'])
SIEVE = dict(plate=1.3, front_plate=1.3, array_board=.5) | ({} if doc.getObject('plate') else dict(front_piece=1.3))      # have hundreds of holes up to this radius
out, parts, holes = {}, [], {}
for o in doc.Objects:
    if not hasattr(o, 'Shape') or o.Shape.isNull():
        continue
    b = o.Shape.BoundBox
    parts.append(dict(name=o.Name, paint=[round(v, 3) for v in o.Paint[:3]], far=[round(v, 1) for v in o.Far], box=[round(v, 2) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]))
    fine = FINE.get(o.Name, .12)
    if fine is None:
        continue
    points, normals, triangles, n = [], [], [], 0
    for f in o.Shape.Faces:
        e = f.BoundBox
        if o.Name == 'carrier_parts' and max(e.XLength, e.YLength, e.ZLength) < 1.3:
            continue
        if o.Name in SIEVE and f.Surface.TypeId == 'Part::GeomCylinder' and f.Surface.Radius < SIEVE[o.Name] and abs(f.Surface.Axis.y) > .99:      # not the rounding of a fold
            if o.Name != 'array_board':              # the small holes, without their walls
                holes[round(f.Surface.Center.x, 2), round(f.Surface.Center.z, 2)] = round(f.Surface.Radius, 2)
            continue
        if o.Name in SIEVE and len(f.Wires) > 100:   # a face without its 208 small holes: the page draws them as dark discs
            large = [w for w in f.Wires if not w.isSame(f.OuterWire) and max(w.BoundBox.XLength, w.BoundBox.ZLength) > 2 * SIEVE[o.Name] + .02]
            f = Part.Face(f.OuterWire).cut([Part.Face(w) for w in large]).Faces[0]
            flip = True
        else:
            flip = False
        m = MeshPart.meshFromShape(Shape=f.copy(True, False), LinearDeflection=fine, AngularDeflection=.9 if o.Name.startswith('carrier') else .45, Relative=False)
        if not m.CountFacets:
            continue
        p, t = m.Topology
        p, t = np.array([tuple(q) for q in p]), np.array(t)
        flat = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        if flip:                                     # a new face may look the other way: outwards is away from the part's middle plane
            want = -1 if p[:, 1].mean() < (b.YMin + .3 if o.Name != 'array_board' else (b.YMin + b.YMax) / 2) else 1
            if flat[:, 1].sum() * want < 0:
                t, flat = t[:, ::-1], -flat
        if f.Surface.TypeId == 'Part::GeomPlane':
            m = flat.sum(0)
            m = np.tile(m / (np.linalg.norm(m) or 1), (len(p), 1))
        else:                                        # by area
            m = np.zeros_like(p)
            for k in range(3):
                np.add.at(m, t[:, k], flat)
            m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        points.append(p); normals.append(m); triangles.append(t + n)
        n += len(p)
    out[o.Name + '/p'], out[o.Name + '/n'], out[o.Name + '/t'] = np.concatenate(points).astype('f4'), np.concatenate(normals).astype('f4'), np.concatenate(triangles).astype('i4')
    q = out[o.Name + '/p'][out[o.Name + '/t']]         # closed, and turned outwards? then it holds the solid's volume
    v = np.einsum('ij,ij->i', q[:, 0], np.cross(q[:, 1], q[:, 2])).sum() / 6
    print(o.Name, n, len(q), 'mesh / solid: %.3f' % (v / o.Shape.Volume))
np.savez_compressed(os.environ['RAW'], parts=json.dumps(parts), holes=json.dumps([[*k, r] for k, r in holes.items()]), **out)
sys.stdout.flush()
os._exit(0)
