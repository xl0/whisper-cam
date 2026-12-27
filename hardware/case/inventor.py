# SPDX-License-Identifier: MIT
"""Makes FreeCAD's mouse and keys feel like Autodesk Inventor's. Run it once in the FreeCAD it is for (Macro > Macros..., or
`freecad inventor.py`): it works at once, is kept in that FreeCAD's settings, and touches nothing but the entries below.

    wheel               zoom at the pointer; towards you = closer, as Inventor (WHEEL_AS_INVENTOR = False: the other way)
    middle button       pan
    Shift + middle      orbit, about the point under the pointer
    left                select
    Home, F6            fit all, isometric
    E R H F S           extrude, revolve, hole, fillet, new sketch (Part Design)
    L C D X             line, circle, dimension, trim (in a sketch)

FreeCAD 0.21 has no F2/F3/F4 (hold to pan, zoom, orbit), no F5 (previous view) and no "Look At"."""
import FreeCAD as App
import FreeCADGui as Gui

WHEEL_AS_INVENTOR = True
KEYS = {'Std_ViewHome': '', 'Std_ViewFitAll': 'Home', 'Std_ViewIsometric': 'F6',
        'PartDesign_Pad': 'E', 'PartDesign_Revolution': 'R', 'PartDesign_Hole': 'H', 'PartDesign_Fillet': 'F', 'PartDesign_NewSketch': 'S',
        'Sketcher_CreateLine': 'L', 'Sketcher_CreateCircle': 'C', 'Sketcher_ConstrainDistance': 'D', 'Sketcher_Trimming': 'X'}

STYLE = 'Gui::RevitNavigationStyle'                  # FreeCAD's "Inventor" style is another Inventor: SGI's graphics library
view = App.ParamGet('User parameter:BaseApp/Preferences/View')
view.SetString('NavigationStyle', STYLE)
view.SetBool('InvertZoom', not WHEEL_AS_INVENTOR)
view.SetBool('ZoomAtCursor', True)
view.SetInt('RotationMode', 1)                       # drag about the pointer
view.SetInt('OrbitStyle', 1)                         # free orbit
keys = App.ParamGet('User parameter:BaseApp/Preferences/Shortcut')
for command, key in KEYS.items():
    keys.SetString(command, key)
for name in App.listDocuments():
    for v in Gui.getDocument(name).mdiViewsOfType('Gui::View3DInventor'):
        v.setNavigationType(STYLE)
App.saveParameter()
App.Console.PrintMessage('Mouse and keys are set as in Autodesk Inventor.\n')
