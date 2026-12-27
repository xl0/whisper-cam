# SPDX-License-Identifier: MIT
"""KiCad in the colours of docs/img/*-copper.png: dark ground, front coral, back blue, faint areas; on the array a colour per data line,
by the angle of its microphones. While the project is CLOSED (KiCad writes its settings when it ends):

    python3 hardware/lib-tools/colours.py CONFIG/11.0 hardware/array [--hue 'PDM*' --centre 150,100]

Writes the theme CONFIG/11.0/colors/whisper.json and selects it, the areas' opacity (.kicad_prl) and the nets' colours (.kicad_pro)."""
import argparse, colorsys, fnmatch, glob, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../agent-loop/board'))

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('config'); a.add_argument('project'); a.add_argument('--hue'); a.add_argument('--centre', default='150,100')
o = a.parse_args()
load = lambda f: json.load(open(f))


def save(f, j):
    with open(f, 'w') as h:
        json.dump(j, h, indent=2); h.write('\n')


t = load(f'{o.config}/colors/user.json'); b = t['board']
t['meta']['name'] = 'whisper'
b.update({'background': 'rgb(7, 9, 14)', 'grid': 'rgb(48, 54, 66)', 'grid_axes': 'rgb(70, 78, 92)', 'edge_cuts': 'rgb(140, 158, 191)', 'page_limits': 'rgb(40, 45, 55)',
          'worksheet': 'rgb(60, 66, 80)', 'via_hole': 'rgb(7, 9, 14)', 'via_hole_walls': 'rgb(217, 224, 242)', 'plated_hole': 'rgb(237, 194, 107)',
          'pad_plated_hole': 'rgb(237, 194, 107)', 'f_silks': 'rgb(225, 225, 215)', 'b_silks': 'rgb(150, 170, 200)', 'ratsnest': 'rgba(255, 230, 140, 0.500)',
          'f_crtyd': 'rgba(150, 120, 170, 0.300)', 'b_crtyd': 'rgba(110, 140, 180, 0.300)', 'f_fab': 'rgb(95, 100, 115)', 'b_fab': 'rgb(75, 85, 110)',
          'anchor': 'rgba(160, 165, 180, 0.400)', 'margin': 'rgb(110, 90, 125)',
          'f_mask': 'rgba(237, 194, 107, 0.350)', 'b_mask': 'rgba(120, 170, 240, 0.350)'})
b['copper'].update({'f': 'rgb(242, 107, 77)', 'b': 'rgb(64, 140, 242)', 'in1': 'rgb(95, 175, 125)', 'in2': 'rgb(230, 175, 70)'})
save(f'{o.config}/colors/whisper.json', t)
p = load(f'{o.config}/pcbnew.json'); p.setdefault('appearance', {})['color_theme'] = 'whisper'; save(f'{o.config}/pcbnew.json', p)
base = glob.glob(f'{o.project}/*.kicad_pro')[0][:-len('.kicad_pro')]
if os.path.exists(base + '.kicad_prl'):
    l = load(base + '.kicad_prl'); l['board']['opacity']['zones'] = .3; l['board']['net_color_mode'] = 1      # tracks in their layer's colour; 2 (Appearance > Nets > Net colors: All) shows the nets' own
    save(base + '.kicad_prl', l)
if o.hue:
    from look import Board
    cx, cy = map(float, o.centre.split(',')); at = {}
    for q in Board(base + '.kicad_pcb').pads:
        if q[9].startswith('MK') and fnmatch.fnmatch(q[8].split('/')[-1], o.hue):
            at.setdefault(q[8], []).append(q[:2])
    pro = load(base + '.kicad_pro'); nets = {}
    for n, s in sorted(at.items()):
        x, y = sum(c[0] for c in s) / len(s) - cx, sum(c[1] for c in s) / len(s) - cy
        nets[n] = 'rgb(%d, %d, %d)' % tuple(round(255 * v) for v in colorsys.hsv_to_rgb(math.atan2(y, x) / (2 * math.pi) % 1, .72, 1))
    pro['net_settings']['net_colors'] = nets; save(base + '.kicad_pro', pro); print(len(nets), 'nets coloured')
