# SPDX-License-Identifier: MIT
"""Shows case.FCStd and follows it: when case.py has written a new state, the shapes change and the view stays. In the bar at
the top: "Exploded view" pulls the camera apart and puts it together, the slider beside it stops anywhere between.
From outside: `echo 100 > out/apart` does the same, 0 to 100. `freecad live.py`"""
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


def glide():
    """One step of the way to the goal."""
    way = goal[0] - slider.value()
    if way:
        slider.setValue(slider.value() + max(-4, min(4, way)))
    else:
        mover.stop()
        Gui.getDocument(doc.Name).activeView().fitAll()


def go(percent):
    goal[0] = max(0, min(100, percent))
    mover.start(25)


def told():
    """The number in out/apart, when somebody has written it anew."""
    if os.path.exists(TOLD) and os.path.getmtime(TOLD) != heard[0]:
        heard[0] = os.path.getmtime(TOLD)
        text = open(TOLD).read().strip()
        if text.isdigit():
            go(int(text))


TOLD = os.path.join(os.path.dirname(PATH), 'out', 'apart')
goal, heard = [0], [os.path.getmtime(TOLD) if os.path.exists(TOLD) else 0]
slider = QtGui.QSlider(QtCore.Qt.Horizontal)
slider.setRange(0, 100)
slider.setMinimumWidth(260)
slider.valueChanged.connect(spread)
button = QtGui.QPushButton('Exploded view')
button.clicked.connect(lambda: go(0 if slider.value() > 50 else 100))
bar = QtGui.QToolBar('Exploded view')
bar.setObjectName('whisper_cam_exploded')
for w in (button, slider):
    bar.addWidget(w)
Gui.getMainWindow().addToolBarBreak(QtCore.Qt.TopToolBarArea)
Gui.getMainWindow().addToolBar(QtCore.Qt.TopToolBarArea, bar)
bar.show()
mover, timer = QtCore.QTimer(), QtCore.QTimer()
mover.timeout.connect(glide)
timer.timeout.connect(lambda: (follow(), told()))
timer.start(1000)
App.whisper_cam = timer, mover, bar, slider, button  # keeps them alive
