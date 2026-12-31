# SPDX-License-Identifier: MIT
"""A picture of the camera pulled apart, with names: case.FCStd -> docs/img/case-apart.png. Off the screen:

    xvfb-run -a -s "-screen 0 1600x1000x24" freecad apart.py          MODEL=body: body.FCStd -> body-apart.png"""
import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PIL import Image, ImageDraw, ImageFont
from PySide import QtCore

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get('MODEL', 'case')
OUT = os.environ.get('OUT') or os.path.join(HERE, f'../../docs/img/{MODEL}-apart.png')
W, H, TOP, LOW, SS = 2700, 1350, 130, 130, 2         # picture, room for names above and below, drawn at twice the size
WIDER = 1.45                                         # along the camera's axis, against live.py's slider
ABOVE = {'front_plate': 'front plate', 'front_shell': 'front shell', 'array_board': 'microphone array', 'camera': 'camera', 'frame': 'aluminium frame',
         'bumpers_left': 'rubber corners', 'computer_module': 'computer module', 'carrier_board': 'carrier board', 'key_board': 'key board', 'keys': 'keys',
         'back_shell': 'back shell', 'screen_electronics': 'screen electronics', 'screen': '8 in screen'}
BELOW = {'screws': 'screws', 'USB_C': 'USB-C', 'tripod_thread': 'tripod thread', 'array_connectors': 'array connectors', 'trigger': 'trigger',
         'battery_contacts': 'battery contacts', 'batteries': 'two batteries', 'battery_door': 'battery door', 'handle': 'grip', 'stick': 'stick and select key',
         'strap_ring_right': 'strap ring', 'power_button': 'power button', 'knobs': 'knobs'}
if MODEL == 'body':
    ABOVE = {'front_plate': 'front plate', 'array_board': 'microphone array', 'camera': 'camera', 'front_half': 'body, front half', 'computer_module': 'computer module',
             'carrier_board': 'carrier board', 'key_board': 'key board', 'back_half': 'body, back half', 'screen_electronics': 'screen electronics', 'screen': '8 in screen'}
    BELOW = {'screws': 'screws', 'grip_left': 'side grip', 'battery_left': 'battery', 'battery_door_left': 'battery door', 'trigger_left': 'trigger', 'tripod_block': 'tripod block',
             'flat_cable': 'flat cable', 'cable_plugs': 'room for plugs', 'rubber_corners_right': 'rubber corners', 'knobs': 'knobs', 'stick': 'stick and select key'}


def picture():
    doc = App.openDocument(os.path.join(HERE, f'{MODEL}.FCStd'))
    for o in doc.Objects:
        o.ViewObject.Visibility = True               # written without a window, they come hidden
        o.ViewObject.ShapeColor = o.Paint
        o.ViewObject.LineColor, o.ViewObject.LineWidth = tuple(v * .5 for v in o.Paint[:3]), 1
        o.ViewObject.Deviation = .1
        o.Placement.Base = App.Vector(o.Far.x, o.Far.y * WIDER, o.Far.z)
    doc.recompute()
    view = Gui.getDocument(doc.Name).activeView()
    view.setAnimationEnabled(False)
    view.setCameraType('Orthographic')
    look = App.Rotation(App.Vector(0, 0, 1), 62) * App.Rotation(App.Vector(1, 0, 0), 68)        # from the front, battery side, a little above
    view.setCameraOrientation(look)
    right, up = look.multVec(App.Vector(1, 0, 0)), look.multVec(App.Vector(0, 1, 0))
    flat = lambda p: (p.dot(right), p.dot(up))
    pts = {o.Name: [flat(v.Point) for v in o.Shape.Vertexes] for o in doc.Objects}
    xs, ys = [p[0] for s in pts.values() for p in s], [p[1] for s in pts.values() for p in s]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    high = max((max(ys) - min(ys)) * 1.03, (max(xs) - min(xs)) * 1.03 * H / W)
    cam = view.getCameraNode()
    at = right * cx + up * cy + look.multVec(App.Vector(0, 0, 1)) * 3000
    cam.position.setValue(at.x, at.y, at.z)
    cam.height.setValue(high)
    cam.nearDistance.setValue(10)
    cam.farDistance.setValue(6000)
    view.saveImage(OUT, W * SS, H * SS, 'White')
    im = Image.new('RGB', (W, TOP + H + LOW), 'white')
    im.paste(Image.open(OUT).convert('RGB').resize((W, H), Image.LANCZOS), (0, TOP))
    px = lambda p: (W / 2 + (p[0] - cx) / high * H, TOP + H / 2 - (p[1] - cy) / high * H)
    draw, font = ImageDraw.Draw(im), ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 27)
    for names, sign in ((ABOVE, -1), (BELOW, 1)):
        ends = []
        for n, text in names.items():
            s = [px(p) for p in pts[n]]
            edge = (min if sign < 0 else max)(p[1] for p in s)
            near = [p[0] for p in s if abs(p[1] - edge) < 6]
            ends.append((sum(near) / len(near), edge, text))
        ends.sort()
        row = [[e[0], draw.textlength(e[2], font) / 2 + 12, e] for e in ends]
        for _ in range(3000):                        # spread until nothing overlaps
            for a, b in zip(row, row[1:]):
                over = a[0] + a[1] - (b[0] - b[1])
                if over > 0:
                    a[0], b[0] = a[0] - over / 2, b[0] + over / 2
            for a in row:
                a[0] = min(max(a[0], a[1]), W - a[1])
        y = 45 if sign < 0 else TOP + H + LOW - 45
        for x, _, (ex, ey, text) in row:
            draw.line([(x, y - sign * 22), (ex, ey)], fill=(120, 125, 135), width=2)
            draw.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(230, 95, 20))
            draw.text((x, y), text, fill=(30, 33, 40), font=font, anchor='mm')
    im.save(OUT, optimize=True)


def go():
    try:
        picture()
    except Exception:
        open(OUT + '.error', 'w').write(traceback.format_exc())
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.getMainWindow().close()


QtCore.QTimer.singleShot(1500, go)
