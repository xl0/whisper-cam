# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Pictures of the camera in Blender (Cycles, graphics card):

    blender -b --factory-startup -P studio.py -- DIR OUT.png SHOT [--model body] [--samples 200] [--width 2400] [--fast] [--no strap,guards]
                                                [--stand [--close]] [--grey] [--signal R,G,B] [--hands] [--sling]

DIR: case/*.stl and case/parts.json (meshes.py, from case.FCStd; body/ with --model body), array.glb, carrier.glb (kicad-cli pcb export glb), screen.png.
--stand: on a ground, every model at the same scale (the styles of sandwich.py), with --close each as large as it goes; --grey: shape only; --signal: another colour for what is orange; --no: leaves out parts whose name begins so; --only: all others.
SHOT: front, back, above, top (straight from above), apart, array, carrier. 1 unit = 100 mm; the model's X points to the user's left, Y to the user, Z up."""
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index('--') + 1:]
DIR, OUT, SHOT = A[:3]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
MODEL = opt('--model', 'case')
S = .01
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ---- materials
def mat(name, rgb, bevel=.35, emit=None):                # all matte
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value, b.inputs['Specular IOR Level'].default_value = .85, 0, .15
    if bevel:                                            # edges catch the light, without geometry
        v = n.new('ShaderNodeBevel'); v.samples = 6; v.inputs['Radius'].default_value = bevel * S
        l.new(v.outputs[0], b.inputs['Normal'])
    if emit:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*emit[:3], 1), emit[3]
    return m


M = dict(
    shell=mat('shell', (.70, .71, .70)), dark=mat('dark', (.045, .048, .055)), alu=mat('alu', (.50, .52, .55)), plate=mat('plate', (.13, .14, .16)),
    steel=mat('steel', (.60, .61, .63)), rubber=mat('rubber', (.022, .022, .025), .8), orange=mat('orange', (.86, .20, .02)), glass=mat('glass', (.004, .0045, .006)),
    lens=mat('lens', (.02, .02, .10)), pcb=mat('pcb', (.012, .13, .055)), gold=mat('gold', (.72, .50, .16)), blue=mat('blue', (.015, .06, .22)),
    copper=mat('copper', (.60, .46, .16), 0), ink=mat('ink', (.85, .85, .83), 0), fr4=mat('fr4', (.10, .13, .05), 0), chip=mat('chip', (.030, .030, .034)),
    key=mat('key', (.20, .215, .24)), pad=mat('pad', (.55, .25, .33)), led=mat('led', (.6, .05, .01), emit=(1, .12, .02, 1.5)))
MASK = mat('mask', (.004, .105, .040), 0)
MASK.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .78
OF = dict(front_shell='shell', back_shell='shell', battery_door='dark', frame='alu', handle='dark', bumpers_left='rubber', bumpers_right='rubber', front_plate='plate',
          screws='steel', array_board='pcb', microphones='steel', array_connectors='chip', array_chips='chip', camera='dark', lens='lens', heat_pad='pad', screen='glass',
          screen_electronics='chip', keys='key', key_board='pcb', knobs='dark', trigger='orange', stick='rubber', select_key='orange', power_button='steel', lights='led',
          batteries='dark', battery_contacts='gold', tripod_thread='gold', USB_C='chip', strap_ring_left='steel', strap_ring_right='steel', carrier_board='pcb',
          computer_module='blue', carrier_parts='chip',
          front_half='alu', back_half='alu', grip='dark', rubber_corners='rubber', battery='chip', antenna='gold', strap_ring='steel', camera_holder='dark', flat_cable='shell',
          cable_plugs='chip', tripod_block='steel', tripod_insert='steel', feet='rubber')
PARTS = {p['name']: p for p in json.load(open(f'{DIR}/{MODEL}/parts.json'))}
APART = SHOT == 'apart'
STAND, GREY, WITHOUT = '--stand' in A, '--grey' in A, tuple(opt('--no', '').split(',')) if '--no' in A else ()
ONLY = tuple(opt('--only', '').split(',')) if '--only' in A else ()
LAYERS = 'core' in PARTS                                  # a model of sandwich.py: it brings its plastics' colours itself


def grain(m, size, deep):
    """A fine roughness on top of the bevelled normal: moulded plastic, rubber, blasted metal. size, deep: mm."""
    n, l = m.node_tree.nodes, m.node_tree.links
    b, t, u, c = n['Principled BSDF'], n.new('ShaderNodeTexNoise'), n.new('ShaderNodeBump'), n.new('ShaderNodeTexCoord')
    t.inputs['Scale'].default_value, u.inputs['Distance'].default_value, u.inputs['Strength'].default_value = 1 / (size * S), deep * S, 1
    l.new(c.outputs['Object'], t.inputs['Vector']); l.new(t.outputs[0], u.inputs['Height'])
    if b.inputs['Normal'].links:
        l.new(b.inputs['Normal'].links[0].from_socket, u.inputs['Normal'])
    l.new(u.outputs[0], b.inputs['Normal'])
    return m


def metal(name, rgb, rough, bevel=.1):
    m = mat(name, rgb, bevel)
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Metallic'].default_value, b.inputs['Roughness'].default_value, b.inputs['Specular IOR Level'].default_value = 1, rough, .5
    return m


if LAYERS:
    M |= dict(core=metal('core', (.70, .71, .725), .45), web=mat('web', (.020, .020, .022), .3), cushion=mat('cushion', (.030, .030, .033), 1.2),
              window=mat('window', (.004, .004, .010), 0), sheet=mat('sheet', (.55, .55, .53), 0))
    M['window'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .12
    M |= dict(guard=grain(mat('guard', (.020, .020, .021), .7), .9, .05), dull=grain(metal('dull', (.30, .305, .31), .42, .2), .5, .012), anodised=grain(metal('anodised', (.13, .137, .145), .40, .2), .5, .012))
    M['guard'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .7
    M['guard'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .35
    M['glass'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .3
    OF |= dict(handle=None) | {n: 'guard' for n in ('guards', 'shoes', 'door_guard', 'grip', 'port_cover', 'handle_sleeve')}
    M['grey'] = mat('grey', (.42, .43, .44), .2)
    OF |= dict(core=None, back_screws='steel', finger_rests='rubber', plate=None, keys=None, mesh='rubber', sound_holes='gold', camera_spacers='gold', spacers='gold', lens='window', lens_ring='rubber', foam='chip', camera_cable='sheet',
               flat_cable='sheet', battery_sheet='sheet', strap=None, strap_pad=None, corner_pads=None,  camera='chip')


def material(n):
    k = n if n in OF else n.rsplit('_', 1)[0]            # grip_left is a grip
    if GREY and n not in ('screen', 'screen_picture', 'mesh', 'key_capture'):
        return M['grey']
    if OF.get(k):
        return M[OF[k]]
    rgb = PARTS[n]['paint'][:3]                          # as seen on a screen
    if '--signal' in A and [round(v, 2) for v in rgb] == [.93, .33, .03]:
        rgb = [float(v) for v in opt('--signal', '').split(',')]
    own = {(.60, .61, .62): 'dull', (.36, .38, .39): 'anodised'}.get(tuple(round(v + 1e-6, 2) for v in rgb))
    if own:                                              # sandwich.py's two other metals: blasted aluminium, dark anodised
        return M[own]
    if [round(v, 2) for v in rgb] == [.70, .71, .73]:    # aluminium itself
        return M['core']
    if f'own {rgb}' in M:
        return M[f'own {rgb}']
    M[f'own {rgb}'] = m = grain(mat('own', [(v / 12.92 if v < .04 else ((v + .055) / 1.055) ** 2.4) for v in rgb], .25), .7, .02)
    b = m.node_tree.nodes['Principled BSDF']             # satin: planes at an angle differ
    b.inputs['Roughness'].default_value, b.inputs['Specular IOR Level'].default_value = .55, .4
    return m


REAL = APART                                             # the real boards in place of the model's blocks


def far(name, wide=1.55):
    f = PARTS[name]['far']
    return Vector((f[0], f[1] * wide, f[2])) * S if APART else Vector()


def screen_picture():
    x0, y0, z0, x1, y1, z1 = PARTS['screen_picture']['box']
    img = bpy.data.images.load(f'{DIR}/screen.png'); y = y1 + .02
    me = bpy.data.meshes.new('picture')                  # the user sees X from right to left
    me.from_pydata([(x1 * S, y * S, z0 * S), (x0 * S, y * S, z0 * S), (x0 * S, y * S, z1 * S), (x1 * S, y * S, z1 * S)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = q
    m = mat('picture', (0, 0, 0), 0); n, l = m.node_tree.nodes, m.node_tree.links
    t = n.new('ShaderNodeTexImage'); t.image = img; b = n['Principled BSDF']
    l.new(t.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = .95
    o = bpy.data.objects.new('picture', me); me.materials.append(m); scene.collection.objects.link(o); o.location = far('screen_picture')


def board(name, block):
    """The real board (KiCad's GLB: metres, Y up) laid where the model's block of it lies; its parts' side as given by `block`."""
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=f'{DIR}/{name}.glb')
    new = [o for o in scene.objects if o not in before]
    top = bpy.data.objects.new(name, None); scene.collection.objects.link(top)
    for o in new:
        if o.parent is None:
            o.parent = top
    bpy.context.view_layer.update()
    ms = [o for o in new if o.type == 'MESH']
    look = dict(soldermask=MASK, copper=M['copper'], pad=M['gold'], silkscreen=M['ink'], PCB=M['fr4'])
    for o in ms:
        for i, slot in enumerate(o.material_slots):
            own = next((v for k, v in look.items() if f'{name}_{k}' in o.name or f'{name}_{k}' in o.data.name), None)
            if own:
                slot.material = own
                continue
            b = slot.material.node_tree.nodes['Principled BSDF']        # parts come as rough metal, all of them
            b.inputs['Metallic'].default_value, b.inputs['Roughness'].default_value, b.inputs['Specular IOR Level'].default_value = 0, .85, .15
    return top, ms


def extent(objs):
    p = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(q[i] for q in p) for i in range(3)]), Vector([max(q[i] for q in p) for i in range(3)])


if SHOT in ('front', 'back', 'above', 'top', 'apart'):
    for n, p in PARTS.items():
        if n == 'screen_picture' or ONLY and not n.startswith(ONLY) or WITHOUT and n.startswith(WITHOUT) or REAL and not LAYERS and n in ('array_board', 'microphones', 'array_connectors', 'array_chips') or REAL and n in ('carrier_board', 'carrier_parts', 'computer_module'):
            continue
        bpy.ops.wm.stl_import(filepath=f'{DIR}/{MODEL}/{n}.stl', global_scale=S)
        o = bpy.context.object; o.name = n; o.data.materials.append(material(n)); o.location = far(n)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(13 if LAYERS else 28))
        if n.startswith('strap_pad'):
            e = o.modifiers.new('soft', 'BEVEL'); e.width, e.segments, e.limit_method, e.angle_limit = .022, 4, 'ANGLE', math.radians(40)
    if not ONLY:
        screen_picture()
    if REAL:
        for n, block in (('array', 'array_board'), ('carrier', 'carrier_board'))[LAYERS:]:
            top, ms = board(n, block)
            pcb = max(ms, key=lambda o: o.dimensions.x * o.dimensions.y)
            top.scale = (10,) * 3                        # metres to 100 mm
            # KiCad: parts up. Array: parts to the user (+Y); carrier: module to the user or away, as the blocks tell
            top.rotation_mode = 'QUATERNION'             # KiCad: x right, y up, parts to z. Both boards stand; the array's parts look to the user, the carrier's away
            z = Vector((0, 1 if n == 'array' else -1, 0)); y = Vector((0, 0, 1)); x = y.cross(z)
            top.rotation_quaternion = Matrix((x, y, z)).transposed().to_quaternion()
            bpy.context.view_layer.update()
            lo, hi = extent([pcb]); x0, y0, z0, x1, y1, z1 = PARTS[block]['box']
            top.location += Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) * S - (lo + hi) / 2 + far(block)
            print(n, 'board', [round(v, 2) for v in (hi - lo)], 'block', [(x1 - x0) * S, (y1 - y0) * S, (z1 - z0) * S])
else:
    top, ms = board(SHOT, None)
    top.scale = (10,) * 3
    bpy.context.view_layer.update()
    lo, hi = extent(ms); top.location = -(lo + hi) / 2 + Vector((0, 0, (hi.z - lo.z) / 2 + .15))

def hand(side):
    """A dummy of a hand, size M, on the side `side` (1: the user's left): palm on the case's side, fingers on its front. mm."""
    import bmesh
    on, tip = (11.3, 103) if PARTS['front_piece']['box'][3] > 110 else (14, 92)       # what the fingers lie on
    bm = bmesh.new()
    def limb(pts):                                       # (x, y, z, radius) one after the other
        for (ax, ay, az, ra), (bx, by, bz, rb) in zip(pts, pts[1:]):
            a, b = Vector((ax * side, ay, az)), Vector((bx * side, by, bz))
            n = max(2, int((b - a).length / 1.5))
            for i in range(n + 1):
                k = i / n
                bmesh.ops.create_icosphere(bm, subdivisions=3, radius=(ra + (rb - ra) * k) * S, matrix=Matrix.Translation((a + (b - a) * k) * S))
    wrist = [(151, 122, 104, 19), (153, 122, 86, 18)]
    for i, (z, f, long) in enumerate(((127, 8.3, 0), (107, 8.8, -3), (88, 8.3, -1), (71, 7.2, 5))):
        limb([(*wrist[i > 1][:3], 16), (137, 52, z, 12.5), (134, 44, z, f + 2.2), (131, on - 10, z + 1, f + .6), (108 + long, on - 8.8, z + 1, f), (tip + long, on - .4 - f, z, f - .8)])
    limb([(150, 112, 110, 17), (139, 84, 128, 13), (124, 62, 131, 10), (108, 53.5, 124, 8.6)])
    limb([wrist[0], (168, 175, 84, 24), (186, 235, 62, 33)])
    limb([wrist[1], (168, 175, 72, 24), (186, 235, 50, 33)])
    me = bpy.data.meshes.new('hand'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('hand', me); scene.collection.objects.link(o); me.materials.append(mat('hand', (.50, .44, .39), 0))
    v = o.modifiers.new('one', 'REMESH'); v.mode, v.voxel_size, v.use_smooth_shade = 'VOXEL', .012, True
    s = o.modifiers.new('soft', 'SMOOTH'); s.iterations, s.factor = 14, .5


def sling():
    """What the frame style hangs from: a webbing loop round the handle's bar, a ring, a rod."""
    bar = PARTS['core']['box']
    y, z, half = (bar[1] + bar[4]) / 2, bar[5], (bar[4] - bar[1]) / 2 + 1.2
    path = [(y, z + 58), (y - 5, z + 53), (y - half, z + 1), (y - half, z - 9), (y - half + 3, z - 12), (y + half - 3, z - 12), (y + half, z - 9), (y + half, z + 1), (y + 5, z + 53)]
    me = bpy.data.meshes.new('sling')
    me.from_pydata([(x * S, p * S, q * S) for p, q in path for x in (-12, 12)], [], [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * len(path)), (2 * i + 2) % (2 * len(path))) for i in range(len(path))])
    o = bpy.data.objects.new('sling', me); scene.collection.objects.link(o); me.materials.append(mat('sling', (.10, .11, .12), .3))
    s = o.modifiers.new('thick', 'SOLIDIFY'); s.thickness, s.offset = 1.6 * S, 0
    steel = metal('ring', (.55, .56, .58), .25)
    bpy.ops.mesh.primitive_torus_add(major_radius=17 * S, minor_radius=3.2 * S, major_segments=96, minor_segments=24, location=(0, y * S, (z + 71) * S), rotation=(math.pi / 2, 0, 0))
    ring = bpy.context.object
    bpy.ops.mesh.primitive_cylinder_add(radius=3.2 * S, depth=600 * S, location=(0, y * S, (z + 388) * S))
    bpy.context.object.name = 'hang'
    for o in (ring, bpy.context.object):
        o.data.materials.append(steel); bpy.context.view_layer.objects.active = o
        for f in o.data.polygons:
            f.use_smooth = True


if '--sling' in A:
    sling()
if '--hands' in A:
    for side in (1, -1):
        hand(side)

# ---- light and camera
bpy.context.view_layer.update()
lo, hi = extent([o for o in scene.objects if o.type == 'MESH' and o.name.split('.')[0] not in ('hand', 'hang')])
if STAND:
    low = lo.z
    if '--close' not in A:
        lo, hi = Vector((-1.35, 0, 0)), Vector((1.35, .45, 2.24 if LAYERS else 2.02))  # one frame for all
mid = (lo + hi) / 2; size = (hi - lo).length
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.97, .98, 1, 1); world.node_tree.nodes['Background'].inputs[1].default_value = .42 if SHOT == 'top' else .56 if STAND else .72


def lamp(at, look, w, h, power, rgb=(1, 1, 1), gloss=True):
    d = bpy.data.lights.new('l', 'AREA'); d.shape = 'RECTANGLE'; d.size, d.size_y, d.energy, d.color = w * size, h * size, power * size * size, rgb
    o = bpy.data.objects.new('l', d); scene.collection.objects.link(o)
    o.visible_glossy = gloss
    o.location = mid + Vector(at) * size; o.rotation_euler = (look - o.location).to_track_quat('-Z', 'Y').to_euler()


VIEW = dict(front=((-.62, -1, .28), 50), back=((.5, 1, .30), 50), above=((0, -.4, 1), 60), apart=((-1.0, .62, .30), 75), top=((0, .0005, 1), 60), array=((-.28, -.72, .75), 60), carrier=((.45, -.75, .72), 60))
way, lens = VIEW.get(SHOT, VIEW['array'])
way = Vector(way).normalized()
nt = world.node_tree                                    # a plain light ground for the camera
lp, mx, bg, bk = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMixShader'), nt.nodes['Background'], nt.nodes.new('ShaderNodeBackground')
bk.inputs[0].default_value = (*((.86, .87, .885) if SHOT not in ('front', 'back', 'apart', 'above') else (.62, .65, .69)), 1)
nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); nt.links.new(bg.outputs[0], mx.inputs[1]); nt.links.new(bk.outputs[0], mx.inputs[2])
if STAND and LAYERS and SHOT != 'top':                   # brighter from one side and above, so that planes can be told apart
    bg.inputs[1].default_value = 1
    tc, dot, rng = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeVectorMath'), nt.nodes.new('ShaderNodeMapRange')
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (way.cross(Vector((0, 0, 1))).normalized() * .8 + Vector((0, 0, .6)))
    rng.inputs['From Min'].default_value, rng.inputs['From Max'].default_value, rng.inputs['To Min'].default_value, rng.inputs['To Max'].default_value = -.6, 1, .05, .62
    nt.links.new(tc.outputs['Generated'], dot.inputs[0]); nt.links.new(dot.outputs['Value'], rng.inputs['Value']); nt.links.new(rng.outputs[0], bg.inputs[1])
nt.links.new(mx.outputs[0], nt.nodes['World Output'].inputs[0])
side = way.cross(Vector((0, 0, 1))).normalized()
key = way * .7 + side * .9 + Vector((0, 0, .9))
lamp(key + Vector((0, 0, .5)), mid, 1.4, 1.4, 9 if SHOT == 'top' else 44 if STAND and LAYERS else 30 if STAND else 26)              # one wide soft lamp gives the shapes, the rest is light from all sides
cam = bpy.data.cameras.new('c'); cam.lens = lens; co = bpy.data.objects.new('c', cam); scene.collection.objects.link(co); scene.camera = co
W = opt('--width', 2400); H = W * (9 if APART else 11) // (20 if APART else 16)
scene.render.resolution_x, scene.render.resolution_y = W, H
co.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler(); co.location = mid + way * size * 3
for o in scene.objects:
    o.select_set(o.type == 'MESH' and o.name != 'Plane')
bpy.context.view_layer.update()
if STAND:                                                # ground and wall in one, without a line between them
    back = -way; back.z = 0; back.normalize(); run = [(-30, 0), (4, 0)] + [(4 + 6 * math.sin(a), 6 - 6 * math.cos(a)) for a in [math.pi / 2 * i / 24 for i in range(1, 25)]] + [(10, 40)]
    across = Vector((-back.y, back.x, 0))
    vs = [tuple(back * d + across * s + Vector((mid.x, mid.y, low + h))) for d, h in run for s in (-60, 60)]
    me = bpy.data.meshes.new('ground'); me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(run) - 1)])
    g = bpy.data.objects.new('ground', me); scene.collection.objects.link(g); me.materials.append(mat('ground', (.60, .615, .64), 0))
    for f in me.polygons:
        f.use_smooth = True
dg = bpy.context.evaluated_depsgraph_get()
pts = [c for o in scene.objects if o.type == 'MESH' and o.name.split('.')[0] not in ('Plane', 'hand', 'hang') for c in [tuple(o.matrix_world @ Vector(b)) for b in o.bound_box]]
if STAND:
    pts = [(x, y, z) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
at, _ = co.camera_fit_coords(dg, [v for p in pts for v in p]); co.location = at + way * size * (.10 if APART or STAND and '--close' in A else 0 if STAND else .16)

if STAND:                                                # a long lamp behind and above: a line of light along the upper edges
    if SHOT != 'top':
        lamp(-way * .9 - side * .5 + Vector((0, 0, 1.5)), mid, 1.6, .5, 14)

# ---- render
scene.render.engine = 'CYCLES'; cy = scene.cycles
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for d in pr.devices:
    d.use = d.type == 'OPTIX'
cy.device = 'GPU'; cy.samples = 24 if '--fast' in A else opt('--samples', 200); cy.use_denoising = True; cy.denoiser = 'OPTIX'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 4
scene.view_settings.view_transform = 'Standard'
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
