# SPDX-License-Identifier: CERN-OHL-S-2.0
"""What case.py (pistol grip) and body.py (milled body, side grips) share: shapes, the microphones, checks, files. A part is
(name, shape, colour, grams or None: by volume). Frame: case.py."""
import math
import os

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
GREY, DARK, BLACK, GREEN, STEEL, ALU, KEY, GOLD = (.72, .73, .72), (.19, .20, .22), (.08, .08, .09), (.07, .30, .18), (.74, .75, .77), (.70, .71, .73), (.34, .36, .39), (.8, .65, .25)
MICS = [(-r[0], r[1]) for r in ([float(v) for v in l.split(',')] for l in open(f'{REPO}/docs/array-208.csv') if l[0] not in '#x')]      # from the array's middle


def rrect(w, h, r, x=0, z=0, y=0, r2=None):
    """Face in the XZ plane, middle of its lower edge at x, z; r upper, r2 lower corners."""
    r2 = r if r2 is None else r2
    a, b = x - w / 2, x + w / 2
    k = 1 - math.sqrt(.5)
    P = lambda px, pz: V(px, y, pz)
    e = [Part.makeLine(P(a + r2, z), P(b - r2, z)), Part.Arc(P(b - r2, z), P(b - r2 * k, z + r2 * k), P(b, z + r2)).toShape(),
         Part.makeLine(P(b, z + r2), P(b, z + h - r)), Part.Arc(P(b, z + h - r), P(b - r * k, z + h - r * k), P(b - r, z + h)).toShape(),
         Part.makeLine(P(b - r, z + h), P(a + r, z + h)), Part.Arc(P(a + r, z + h), P(a + r * k, z + h - r * k), P(a, z + h - r)).toShape(),
         Part.makeLine(P(a, z + h - r), P(a, z + r2)), Part.Arc(P(a, z + r2), P(a + r2 * k, z + r2 * k), P(a + r2, z)).toShape()]
    return Part.Face(Part.Wire(e))


def slab(w, h, r, y0, y1, **kw):
    return rrect(w, h, r, y=y0, **kw).extrude(V(0, y1 - y0, 0))


def box(w, d, h, x, y, z):
    """Middle of w at x; from y and z on."""
    return Part.makeBox(w, d, h, V(x - w / 2, y, z))


def rounded(s, r, which):
    return s.makeFillet(r, [e for e in s.Edges if which(e.BoundBox)])


def rrect_xy(w, d, r, y, z):
    f = rrect(w, d, r, z=-d / 2)
    f.rotate(V(0, 0, 0), V(1, 0, 0), -90)
    f.translate(V(0, y, z))
    return f


def cyl(r, y0, y1, x, z):
    return Part.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def rim(shape, y):
    """Edges that lie wholly at this depth."""
    return [e for e in shape.Edges if abs(e.BoundBox.YMin - y) < .01 and abs(e.BoundBox.YMax - y) < .01]


def oval(w, d, y, z, n=2.6):
    """A rounded cross-section of the grip."""
    pts = [V(math.copysign(abs(math.cos(t)) ** (2 / n), math.cos(t)) * w / 2, y + math.copysign(abs(math.sin(t)) ** (2 / n), math.sin(t)) * d / 2, z)
           for t in (2 * math.pi * i / 28 for i in range(28))]
    s = Part.BSplineCurve()
    s.interpolate(pts, PeriodicFlag=True)
    return Part.Wire(s.toShape())


def carrier(y, z):
    """The real carrier board, in the files' frame (X to the user's left): its back at y, its middle at z. Board, module, the rest."""
    c = Part.read(os.path.join(HERE, 'carrier.brep'))
    c.Placement = App.Placement(V(0, y, z), App.Rotation(V(1, 0, 0), 90))     # its parts side to the front
    front = y - 1.51
    module = [s for s in c.Solids if s.BoundBox.ZLength > 16 and s.BoundBox.YMax < front - 1.3 and s.BoundBox.XMin > -29 and s.BoundBox.XMax < 29]
    plain = max(c.Solids, key=lambda s: s.BoundBox.XLength)
    return [('carrier board', Part.makeCompound([plain]), GREEN, 45), ('computer module', Part.makeCompound(module), (.10, .22, .45), 20),
            ('carrier parts', Part.makeCompound([s for s in c.Solids if not s.isSame(plain) and not any(s.isSame(m) for m in module)]), DARK, 45)]


def collisions(parts, touch):
    """Prints what overlaps and is not in `touch`, pairs of names in the parts' order."""
    for i, (a, sa, *_) in enumerate(parts):
        for b, sb, *_ in parts[i + 1:]:
            if (a, b) in touch or not sa.BoundBox.intersect(sb.BoundBox):
                continue
            c = sa.common(sb)
            if c.Volume > 1:
                bb = c.BoundBox
                print(f'! {a} and {b}: {c.Volume:.0f} mm3 at x {bb.XMin:.0f}..{bb.XMax:.0f} y {bb.YMin:.0f}..{bb.YMax:.0f} z {bb.ZMin:.0f}..{bb.ZMax:.0f}')


def loose(parts, names):
    for n, s, *_ in parts:
        if n in names and (len(s.Solids) != 1 or not s.isValid()):
            print(f'! {n}: {len(s.Solids)} loose pieces, of ' + ', '.join(f'{x.Volume:.0f}' for x in s.Solids) + f' mm3; valid: {s.isValid()}')


def balance(parts, metal, tell):
    """Weight in g and centre of gravity; `metal`: names of aluminium parts, the rest without grams is printed; prints those in `tell`."""
    mass, moment = 0, V(0, 0, 0)
    for n, s, c, g in parts:
        g = g if g is not None else s.Volume / 1000 * (2.7 if n in metal else 1.05)
        m = getattr(s, 'CenterOfMass', None) or s.BoundBox.Center
        mass, moment = mass + g, moment + V(m.x, m.y, m.z) * g
        if n in tell:
            print(f'{n}: {g:.0f} g')
    return mass, moment * (1 / mass)


def files(name, parts, far):
    """NAME.FCStd and NAME.step beside the scripts."""
    doc = App.newDocument('whisper_cam')
    objs = []
    for n, s, c, g in parts:
        o = doc.addObject('Part::Feature', n.replace(' ', '_'))
        o.Label, o.Shape = n, s
        o.addProperty('App::PropertyColor', 'Paint').Paint = c      # live.py shows it
        o.addProperty('App::PropertyVector', 'Far').Far = V(*far[n])       # live.py's slider goes there
        objs.append(o)
    doc.recompute()
    doc.saveAs(os.path.join(HERE, f'{name}.FCStd'))
    Import.export(objs, os.path.join(HERE, f'{name}.step'))
    App.closeDocument(doc.Name)


def obj(path, parts, cut=None):
    """Wavefront file with a colour per part, for f3d."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(f'{path}.obj', 'w') as f, open(f'{path}.mtl', 'w') as m:
        f.write(f'mtllib {os.path.basename(path)}.mtl\n')
        base = 1
        for i, (n, s, c, g) in enumerate(parts):
            if cut:
                s = s.cut(cut)
            pts, tri = s.tessellate(.25)
            m.write(f'newmtl m{i}\nKd {c[0]} {c[1]} {c[2]}\nKs .2 .2 .2\nNs 40\n')
            f.write(f'o {n.replace(" ", "_")}\nusemtl m{i}\n' + ''.join(f'v {p.x:.3f} {p.z:.3f} {-p.y:.3f}\n' for p in pts))
            f.write(''.join(f'f {a + base} {b + base} {c_ + base}\n' for a, b, c_ in tri))
            base += len(pts)
