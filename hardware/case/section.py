# SPDX-License-Identifier: MIT
"""Sections of the milled body with measures: body.FCStd -> OUT.  OUT=body-section.png freecadcmd section.py
Left: through the middle, seen from the user's left. Right: seen from above, through the hands and through the batteries."""
import os
import sys

import FreeCAD as App
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
OUT = os.environ.get('OUT', os.path.join(HERE, 'out/body-section.png'))
doc = App.openDocument(os.path.join(HERE, 'body.FCStd'))
INK, FAINT = '#22262e', '#8a919d'
plt.rcParams.update({'font.size': 9, 'font.family': 'DejaVu Sans', 'text.color': INK})
fig = plt.figure(figsize=(15, 8.4), dpi=130)
left = fig.add_axes([.01, .02, .40, .92])
hands, cells = fig.add_axes([.43, .50, .56, .42]), fig.add_axes([.43, .03, .56, .42])


def section(ax, normal, at, place):
    """place: a point of the model to the picture's x, y."""
    for o in doc.Objects:
        wires = o.Shape.slice(App.Vector(*normal), at)
        verts, codes = [], []
        for w in wires:
            p = [place(q) for q in w.discretize(Deflection=.05)]
            if len(p) > 2:
                verts += p + [p[0]]
                codes += [Path.MOVETO] + [Path.LINETO] * (len(p) - 1) + [Path.CLOSEPOLY]
        if verts:
            metal = o.Name in ('front_half', 'back_half')
            ax.add_patch(PathPatch(Path(verts, codes), fc=tuple(o.Paint[:3]) if not metal else '#aeb4bd', ec=INK, lw=.35, hatch='////' if metal else None, zorder=2 if metal else 3))
    ax.set_aspect('equal')
    ax.axis('off')


def measure(ax, a, b, text, off=(0, 0), **kw):
    ax.annotate('', a, b, arrowprops=dict(arrowstyle='<->', color=INK, lw=.8, shrinkA=0, shrinkB=0))
    ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, ha=kw.get('ha', 'center'), va=kw.get('va', 'center'), bbox=dict(fc='white', ec='none', pad=1), zorder=9)


def name(ax, at, to, text, ha='left'):
    ax.annotate(text, at, to, ha=ha, va='center', arrowprops=dict(arrowstyle='-', color=FAINT, lw=.7, shrinkA=2, shrinkB=0), zorder=9)


section(left, (1, 0, 0), .3, lambda p: (p.y, p.z))
left.set_xlim(-62, 112)
left.set_ylim(-14, 192)
left.set_title('Through the middle (front on the left)', fontsize=11)
measure(left, (0, 186), (49, 186), '49')
measure(left, (-10, 0), (-10, 180), '180')
measure(left, (0, -9), (24, -9), '24')
measure(left, (26, -9), (49, -9), '23')
for y, z, tz, text in ((.4, 150, 160, 'perforated plate 0.5'), (1.5, 142, 149, 'array board 1.0'), (24.6, 118, 128, 'camera'), (3, 19.5, 30, 'FPGA')):
    name(left, (y, z), (-18, tz), text, 'right')
for y, z, tz, text in ((48.3, 160, 168, '8 in screen'), (32.5, 158, 158, 'carrier board 1.6'), (29.5, 151, 148, 'computer module'), (26.4, 145.5, 138, '1 mm pad on the raised spot'), (25, 128, 128, 'floor 2.0, y 24 to 26'),
                       (38, 100, 112, "screen's electronics"), (47.9, 25, 32, 'back half, walls 2.0'), (34, 3, 10, 'tripod block 1/4-20')):
    name(left, (y, z), (60, tz), text)
section(hands, (0, 0, 1), 125, lambda p: (-p.x, -p.y))
hands.set_title('From above, at the hands (z 125; the user is below)', fontsize=11)
section(cells, (0, 0, 1), 40, lambda p: (-p.x, -p.y))
cells.set_title('From above, at the batteries (z 40)', fontsize=11)
for ax in (hands, cells):
    ax.set_xlim(-152, 152)
    ax.set_ylim(-78, 20)
measure(hands, (-134.5, -65), (134.5, -65), '269')
measure(hands, (-76, 8), (76, 8), '152')
measure(hands, (76, -5), (100, -5), '24')
measure(hands, (100, 4), (134, 4), '34')
measure(hands, (142, -9), (142, -47), '38', (4, 0))
measure(cells, (-116, -65), (116, -65), '232')
measure(cells, (78.8, 8), (117.2, 8), 'NP-F550, 38.4')
measure(cells, (128, 0), (128, -49), '49', (4, 0))
fig.savefig(OUT, facecolor='white')
sys.stdout.flush()
os._exit(0)
