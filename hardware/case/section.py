# SPDX-License-Identifier: MIT
"""Sections with measures: body.FCStd -> OUT.  OUT=body-section.png freecadcmd section.py
Left: through the middle, seen from the user's left. Right: seen from above, through the hands and through the batteries.
MODEL=out/sandwich-bevel (or another style) freecadcmd section.py: the three layers; there also a cut through one battery.
With DOOR=1 a battery door close by. MODEL=shapes: all styles side by side, cut through the hands. SHAPES="before=OLD.FCStd,after=NEW.FCStd" with it: other files, also cut through the batteries."""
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
SHAPES = [(n, f'out/sandwich-{n}.FCStd') for n in ('bevel', 'armour', 'exo', 'shield')]
if 'SHAPES' in os.environ:
    SHAPES = [tuple(x.split('=')) for x in os.environ['SHAPES'].split(',')]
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
            metal = o.Name in ('front_half', 'back_half', 'core', 'tripod_insert')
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
    box = lambda n: doc.getObject(n).Shape.optimalBoundingBox(False)
    core, board, carrier, glass = box('core'), box('array_board'), box('carrier_board'), box('screen')
    deep = glass.YMax + .2
    top = max(o.Shape.BoundBox.ZMax for o in doc.Objects)
    for ax, x, text in ((middle, .3, 'Through the middle (front on the left)'), (cell, 70, 'Through a battery')):
        section(ax, (1, 0, 0), x, lambda p: (p.y, p.z))
        ax.set_ylim(-16, top + 12)
        ax.set_title(text, fontsize=11)
    middle.set_xlim(-68, 92)
    cell.set_xlim(-22, 66)
    measure(middle, (0, -8), (deep, -8), f'{deep:.1f}')
    measure(middle, (-60, 0), (-60, core.ZMax), f'{core.ZMax:.0f}')
    measure(cell, (0, -8), (core.YMin, -8), f'{core.YMin:.1f}', (0, -5))
    b = box('battery_left')
    measure(cell, (b.YMin, -8), (b.YMax, -8), f'{b.YLength:.1f}')
    for y, z, tz, text in ((.3, 150, 158, 'front plate'), (board.YMax - .5, 140, 146, 'microphone board'), (core.YMin - 1.5, 120, 128, 'foam, 3 mm'), (core.YMin - 2, 82, 82, 'camera, from behind'), (core.YMin + 1, 66, 62, 'core')):
        name(middle, (y, z), (-12, tz), text, 'right')
    for y, z, tz, text in ((glass.YMax - .5, 145, 156, '8 in screen'), (carrier.YMax - .8, 138, 140, 'carrier'), (carrier.YMin - 1.5, 125, 126, 'computer module'), (box('heat_pad').YMin + .5, 118, 112, 'pad, 1 mm'),
                           (core.YMin + 4, 102, 98, 'raised, to the rims'), (glass.YMax - 8, 90, 84, "screen's electronics"), (core.YMin + 9.5, 8, 20, 'steel insert, 1/4-20')):
        name(middle, (y, z), (50, tz), text)
    section(hands, (0, 0, 1), 94, lambda p: (-p.x, -p.y))
    hands.set_title('From above, at the hands (z 94; the user is below)', fontsize=11)
    section(cells, (0, 0, 1), 24, lambda p: (-p.x, -p.y))
    cells.set_title('From above, at the batteries in their wells (z 24)', fontsize=11)
    for ax in (hands, cells):
        ax.set_xlim(-172, 172)
        ax.set_ylim(-62, 18)
    measure(hands, (-122, -50), (122, -50), '244')
    measure(cells, (33.5, 8), (104.3, 8), 'NP-F550, 70.8')
    fig.savefig(OUT, facecolor='white')
    sys.stdout.flush()
    os._exit(0)


def door():
    """How a battery door hooks into the core: cut from above, and seen from behind."""
    fig, (above, wedge, behind) = plt.subplots(1, 3, figsize=(21, 6.4), dpi=130)
    metal, plastic, black = '#9aa3ae', '#dfe2e6', '#3a3c40'
    paint = dict(front_piece=metal if 'shield' in MODEL else plastic, front_frame='#b9c0c8', core=metal, back_piece=plastic, array_board='#1f7a4d', guards=black, door_guard_left=black, door_left='#8fb6e8', latch_left='#ed5408', door_wedge_left='#ffffff', well_left='#f2b58c', well_seal_left='#22262e',
                 battery_left='#f3e3b0', screws='#f4f5f7')
    start = doc.getObject('core').Shape.BoundBox.YMin
    for ax, normal, at, place in ((above, (0, 0, 1), 27.03, lambda q: (q.x, -q.y)), (wedge, (0, 1, 0), start + 10.03, lambda q: (q.x, q.z)), (behind, (0, 1, 0), start + 19.03, lambda q: (q.x, q.z))):
        for n, fill in paint.items():
            for solid in doc.getObject(n).Shape.Solids if doc.getObject(n) else ():
                b = solid.BoundBox
                if not (b.ZMin < at < b.ZMax if normal[2] else b.YMin < at < b.YMax):
                    continue
                loops = [[place(q) for q in w.discretize(Deflection=.03)] for w in solid.slice(App.Vector(*normal), at)]
                if loops:
                    ax.add_patch(PathPatch(Path([q for p in loops for q in p], [c for p in loops for c in [Path.MOVETO] + [Path.LINETO] * (len(p) - 1)]), fc=fill, ec=INK, lw=.7))
        ax.set_aspect('equal')
        ax.axis('off')
    above.set_xlim(78, 146); above.set_ylim(-46, 8)
    for ax in (wedge, behind):
        ax.set_xlim(78, 146); ax.set_ylim(-8, 62)
    wedge.set_title('Upright, 10 mm behind the front of the core', fontsize=12)
    above.set_title('From above, through the battery (z 27), front above', fontsize=12)
    behind.set_title('Upright, 19 mm behind the front of the core', fontsize=12)
    for ax, p, t, text in ((above, (117, -start - 1.2), (132, 3), 'strip of the core'), (above, (110, -start - 1.6), (132, -1.5), 'nose of the door, inside it'), (above, (126.5, -start - 12), (132, -start - 12), 'latch: pulls the wedge'), (above, (98, -start - 12), (98, -start - 31), 'battery'),
                           (above, (104.6, -start - 24), (112, -start - 33), 'seal'), *([(wedge, (110, 8.6), (124, 2), 'wedge: lifts the door\nagainst the core above')] if doc.getObject('door_wedge_left') else []), (behind, (109.5, 7.5), (124, 3), 'toe of the door, in a groove\nof the solid corner'), (behind, (95, 3), (85, -5), 'bottom rim, 6.5 mm'), (behind, (118, 40), (132, 50), 'door'), (behind, (102, 40), (85, 58), 'well')):
        name(ax, p, t, text)
    fig.tight_layout()
    fig.savefig(OUT, facecolor='white')
    sys.stdout.flush()
    os._exit(0)


def shapes():
    """The styles of sandwich.py through the hands, seen from above, the front above; files given by SHAPES through the batteries too."""
    from matplotlib.patches import Circle
    cuts = (94, 24) if 'SHAPES' in os.environ else (94,)      # 94: through a key, a rib, a bar
    fig, axes = plt.subplots(2, max(2, len(SHAPES) * len(cuts) // 2), figsize=(17, 6.6), dpi=130)
    black, metal, plastic = '#3a3c40', '#9aa3ae', '#dfe2e6'
    both = lambda k, c: [(f'{k}_{s}', INK, c) for s in ('left', 'right')]
    for i, (n, file) in enumerate(SHAPES):
        d = App.openDocument(os.path.join(HERE, file))
        for row, z in enumerate(cuts):
            ax = axes[row][i] if len(cuts) > 1 else axes.flat[i]
            for name, colour, fill in ((('front_piece', INK, metal if 'shield' in file else plastic), ('front_frame', INK, plastic), ('back_piece', INK, plastic), ('core', INK, metal), ('array_board', '#1f7a4d', 'none'), ('carrier_board', '#1f7a4d', 'none'),
                                        ('screen', FAINT, 'none'), ('screen_electronics', FAINT, 'none'), *both('strap', 'none'), *both('grip_iron', metal), *both('grip', black), *both('strap_pad', black), ('guards', INK, black), ('corners', INK, metal), ('shoes', INK, black),
                                        ('side_bars', INK, metal), ('keys', INK, '#c9ccd1'), ('tripod_insert', INK, '#ffffff'), *both('door', metal if 'exo' in file else plastic), *both('door_guard', black), *both('latch', '#ed5408'), *both('well_seal', black), *both('battery', '#f3e3b0'), *both('well', '#f2b58c'))):
                if not d.getObject(name):
                    continue
                for solid in d.getObject(name).Shape.Solids:
                    loops = [[(-q.x, -q.y) for q in w.discretize(Deflection=.05)] for w in solid.slice(App.Vector(0, 0, 1), z)]
                    codes = [c for p in loops for c in [Path.MOVETO] + [Path.LINETO] * (len(p) - 1)]
                    if loops:
                        ax.add_patch(PathPatch(Path([q for p in loops for q in p], codes), fc=fill, ec=colour, lw=.7))
            whole = [d.getObject(k).Shape for k in ('front_piece', 'back_piece', 'core', 'keys', 'guards', 'grip_left', 'grip_iron_left', 'grip_right', 'grip_iron_right') if d.getObject(k)]
            def at(x):
                b = App.BoundBox()
                for s in whole:
                    c = Part.makeLine(App.Vector(x, -5, z), App.Vector(x, 60, z)).common(s)
                    if c.Length:
                        b.add(c.BoundBox)
                return b.YMin, b.YMax
            if z == 94:
                for s in (-1, 1):
                    y = at(s * 100)[0]
                    for rad, style in ((8, '-'), (10.5, ':')):
                        ax.add_patch(Circle((s * 100, -y + rad), rad, fc='none', ec='#d9601a', lw=1, ls=style))
                for x, side in ((118, 1), (100, -1)):
                    a, b = at(x)
                    ax.annotate('', (side * x, -a), (side * x, -b), arrowprops=dict(arrowstyle='<->', color=INK, lw=.8, shrinkA=0, shrinkB=0), zorder=8)
                    ax.text(side * x, -(a + b) / 2, f'{b - a:.0f}', ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1), zorder=9)
            ax.axhline(0, color='#d9601a', lw=.6, ls='--', zorder=0)
            ax.set_title(n if len(cuts) == 1 else f'{n}, ' + ('through the hands' if z == 94 else 'through the batteries'), fontsize=12, loc='left')
            ax.set_xlim(-172, 172)
            ax.set_ylim(-52, 24)
            ax.set_aspect('equal')
            ax.axis('off')
        App.closeDocument(d.Name)
    fig.text(.5, .015, 'Seen from above, front above, mm; cut at the hands (z 94)' + (' and the batteries (z 24)' if len(cuts) > 1 else '') + ". Dashed line: the microphones' plane. Circles: a finger of 16 mm, dotted with glove, 100 mm from the middle. Grey: aluminium. Black: rubber.", ha='center')
    fig.subplots_adjust(left=.01, right=.99, top=.96, bottom=.04, wspace=.02, hspace=.12)
    fig.savefig(OUT, facecolor='white')
    sys.stdout.flush()
    os._exit(0)


if MODEL == 'shapes':
    shapes()
if 'DOOR' in os.environ:
    door()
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
