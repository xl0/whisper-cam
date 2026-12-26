# SPDX-License-Identifier: MIT
"""Shows case.FCStd and follows it: when case.py has written a new state, the shapes change and the view stays. `freecad live.py`"""
import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'case.FCStd')
seen, doc = [0], App.newDocument('whisper_cam_live')
doc.Label = 'whisper-cam, live'


def follow():
    if not os.path.exists(PATH) or os.path.getmtime(PATH) == seen[0]:
        return
    first, seen[0] = not seen[0], os.path.getmtime(PATH)
    new = App.openDocument(PATH, True)               # hidden
    names = set()
    for o in new.Objects:
        names.add(o.Name)
        mine = doc.getObject(o.Name) or doc.addObject('Part::Feature', o.Name)
        mine.Label, mine.Shape = o.Label, o.Shape
        mine.ViewObject.ShapeColor = o.Paint
        mine.ViewObject.LineColor, mine.ViewObject.LineWidth = tuple(v * .55 for v in o.Paint[:3]), 1
        if first and o.Name in ('shell',):
            mine.ViewObject.Transparency = 0
    App.closeDocument(new.Name)
    for o in list(doc.Objects):
        if o.Name not in names:
            doc.removeObject(o.Name)
    App.setActiveDocument(doc.Name)
    doc.recompute()
    if first:
        v = Gui.getDocument(doc.Name).activeView()
        v.viewAxonometric()
        v.fitAll()


timer = QtCore.QTimer()
timer.timeout.connect(follow)
timer.start(1500)
App.whisper_cam_timer = timer                        # keeps it alive
