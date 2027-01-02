# SPDX-License-Identifier: MIT
"""Every version of the case as data for the page: python3 build.py [VERSION ...] [--pack]

Takes the scripts of hardware/case as they were in the revision each version belongs to (git show, nothing is checked out), runs them in
FreeCAD in .local/viewer/, two at a time, makes meshes (mesh.py) and packs them into data/ (pack.py). What is there already is kept: delete
.local/viewer/VERSION.* to make one again. --pack: only the last step."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WORK = f'{REPO}/.local/viewer'
# version: revision, script, its STYLE
CARRY, CORE, THIN, THICK, SURFACE, STEP = '89d1bd3', 'b4d736c', 'db3794a', 'a0c220a', 'f43da87', 'c5c5659'
VERSIONS = {'shield': (CARRY, 'sandwich.py', 'shield'),
            **{f'{s}37b': (CORE, 'sandwich.py', s) for s in ('shield', 'bevel', 'exo', 'armour')}, **{f'{s}37a': (THIN, 'sandwich.py', s) for s in ('shield', 'bevel', 'exo', 'armour')},
            **{f'{s}43': (THICK, 'sandwich.py', s) for s in ('shield', 'bevel', 'exo', 'armour')},
            **{s: (SURFACE, 'sandwich.py', s) for s in ('pebble', 'facet', 'scoop', 'slab', 'taper')}, 'frame2': (SURFACE, 'sandwich.py', 'frame'),
            **{s: (STEP, 'sandwich.py', s) for s in ('disc', 'mono', 'palm', 'slim')}, 'rugged1': (STEP, 'sandwich.py', 'rugged'), 'frame1': (STEP, 'sandwich.py', 'frame'),
            'body': (THICK, 'body.py', None), 'pistol': (THICK, 'case.py', None)}


def sources(rev):
    """The folder with the scripts of this revision, laid out as in the repository."""
    top = f'{WORK}/{rev}'
    for f in ('hardware/case/sandwich.py', 'hardware/case/shapes.py', 'hardware/case/body.py', 'hardware/case/case.py', 'hardware/case/carrier.brep', 'docs/array-208.csv'):
        if not os.path.exists(f'{top}/{f}'):
            os.makedirs(os.path.dirname(f'{top}/{f}'), exist_ok=True)
            text = subprocess.run(['git', '-C', REPO, 'show', f'{rev}:{f}'], check=True, capture_output=True).stdout
            if f.endswith('shapes.py'):              # no STEP files: they take long and nobody needs them here
                text = text.replace(b'    Import.export(', b'    if 0: Import.export(')
            open(f'{top}/{f}', 'wb').write(text)
    os.makedirs(f'{top}/hardware/case/out', exist_ok=True)
    return f'{top}/hardware/case'


def make(version):
    rev, script, style = VERSIONS[version]
    folder = sources(rev)
    model = f'{folder}/out/sandwich-{style}.FCStd' if style else f'{folder}/{script[:-3]}.FCStd'
    log, raw = f'{WORK}/{version}.log', f'{WORK}/{version}.npz'
    low = ['nice', 'taskset', '-c', '0-5']
    if not os.path.exists(log):
        env = os.environ | {'OUT': f'{folder}/out', 'BODY': '--no-mill'} | ({'STYLE': style} if style else {})
        text = subprocess.run([*low, 'freecadcmd', script], cwd=folder, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        assert os.path.exists(model), text
        open(log, 'w').write(text)
    if not os.path.exists(raw):
        run = subprocess.run([*low, 'freecadcmd', f'{HERE}/mesh.py'], env=os.environ | {'MODEL': model, 'RAW': raw}, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert os.path.exists(raw), run.stdout
    print(version, 'ready', flush=True)


if __name__ == '__main__':
    os.makedirs(WORK, exist_ok=True)
    if '--pack' not in sys.argv:
        for rev in {v[0] for v in VERSIONS.values()}:
            sources(rev)
        with ThreadPoolExecutor(int(os.environ.get('JOBS', 2))) as pool:
            list(pool.map(make, sys.argv[1:] or VERSIONS))
    subprocess.run([sys.executable, f'{HERE}/pack.py'], check=True)
