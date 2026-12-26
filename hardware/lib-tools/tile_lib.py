# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Makes the tile's library `wcam`: microphone symbols and footprints, the clock buffer's symbol, a test point.
Run in hardware/tile with KiCad open or `kc start`: `kc py ../lib-tools/tile_lib.py` (skill `kicad`).
Rewrites the library's items; parts already placed keep their old copy until updated."""
import math
import os

from kipy.board_types import BoardArc, BoardLayer as L, BoardSegment, Footprint, Footprint3DModel, Pad, Zone
from kipy.common_types import LibraryTableEntry
from kipy.geometry import PolygonWithHoles, PolyLineNode, Vector2
from kipy.proto.board import board_types_pb2 as bt
from kipy.proto.board.board_types_pb2 import PadStackShape, PadType
from kipy.proto.common.types.base_types_pb2 import ElectricalPinType as E, GraphicFillType
from kipy.proto.common.types.library_types_pb2 import LibraryTableScope as S, LibraryType as T
from kipy.schematic_types import SchematicGraphicShape, SchematicPin, SchematicSymbol

STOCK = 'Sensor_Audio:Knowles_LGA-5_3.5x2.65mm'
PORT_Y = 0.77                       # of the port in the stock footprint; here it is the origin
RING_ID, RING_OD = 1.2, 1.625       # mm; Knowles: 1.025 inside, opened so that both holes clear it
HOLES = (0.6, 0.8)

client = session.client
at = lambda x, y: Vector2.from_xy(round(x * 1e6), round(y * 1e6))

here = os.path.dirname(session.project)
for kind, file in ((T.LT_SYMBOL, 'wcam.kicad_sym'), (T.LT_FOOTPRINT, 'wcam.pretty')):
    if not os.path.exists(f'{here}/{file}'):
        row = LibraryTableEntry()
        row.nickname, row.uri, row.type = 'wcam', '${KIPRJMOD}/' + file, kind
        client.add_library_table_entry(row, S.LTS_PROJECT)
        client.create_library(kind, S.LTS_PROJECT, 'wcam')

# --- microphone footprints
r, w = (RING_ID + RING_OD) / 4, (RING_OD - RING_ID) / 2
for hole in HOLES:
    fp = client.get_library_footprint(STOCK, pcb.api.document)
    fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', f'Knowles_LGA-5_port{hole}_ring{RING_ID}mm'
    kept = [i for i in fp.items if isinstance(i, (Pad, Footprint3DModel))]
    fp.items = []
    for i in kept:
        if isinstance(i, Pad):
            i.position = at(i.position.x / 1e6, i.position.y / 1e6 - PORT_Y)
            if i.number == '':
                i.padstack.drill.diameter = at(hole, hole)
                i.padstack.copper_layers[0].size = at(hole, hole)
            if i.number == '3':
                i.position = at(0, r)
                copper = i.proto.pad_stack.copper_layers[0]
                copper.size.x_nm = copper.size.y_nm = round(w * 1e6)
                shape = copper.custom_shapes[0].shape
                shape.attributes.stroke.width.value_nm = round(w * 1e6)
                shape.circle.center.y_nm = -round(r * 1e6)
                shape.circle.radius_point.x_nm, shape.circle.radius_point.y_nm = round(r * 1e6), -round(r * 1e6)
        else:
            i.filename = '${KIPRJMOD}/wcam.3dshapes/Knowles_LGA-5_3.5x2.65mm.step'     # by mic_model.py; KiCad ships none
        fp.add_item(i)
    for layer, x, top, bottom, width in ((L.BL_F_SilkS, 1.44, -2.63, 1.09, 0.12), (L.BL_F_CrtYd, 1.475, -2.61, 1.19, 0.05),
                                         (L.BL_F_Fab, 1.325, -2.52, 0.98, 0.1)):
        corners = [(-x, top), (x, top), (x, bottom), (-x, bottom)]
        if layer == L.BL_F_SilkS:
            corners.append((-x, top + 0.6))                  # a gap at pin 1
        else:
            corners.append(corners[0])
        for a, b in zip(corners, corners[1:]):
            line = BoardSegment()
            line.layer, line.start, line.end = layer, at(*a), at(*b)
            line.attributes.stroke.width = round(width * 1e6)
            fp.add_item(line)
    for a in (45, 135, 225, 315):
        arc = BoardArc()
        arc.layer = L.BL_F_Paste
        arc.start, arc.mid, arc.end = (at(r * math.cos(math.radians(d)), r * math.sin(math.radians(d))) for d in (a - 28.5, a, a + 28.5))
        arc.attributes.stroke.width = round(w * 1e6)
        fp.add_item(arc)
    # no via within 0.2 mm of the ring's mask opening: solder that runs into one opens the acoustic seal
    keep = Zone()
    keep.type = bt.ZT_RULE_AREA
    keep.proto.ClearField('copper_settings')
    keep.layers = [L.BL_F_Cu, L.BL_In1_Cu, L.BL_In2_Cu, L.BL_B_Cu]
    keep.name = 'no vias at the ring'
    keep.proto.rule_area_settings.keepout_vias = True
    outline = PolygonWithHoles()
    for k in range(32):
        a = k * math.pi / 16
        outline.outline.append(PolyLineNode.from_point(at(0.98 * math.cos(a), 0.98 * math.sin(a))))
    outline.outline.closed = True
    keep.outline = outline
    fp.add_item(keep)
    fp.reference_field.text.position, fp.value_field.text.position = at(0, -3.5), at(0, 2.1)
    fp.value_field.text.value = fp.proto.id.entry_name
    client.save_library_footprint(fp)

# --- the regulator: KiCad's land, whose model does not exist, with the model of the same body
fp = client.get_library_footprint('Package_DFN_QFN:Texas_S-PDSO-N10_EP1.2x2mm', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'Texas_DSK_WSON-10'
for i in fp.items:
    if isinstance(i, Footprint3DModel):
        i.filename = '${KICAD10_3DMODEL_DIR}/Package_SON.3dshapes/WSON-10-1EP_2.5x2.5mm_P0.5mm_EP1.2x2mm.step'
client.save_library_footprint(fp)

# --- box header with a key, LCSC C56131774: seen from above the notch is below, pin 1 below left
fp = Footprint()
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'BoxHeader_2x15_P2.54mm_SMD'
for i in range(30):
    p = Pad()
    p.number, p.pad_type = str(i + 1), PadType.PT_SMD
    p.position = at((i // 2 - 7) * 2.54, 3.525 if i % 2 == 0 else -3.525)
    p.padstack.layers = [L.BL_F_Cu, L.BL_F_Mask, L.BL_F_Paste]
    for layer in p.padstack.copper_layers:
        layer.shape, layer.size = PadStackShape.PSS_RECTANGLE, at(1.02, 4.45)
    fp.add_item(p)
def lines(layer, width, points):
    for a, b in zip(points, points[1:]):
        line = BoardSegment()
        line.layer, line.start, line.end = layer, at(*a), at(*b)
        line.attributes.stroke.width = round(width * 1e6)
        fp.add_item(line)
box = lambda x, y: [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)]
lines(L.BL_F_CrtYd, 0.05, box(23.1, 6.0))
lines(L.BL_F_Fab, 0.1, box(22.85, 4.35))
lines(L.BL_F_Fab, 0.1, [(-2.25, 4.35), (-2.25, 3.35), (2.25, 3.35), (2.25, 4.35)])
for s in (-1, 1):                                   # the ends, and the corners as far as the pads allow
    lines(L.BL_F_SilkS, 0.12, [(s * 18.8, -4.47), (s * 22.97, -4.47), (s * 22.97, 4.47), (s * 18.8, 4.47)])
lines(L.BL_F_SilkS, 0.12, [(-18.8, 5.0), (-19.6, 5.4), (-19.6, 4.7), (-18.8, 5.0)])       # pin 1
model = Footprint3DModel()
model.filename = '${KIPRJMOD}/wcam.3dshapes/BoxHeader_2x15_P2.54mm_SMD.step'
model.visible, model.opacity = True, 1.0           # a new one is hidden
fp.add_item(model)
client.save_library_footprint(fp)

# --- a test point with its ground beside it, both flat: KiCad's own has holes
fp = Footprint()
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'TestPoint_2Pads_SMD_P2.54mm'
for number, x in ('1', 0), ('2', 2.54):
    p = Pad()
    p.number, p.pad_type, p.position = number, PadType.PT_SMD, at(x, 0)
    p.padstack.layers = [L.BL_F_Cu, L.BL_F_Mask]
    for layer in p.padstack.copper_layers:
        layer.shape = PadStackShape.PSS_CIRCLE if number == '1' else PadStackShape.PSS_RECTANGLE
        layer.size = at(1.5, 1.5)
    fp.add_item(p)
corners = [(-1, -1), (3.54, -1), (3.54, 1), (-1, 1), (-1, -1)]
for a, b in zip(corners, corners[1:]):
    line = BoardSegment()
    line.layer, line.start, line.end = L.BL_F_CrtYd, at(*a), at(*b)
    line.attributes.stroke.width = 50000
    fp.add_item(line)
client.save_library_footprint(fp)

# --- microphones: DATA is tristate, two of them share a line
for name in ('SPH0655LM4H-1', 'SPH0641LU4H-1'):
    s = client.get_library_symbol('Sensor_Audio:SPH0641LU4H-1')
    s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', name
    s.value_field.text.value = name
    s.footprint_field.text.value = f'wcam:Knowles_LGA-5_port{HOLES[0]}_ring{RING_ID}mm'
    next(p for p in s.pins if p.name == 'DATA').electrical_type = E.EPT_TRISTATE
    client.save_library_symbol(s)

# --- clock buffer. The API's frame has y down, as on the sheet
s = SchematicSymbol()
s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', 'LMK1C1104'
s.reference_field.text.value, s.value_field.text.value = 'U', 'LMK1C1104PWR'
s.footprint_field.text.value = 'Package_SO:TSSOP-8_4.4x3mm_P0.65mm'
s.datasheet_field.text.value = 'https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf'
s.show_pin_names = s.show_pin_numbers = True              # all of these are off in a new symbol
s.reference_field.visible = s.value_field.visible = True
s.reference_field.text.position, s.value_field.text.position = at(10.16, -10.16), at(10.16, -7.62)
RIGHT, LEFT, UP, DOWN = 1, 2, 3, 4          # the way from a pin's end to the body
for number, name, x, y, way, kind in (
        ('1', 'CLKIN', -10.16, -2.54, RIGHT, E.EPT_INPUT), ('2', '1G', -10.16, 2.54, RIGHT, E.EPT_INPUT),
        ('3', 'Y0', 10.16, -3.81, LEFT, E.EPT_OUTPUT), ('8', 'Y1', 10.16, -1.27, LEFT, E.EPT_OUTPUT),
        ('5', 'Y2', 10.16, 1.27, LEFT, E.EPT_OUTPUT), ('7', 'Y3', 10.16, 3.81, LEFT, E.EPT_OUTPUT),
        ('6', 'VDD', 0, -8.89, DOWN, E.EPT_POWER_INPUT), ('4', 'GND', 0, 8.89, UP, E.EPT_POWER_INPUT)):
    pin = SchematicPin()
    pin.number, pin.name, pin.electrical_type, pin.orientation = number, name, kind, way
    pin.length, pin.position = 2540000, at(x, y)
    pin.name_text_size = pin.number_text_size = 1270000
    pin.visible = True                      # a hidden supply pin joins a global net of its own name
    s.add_item(pin)
body = SchematicGraphicShape()
body.proto.shape.rectangle.top_left.CopyFrom(at(-7.62, -6.35).proto)
body.proto.shape.rectangle.bottom_right.CopyFrom(at(7.62, 6.35).proto)
body.proto.shape.attributes.stroke.width.value_nm = 254000
body.proto.shape.attributes.fill.fill_type = GraphicFillType.GFT_FILLED_WITH_BACKGROUND_BODY_COLOR
s.add_item(body)
client.save_library_symbol(s)
