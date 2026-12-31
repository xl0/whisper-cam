# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Pictures of the camera in Blender (Cycles, graphics card):

    blender -b --factory-startup -P studio.py -- DIR OUT.png SHOT [--model body] [--samples 200] [--width 2400] [--fast]

DIR: case/*.stl and case/parts.json (meshes.py, from case.FCStd; body/ with --model body), array.glb, carrier.glb (kicad-cli pcb export glb), screen.png.
SHOT: front, back, above, apart, array, carrier. 1 unit = 100 mm; the model's X points to the user's left, Y to the user, Z up."""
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
    steel=mat('steel', (.60, .61, .63)), rubber=mat('rubber', (.022, .022, .025), .8), orange=mat('orange', (.86, .20, .02)), glass=mat('glass', (.010, .011, .014)),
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
          cable_plugs='chip', tripod_block='steel', feet='rubber')
material = lambda n: M[OF.get(n) or OF[n.rsplit('_', 1)[0]]]       # grip_left is a grip
PARTS = {p['name']: p for p in json.load(open(f'{DIR}/{MODEL}/parts.json'))}
APART = SHOT == 'apart'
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


if SHOT in ('front', 'back', 'above', 'apart'):
    for n, p in PARTS.items():
        if n == 'screen_picture' or REAL and n in ('array_board', 'microphones', 'array_connectors', 'array_chips', 'carrier_board', 'carrier_parts', 'computer_module'):
            continue
        bpy.ops.wm.stl_import(filepath=f'{DIR}/{MODEL}/{n}.stl', global_scale=S)
        o = bpy.context.object; o.name = n; o.data.materials.append(material(n)); o.location = far(n)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(28))
    screen_picture()
    if REAL:
        for n, block in (('array', 'array_board'), ('carrier', 'carrier_board')):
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

# ---- light and camera
bpy.context.view_layer.update()
lo, hi = extent([o for o in scene.objects if o.type == 'MESH']); mid = (lo + hi) / 2; size = (hi - lo).length
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.97, .98, 1, 1); world.node_tree.nodes['Background'].inputs[1].default_value = .72


def lamp(at, look, w, h, power, rgb=(1, 1, 1), gloss=True):
    d = bpy.data.lights.new('l', 'AREA'); d.shape = 'RECTANGLE'; d.size, d.size_y, d.energy, d.color = w * size, h * size, power * size * size, rgb
    o = bpy.data.objects.new('l', d); scene.collection.objects.link(o)
    o.visible_glossy = gloss
    o.location = mid + Vector(at) * size; o.rotation_euler = (look - o.location).to_track_quat('-Z', 'Y').to_euler()


VIEW = dict(front=((-.62, -1, .28), 50), back=((.5, 1, .30), 50), above=((0, -.4, 1), 60), apart=((-1.0, .62, .30), 75), array=((-.28, -.72, .75), 60), carrier=((.45, -.75, .72), 60))
way, lens = VIEW.get(SHOT, VIEW['array'])
way = Vector(way).normalized()
nt = world.node_tree                                    # a plain light ground for the camera
lp, mx, bg, bk = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMixShader'), nt.nodes['Background'], nt.nodes.new('ShaderNodeBackground')
bk.inputs[0].default_value = (*((.86, .87, .885) if SHOT not in ('front', 'back', 'apart', 'above') else (.62, .65, .69)), 1)
nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); nt.links.new(bg.outputs[0], mx.inputs[1]); nt.links.new(bk.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], nt.nodes['World Output'].inputs[0])
side = way.cross(Vector((0, 0, 1))).normalized()
key = way * .7 + side * .9 + Vector((0, 0, .9))
lamp(key + Vector((0, 0, .5)), mid, 1.4, 1.4, 26)              # one wide soft lamp gives the shapes, the rest is light from all sides
cam = bpy.data.cameras.new('c'); cam.lens = lens; co = bpy.data.objects.new('c', cam); scene.collection.objects.link(co); scene.camera = co
W = opt('--width', 2400); H = W * (9 if APART else 11) // (20 if APART else 16)
scene.render.resolution_x, scene.render.resolution_y = W, H
co.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler(); co.location = mid + way * size * 3
for o in scene.objects:
    o.select_set(o.type == 'MESH' and o.name != 'Plane')
bpy.context.view_layer.update(); bpy.ops.view3d.camera_to_view_selected() if False else None
dg = bpy.context.evaluated_depsgraph_get()
pts = [c for o in scene.objects if o.type == 'MESH' and o.name != 'Plane' for c in [tuple(o.matrix_world @ Vector(b)) for b in o.bound_box]]
at, _ = co.camera_fit_coords(dg, [v for p in pts for v in p]); co.location = at + way * size * (.10 if APART else .16)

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
