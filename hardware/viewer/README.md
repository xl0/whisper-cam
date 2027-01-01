# Viewer of the case

`index.html`: a page with every version of the case in 3D: turn, pull apart, cut open, make parts ghosts or hide them, compare two, change a battery step by step.
It needs `data/` beside it (not in git) and fetches three.js from cdn.jsdelivr.net. Plain files, no build of the page itself.

    python3 build.py                       meshes of all versions from FreeCAD 0.21 -> data/; what is done already is kept in .local/viewer/
    node shots.mjs --thumbs                the small pictures of the strip, data/NAME.png; after every build.py
    python3 -m http.server --bind 127.0.0.1 8000       look at it
    node shots.mjs OUT 390x844 shield apart,swap       pictures from headless Chrome; prints what the page's console says
    node hands.mjs 1400x850                uses the page with mouse, wheel and keys, at 390x844 with touch, and checks what happens

A new version of the case: a line in `VERSIONS` of `build.py` (revision, script, style) and one in `GROUPS` of `index.html`. A version is made
from the scripts as they were in its revision, so commit the case first. `pack.py` tells the format of the data and sets the ways of parts that
have none in the model (guards). Steps of a battery change: `steps()` in `index.html`.

To publish: `index.html` and everything in `data/`.

**Every iteration stays** on the page. A new state of a shape is a new version, never a replacement: the one before gets an address of its own (`#shield43`), the
plain name goes to the newest. If the strip of versions gets too long, older groups fold up.
