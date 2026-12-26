# SPDX-License-Identifier: MIT
"""Shows case.FCStd and follows it: when case.py has written a new state, the shapes change and the view stays. The slider at
the bottom pulls the camera apart. `freecad live.py`"""
import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'case.FCStd')
seen, far, doc = [0], {}, App.newDocument('whisper_cam_live')
doc.Label = 'whisper-cam, live'


def spread(percent):
    for name, way in far.items():
        doc.getObject(name).Placement.Base = way * (percent / 100)


def follow():
    if not os.path.exists(PATH) or os.path.getmtime(PATH) == seen[0]:
        return
    first, seen[0] = not seen[0], os.path.getmtime(PATH)
    new = App.openDocument(PATH, True)               # hidden
    far.clear()
    for o in new.Objects:
        far[o.Name] = App.Vector(o.Far)
        mine = doc.getObject(o.Name) or doc.addObject('Part::Feature', o.Name)
        mine.Label, mine.Shape = o.Label, o.Shape
        mine.ViewObject.ShapeColor = o.Paint
        mine.ViewObject.LineColor, mine.ViewObject.LineWidth = tuple(v * .55 for v in o.Paint[:3]), 1
    App.closeDocument(new.Name)
    for o in list(doc.Objects):
        if o.Name not in far:
            doc.removeObject(o.Name)
    App.setActiveDocument(doc.Name)
    spread(slider.value())
    if first:
        v = Gui.getDocument(doc.Name).activeView()
        v.viewAxonometric()
        v.fitAll()


slider = QtGui.QSlider(QtCore.Qt.Horizontal)
slider.setRange(0, 100)
slider.valueChanged.connect(spread)
row = QtGui.QWidget()
line = QtGui.QHBoxLayout(row)
for w in (QtGui.QLabel('together'), slider, QtGui.QLabel('apart')):
    line.addWidget(w)
dock = QtGui.QDockWidget('Pull the camera apart')
dock.setObjectName('whisper_cam_apart')
dock.setWidget(row)
Gui.getMainWindow().addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
dock.show()
timer = QtCore.QTimer()
timer.timeout.connect(follow)
timer.start(1500)
App.whisper_cam = timer, dock, slider                # keeps them alive
