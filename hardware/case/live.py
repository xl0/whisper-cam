# SPDX-License-Identifier: MIT
"""Shows case.FCStd and follows it: when case.py has written a new state, the shapes change and the view stays. In the bar at
the top: "Exploded view" pulls the camera apart and puts it together, the slider beside it stops anywhere between.

    freecad live.py             (MODEL=body: body.FCStd, by body.py) once; it then stays open. A changed live.py is taken over in the open window, never restart for it
    echo 100 > out/apart        presses the button from outside, 0 to 100
    cp SCRIPT out/do.py         runs a script in the open window; what it prints or breaks on: out/do.log
    kill PID                    closes it properly, as its own X would

The document is only a view and marked temporary: nothing to save, nothing to recover."""
import contextlib
import os
import signal
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

HERE = os.path.dirname(os.path.abspath(__file__))
SELF, PATH, TOLD, DO = (os.path.join(HERE, *p) for p in (['live.py'], [os.environ.get('MODEL', 'case') + '.FCStd'], ['out', 'apart'], ['out', 'do.py']))
NAME = 'whisper_cam_live'
stamp = lambda path: os.path.getmtime(path) if os.path.exists(path) else 0

before = getattr(App, 'whisper_cam', None)           # what an earlier version of this script left in the window
if before:
    for t in before['timers']:
        t.stop()
    before['bar'].setParent(None)
    before['bar'].deleteLater()
if NAME not in App.listDocuments():
    App.newDocument(NAME, 'whisper-cam, live', False, True)
doc = App.getDocument(NAME)
far, seen = {}, {SELF: stamp(SELF), TOLD: stamp(TOLD), DO: stamp(DO), PATH: 0}


def changed(path):
    now = stamp(path)
    new = now != 0 and now != seen[path]
    seen[path] = now
    return new


def spread(percent):
    for name, way in far.items():
        doc.getObject(name).Placement.Base = way * (percent / 100)


def follow():
    first = not doc.Objects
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


def tick():
    if NAME not in App.listDocuments():              # the person closed it
        timer.stop()
        return
    if changed(SELF):
        try:
            code = compile(open(SELF).read(), SELF, 'exec')
        except SyntaxError:
            App.Console.PrintError(traceback.format_exc())
            return
        exec(code, {'__file__': SELF, '__name__': '__main__'})
        return
    if changed(PATH):
        follow()
    if changed(TOLD):
        text = open(TOLD).read().strip()
        if text.isdigit():
            go(int(text))
    if changed(DO):
        with open(os.path.join(HERE, 'out', 'do.log'), 'w') as log, contextlib.redirect_stdout(log):
            try:
                exec(compile(open(DO).read(), DO, 'exec'), {'__file__': DO, '__name__': '__main__'})
                print('done')
            except Exception:
                log.write(traceback.format_exc())


def leave(*_):
    """Asked to end: close the view, then the window. FreeCAD asks about other documents, if the person has any open."""
    timer.stop()
    mover.stop()
    if NAME in App.listDocuments():
        App.closeDocument(NAME)
    Gui.getMainWindow().close()


goal = [before['slider'].value() if before else 0]
slider = QtGui.QSlider(QtCore.Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(goal[0])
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
timer.timeout.connect(tick)
timer.start(1000)
signal.signal(signal.SIGTERM, leave)
App.whisper_cam = {'timers': (timer, mover), 'bar': bar, 'slider': slider, 'button': button}     # keeps them alive
