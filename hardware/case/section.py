# SPDX-License-Identifier: MIT
"""Sections with measures: body.FCStd -> OUT.  OUT=body-section.png freecadcmd section.py
Left: through the middle, seen from the user's left. Right: seen from above, through the hands and through the batteries.
MODEL=out/sandwich-bevel (or another style) freecadcmd section.py: the three layers; there also a cut through one battery.
MODEL=shapes: all styles side by side, cut through the hands."""
import os
import sys

import FreeCAD as App
import Part
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path

HERE = os.path.dirname(os.path.abspath(__file__ if '__file__' in globals() else sys.argv[-1]))
MODEL = os.environ.get('MODEL', 'body')
OUT = os.environ.get('OUT', os.path.join(HERE, f'out/{os.path.basename(MODEL)}-section.png'))
SHAPES = ('bevel', 'armour', 'exo', 'shield')
doc = App.openDocument(os.path.join(HERE, f'{MODEL}.FCStd')) if MODEL != 'shapes' else None
INK, FAINT = '#22262e', '#8a919d'
plt.rcParams.update({'font.size': 9, 'font.family': 'DejaVu Sans', 'text.color': INK})


def section(ax, normal, at, place):
    """place: a point of the model to the picture's x, y."""
    for o in doc.Objects:
        if o.Name in ('sound_holes', 'bright_edge', 'screen_picture'):
            continue
        wires = o.Shape.slice(App.Vector(*normal), at)
        verts, codes = [], []
        for w in wires:
            p = [place(q) for q in w.discretize(Deflection=.05)]
            if len(p) > 2:
                verts += p + [p[0]]
                codes += [Path.MOVETO] + [Path.LINETO] * (len(p) - 1) + [Path.CLOSEPOLY]
        if verts:
            metal = o.Name in ('front_half', 'back_half', 'core', 'tripod_block')
            ax.add_patch(PathPatch(Path(verts, codes), fc=tuple(o.Paint[:3]) if not metal else '#aeb4bd', ec=INK, lw=.35, hatch='////' if metal else None, zorder=2 if metal else 3))
    ax.set_aspect('equal')
    ax.axis('off')


def measure(ax, a, b, text, off=(0, 0), **kw):
    ax.annotate('', a, b, arrowprops=dict(arrowstyle='<->', color=INK, lw=.8, shrinkA=0, shrinkB=0))
    ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, ha=kw.get('ha', 'center'), va=kw.get('va', 'center'), bbox=dict(fc='white', ec='none', pad=1), zorder=9)


def name(ax, at, to, text, ha='left'):
    ax.annotate(text, at, to, ha=ha, va='center', arrowprops=dict(arrowstyle='-', color=FAINT, lw=.7, shrinkA=2, shrinkB=0), zorder=9)


def layers():
    """The three layers of sandwich.py."""
    fig = plt.figure(figsize=(17, 9.6), dpi=130)
    middle, cell = fig.add_axes([.005, .02, .30, .92]), fig.add_axes([.305, .02, .22, .92])
    hands, cells = fig.add_axes([.54, .52, .455, .42]), fig.add_axes([.54, .03, .455, .42])
    back, core = (doc.getObject(n).Shape.BoundBox for n in ('back_piece', 'core'))
    high = core.ZMax
    top = max(o.Shape.BoundBox.ZMax for o in doc.Objects)
    for ax, x, text in ((middle, .3, 'Through the middle (front on the left)'), (cell, 70, 'Through a battery')):
        section(ax, (1, 0, 0), x, lambda p: (p.y, p.z))
        ax.set_ylim(-16, top + 12)
        ax.set_title(text, fontsize=11)
    middle.set_xlim(-58, 92)
    cell.set_xlim(-22, 66)
    measure(middle, (0, -8), (43, -8), '43')
    measure(middle, (-50, 0), (-50, high), f'{high:.0f}')
    measure(cell, (0, -8), (14, -8), '14')
    measure(cell, (15.5, -8), (36.8, -8), '21.3')
    c = (back.ZMax + back.ZMin) / 2
    for y, z, tz, text in ((.3, c + 52, c + 60, 'plate .5, mesh'), (1.5, c + 42, c + 48, 'microphone board'), (10, c + 30, c + 36, 'foam'), (2, c, c, 'camera'), (12.7, c - 15, c - 15, 'its cable')):
        name(middle, (y, z), (-12, tz), text, 'right')
    for y, z, tz, text in ((42.5, c + 50, c + 60, '8 in screen'), (22, c + 34, c + 33, 'carrier'), (19.8, c + 28, c + 22, 'computer module'), (17, c + 40, c + 72, 'pad, 1 mm, on the core'),
                           (24.5, c + 2, c + 8, 'camera cable, up to the plug'), (33, c - 4, c - 6, "screen's electronics"), (15.2, c - 27, c - 29, 'slot in the core'), (30, 20, 20, 'tripod block 1/4-20')):
        name(middle, (y, z), (50, tz), text)
    section(hands, (0, 0, 1), 100, lambda p: (-p.x, -p.y))
    hands.set_title('From above, at the hands (z 100; the user is below)', fontsize=11)
    section(cells, (0, 0, 1), 24, lambda p: (-p.x, -p.y))
    cells.set_title('From above, at the batteries (z 24)', fontsize=11)
    for ax in (hands, cells):
        ax.set_xlim(-158, 158)
        ax.set_ylim(-62, 18)
    nose = max(v.Point.x for v in doc.getObject('front_piece').Shape.Vertexes)
    if nose < 110:
        measure(hands, (nose, -4), (122, -4), f'{122 - nose:.0f}')
        measure(hands, (-nose, 8), (nose, 8), f'{2 * nose:.0f}')
    measure(hands, (-122, -53), (122, -53), '244')
    measure(cells, (33.5, 8), (104.3, 8), 'NP-F550, 70.8')
    measure(cells, (-33.5, 8), (33.5, 8), '67 between')
    cells.annotate('', (150, -26), (124, -26), arrowprops=dict(arrowstyle='->', color='#d9601a', lw=2))
    cells.text(137, -20, 'out', color='#d9601a', ha='center')
    fig.savefig(OUT, facecolor='white')
    sys.stdout.flush()
    os._exit(0)


def shapes():
    """The styles of sandwich.py through the hands, seen from above, the front above."""
    from matplotlib.patches import Circle
    AT = 94                                              # through a key, a rib, a bar
    fig, axes = plt.subplots(2, 2, figsize=(17, 6.6), dpi=130)
    for ax, n in zip(axes.flat, SHAPES):
        d = App.openDocument(os.path.join(HERE, f'out/sandwich-{n}.FCStd'))
        metal = '#9aa3ae'
        sides = [(f'{k}_{s}', INK, c) for k, c in (('grip_iron', metal), ('grip', '#3a3c40'), ('strap_pad', '#3a3c40')) for s in ('left', 'right')] + [('guards', INK, '#3a3c40'), ('side_bars', INK, metal), ('keys', INK, '#c9ccd1')]
        for name, colour, fill in ((('front_piece', INK, metal if n == 'shield' else '#dfe2e6'), ('back_piece', INK, '#dfe2e6'), ('core', INK, '#9aa3ae'), ('array_board', '#1f7a4d', 'none'), ('carrier_board', '#1f7a4d', 'none'),
                                   ('screen', FAINT, 'none'), ('screen_electronics', FAINT, 'none'), ('strap_left', FAINT, 'none'), ('strap_right', FAINT, 'none'), *sides)):
            if not d.getObject(name):
                continue
            loops = [[(-q.x, -q.y) for q in w.discretize(Deflection=.05)] for w in d.getObject(name).Shape.slice(App.Vector(0, 0, 1), AT)]
            if not loops:
                continue
            codes = [c for p in loops for c in [Path.MOVETO] + [Path.LINETO] * (len(p) - 1)]
            ax.add_patch(PathPatch(Path([q for p in loops for q in p], codes), fc=fill, ec=colour, lw=.7))
        whole = [d.getObject(k).Shape for k in ('front_piece', 'back_piece', 'core', 'keys', 'guards', 'grip_left', 'grip_iron_left', 'grip_right', 'grip_iron_right') if d.getObject(k)]
        def at(x):
            b = App.BoundBox()
            for s in whole:
                c = Part.makeLine(App.Vector(x, -5, AT), App.Vector(x, 60, AT)).common(s)
                if c.Length:
                    b.add(c.BoundBox)
            return b.YMin, b.YMax
        for s in (-1, 1):
            y = at(100)[0]
            for rad, style in ((8, '-'), (10.5, ':')):
                ax.add_patch(Circle((s * 100, -y + rad), rad, fc='none', ec='#d9601a', lw=1, ls=style))
        for x, side in ((118, 1), (100, -1)):
            a, b = at(x)
            ax.annotate('', (side * x, -a), (side * x, -b), arrowprops=dict(arrowstyle='<->', color=INK, lw=.8, shrinkA=0, shrinkB=0), zorder=8)
            ax.text(side * x, -(a + b) / 2, f'{b - a:.0f}', ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1), zorder=9)
        ax.axhline(0, color='#d9601a', lw=.6, ls='--', zorder=0)
        ax.set_title(n, fontsize=12, loc='left')
        ax.set_xlim(-172, 172)
        ax.set_ylim(-52, 24)
        ax.set_aspect('equal')
        ax.axis('off')
        App.closeDocument(d.Name)
    fig.text(.5, .015, 'Cut at the hands (z 94), seen from above, front above, mm. Dashed line: the microphones\' plane. Circles: a finger of 16 mm, dotted with glove, at 100 mm from the middle. Grey: aluminium. Black: rubber.', ha='center')
    fig.subplots_adjust(left=.01, right=.99, top=.96, bottom=.04, wspace=.02, hspace=.12)
    fig.savefig(OUT, facecolor='white')
    sys.stdout.flush()
    os._exit(0)


if MODEL == 'shapes':
    shapes()
if MODEL != 'body':
    layers()
fig = plt.figure(figsize=(15, 8.4), dpi=130)
left = fig.add_axes([.01, .02, .40, .92])
hands, cells = fig.add_axes([.43, .50, .56, .42]), fig.add_axes([.43, .03, .56, .42])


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
