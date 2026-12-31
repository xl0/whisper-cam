# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Adds to the library `wcam` what only the array board has: FPGA, Ethernet PHY, jack, 3.3 V regulator.
Run in hardware/array after wcam_lib.py, with KiCad open or `kc start`: `kc py ../lib-tools/array_lib.py` (skill `kicad`).
Rewrites the library's items; parts already placed keep their old copy: `kc update`."""
import csv
import os

from kicad_agent.symbol import SIDES, U
from kipy.board_types import BoardLayer as L, BoardSegment, Footprint, Footprint3DModel, Pad
from kipy.geometry import Vector2, Vector3D
from kipy.proto.board.board_types_pb2 import PadStackShape, PadType
from kipy.proto.common.types import base_types_pb2 as base, enums_pb2 as enums
from kipy.proto.schematic import schematic_types_pb2 as spb
from kipy.schematic_types import SchematicGraphicShape, SchematicPin, SchematicSymbol

client = session.client
repo = os.path.dirname(os.path.dirname(os.path.dirname(session.project)))
at = lambda x, y: Vector2.from_xy(round(x * 1e6), round(y * 1e6))
E = base.ElectricalPinType

# --- FPGA symbol: a unit per bank, and one for core, auxiliary supply and ground; from Lattice's list of balls
balls = {}
with open(f'{repo}/.local/datasheets/ECP5U-25-pinout.csv') as f:
    for row in csv.reader(f):
        if len(row) > 9 and row[0].isdigit() and row[9] not in ('', '-'):
            balls[row[9]] = (row[1], row[2], row[3])
assert len(balls) == 256, len(balls)
UNITS = {'0': 1, '1': 2, '2': 3, '3': 4, '6': 5, '7': 6, '8': 7, '40': 7, '-': 8}
sides = {u: {'left': [], 'right': [], 'top': [], 'bottom': []} for u in UNITS.values()}
site = lambda name: (name[:2], int(''.join(c for c in name[2:] if c.isdigit())), name[-1])
for ball, (name, bank, dual) in balls.items():
    unit = UNITS[bank]
    if name.startswith('VCC'):
        sides[unit]['top'].append((name, ball, E.EPT_POWER_INPUT))
    elif name == 'GND':
        sides[unit]['bottom'].append((name, ball, E.EPT_POWER_INPUT))
    elif name[0] == 'P' and name[1] in 'LRTB' and name[2].isdigit():
        sides[unit]['right'].append((name if dual == '-' else f'{name}/{dual}', ball, E.EPT_BIDIRECTIONAL))
    else:
        kind = {'TDO': E.EPT_TRISTATE, 'DONE': E.EPT_OPEN_COLLECTOR, 'INITN': E.EPT_OPEN_COLLECTOR, 'CCLK': E.EPT_BIDIRECTIONAL}
        sides[unit]['left'].append((name, ball, kind.get(name, E.EPT_INPUT)))
s = SchematicSymbol()
s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', 'LFE5U-25F-xBG256'
s.proto.show_pin_names = s.proto.show_pin_numbers = True
s.proto.pin_name_offset.value_nm = round(0.4 * U)
s.unit_count = max(UNITS.values())
for unit, by_side in sides.items():
    io = sorted(by_side['right'], key=lambda p: site(p[0].split('/')[0]))
    if by_side['left']:
        by_side['left'].sort()
    else:                                       # a bank's balls in two columns
        by_side['left'], io = io[:(len(io) + 1) // 2], io[(len(io) + 1) // 2:]
    by_side['right'] = io
    rows = max(len(by_side['left']), len(by_side['right']), 1)
    half_h = max(-(-(rows + 1) // 2) * 2 * U, 8 * U if by_side["top"] else 0)
    half_w = max(14 * U, (max(len(by_side['top']), len(by_side['bottom'])) + 1) // 2 * 2 * U)
    body = SchematicGraphicShape()
    body.proto.shape.attributes.stroke.width.value_nm = 254000
    body.proto.shape.attributes.fill.fill_type = base.GraphicFillType.GFT_FILLED_WITH_BACKGROUND_BODY_COLOR
    r = body.proto.shape.rectangle
    r.top_left.x_nm, r.top_left.y_nm, r.bottom_right.x_nm, r.bottom_right.y_nm = -half_w, -half_h, half_w, half_h
    s.add_item(body, unit=unit)
    for side, pins in by_side.items():
        way, dx, dy = SIDES[side]
        for i, (name, ball, kind) in enumerate(pins):
            along = (2 * i - (len(pins) - 1)) * U
            along -= along % (2 * U)            # the 2.54 mm grid, for an even number of pins too
            pin = SchematicPin()
            pin.name, pin.number, pin.electrical_type, pin.length = name, ball, kind, 2 * U
            pin.position = Vector2.from_xy(dx * (half_w + 2 * U) if dx else along, dy * (half_h + 2 * U) if dy else along)
            pin.orientation, pin.visible, pin.name_text_size, pin.number_text_size = way, True, U, U
            pin.shape = spb.SPS_LINE
            s.add_item(pin, unit=unit)
for field, text, visible in ((s.reference_field, 'U', True), (s.value_field, 'LFE5U-25F-7BG256I', True),
                             (s.footprint_field, 'wcam:Lattice_caBGA-256_14x14mm_Layout16x16_P0.8mm', False),
                             (s.datasheet_field, 'https://www.latticesemi.com/view_document?document_id=50461', False),
                             (s.description_field, 'ECP5 FPGA, 24k LUT, caBGA-256', False)):
    field.text.value, field.visible, field.text.position = text, visible, at(0, 0)
    field.proto.allow_auto_place = True
    field.text.attributes.size = Vector2.from_xy(U, U)
    field.text.attributes.horizontal_alignment, field.text.attributes.vertical_alignment = enums.HA_CENTER, enums.VA_CENTER
client.save_library_symbol(s)

# --- FPGA land: KiCad's, with pads of 0.4 mm (JLCPCB wants 0.25 or more, `docs/boards/array.md` 1) for its 0.32
fp = client.get_library_footprint('Package_BGA:BGA-256_14.0x14.0mm_Layout16x16_P0.8mm_Ball0.45mm_Pad0.32mm_NSMD', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'Lattice_caBGA-256_14x14mm_Layout16x16_P0.8mm'
for p in fp.pads:
    p.padstack.copper_layers[0].size = at(0.4, 0.4)
fp.overrides.proto.solder_mask.solder_mask_margin.value_nm = 50000     # KiCad's 0.075 comes within 0.04 mm of tracks between the pads
assert {p.number for p in fp.pads} == set(balls)
client.save_library_footprint(fp)

# --- PHY
session.symbol('wcam:RTL8211FD', reference='U', value='RTL8211FD-CG', footprint='Package_DFN_QFN:VQFN-40-1EP_5x5mm_P0.4mm_EP3.7x3.7mm',
               description='Gigabit Ethernet PHY, RGMII, 1.0 V from its own linear regulator, QFN-40',
               left=['TXC=20:input', 'TXD0=18:input', 'TXD1=17:input', 'TXD2=16:input', 'TXD3=15:input', 'TXCTL=19:input',
                     'RXC/PHYAD1=27:output', 'RXD0/RXDLY=25:output', 'RXD1/TXDLY=24:output', 'RXD2/PLLOFF=23:output', 'RXD3/PHYAD0=22:output',
                     'RXCTL/PHYAD2=26:output', 'MDC=13:input', 'MDIO=14:bidirectional', 'PHYRSTB=12:input', 'CLKOUT=35:output', 'INTB/PMEB=31:open_collector'],
               right=['MDIP0=1:passive', 'MDIN0=2:passive', 'MDIP1=4:passive', 'MDIN1=5:passive', 'MDIP2=6:passive', 'MDIN2=7:passive', 'MDIP3=9:passive',
                      'MDIN3=10:passive', 'XTAL_IN=36:input', 'XTAL_OUT=37:output', 'RSET=39:passive', 'LED0/CFG_EXT=32:output', 'LED1/CFG_LDO0=33:output',
                      'LED2/CFG_LDO1=34:output', 'LDO_OUT=30:power_out'],
               top=['DVDD33=29:power_in', 'AVDD33=11:power_in', 'AVDD33=40:power_in', 'DVDD_RG=28:power_in', 'AVDD10=3:power_in', 'AVDD10=8:power_in',
                    'AVDD10=38:power_in', 'DVDD10=21:power_in'],
               bottom=['GND=41:power_in'])

# --- jack with magnetics: pins as in its drawing, seen from the parts' side with the opening up; origin between the posts
session.symbol('wcam:HR911130C', reference='J', value='HR911130C', footprint='wcam:RJ45_Hanrun_HR911130C_Horizontal',
               description='RJ45 with gigabit magnetics and two LEDs, right angle',
               left=['CT=1:passive', 'MDI0+=2:passive', 'MDI0-=3:passive', 'MDI1+=4:passive', 'MDI2+=5:passive', 'MDI2-=6:passive', 'MDI1-=7:passive',
                     'MDI3+=8:passive', 'MDI3-=9:passive', 'CHASSIS=10:passive'],
               right=['LED_G_A=11:passive', 'LED_G_K=12:passive', 'LED_Y_K=13:passive', 'LED_Y_A=14:passive', 'SHIELD=SH:passive'])
fp = Footprint()
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'RJ45_Hanrun_HR911130C_Horizontal'
def hole(number, x, y, drill, size, plated=True, square=False):
    p = Pad()
    p.number, p.position = number, at(x, y)
    p.pad_type = PadType.PT_PTH if plated else PadType.PT_NPTH
    p.padstack.layers = [L.BL_F_Cu, L.BL_In1_Cu, L.BL_In2_Cu, L.BL_B_Cu, L.BL_F_Mask, L.BL_B_Mask]
    p.padstack.drill.diameter = at(drill, drill)
    for layer in p.padstack.copper_layers:
        layer.shape, layer.size = PadStackShape.PSS_RECTANGLE if square else PadStackShape.PSS_CIRCLE, at(size, size)
    fp.add_item(p)
for n in range(1, 11):
    hole(str(n), 5.715 - 1.27 * (n - 1), 8.89 if n % 2 else 6.35, 0.89, 1.5, square=n == 1)
for number, x in ('11', 6.625), ('12', 4.085), ('13', -4.085), ('14', -6.625):
    hole(number, x, -4.90, 1.02, 1.6)
for x in (-7.745, 7.745):
    hole('SH', x, 3.05, 1.63, 2.5)
for x in (-5.715, 5.715):
    hole('', x, 0, 3.25, 3.25, plated=False)
def lines(layer, width, points):
    for a, b in zip(points, points[1:]):
        line = BoardSegment()
        line.layer, line.start, line.end = layer, at(*a), at(*b)
        line.attributes.stroke.width = round(width * 1e6)
        fp.add_item(line)
box = lambda x, y1, y2: [(-x, y1), (x, y1), (x, y2), (-x, y2), (-x, y1)]
lines(L.BL_F_Fab, 0.1, box(8.0, -10.80, 10.40))
lines(L.BL_F_CrtYd, 0.05, box(9.25, -11.05, 10.65))
lines(L.BL_F_SilkS, 0.12, [(-8.12, 1.3), (-8.12, -10.7)])
lines(L.BL_F_SilkS, 0.12, [(8.12, 1.3), (8.12, -10.7)])
lines(L.BL_F_SilkS, 0.12, [(-8.12, 4.8), (-8.12, 10.52), (8.12, 10.52), (8.12, 4.8)])
model = Footprint3DModel()
model.filename = '${KIPRJMOD}/wcam.3dshapes/RJ45_Hanrun_HR911130C.step'       # by array_models.py
model.visible, model.opacity, model.scale = True, 1.0, Vector3D.from_xyz(1, 1, 1)
fp.add_item(model)
fp.reference_field.text.position, fp.value_field.text.position = at(0, 11.6), at(0, 0)
client.save_library_footprint(fp)

# --- 3.3 V regulator TLV75733PDYDR: SOT-23-5 with a pad underneath (TI DYD0005A). The copper under it is 1.3 mm
# wide, not 1.5, to stay 0.2 mm from the pins
session.symbol('wcam:TLV75733PDYD', reference='U', value='TLV75733PDYDR', footprint='wcam:Texas_DYD_SOT-23-5-1EP',
               datasheet='https://www.ti.com/lit/ds/symlink/tlv757p.pdf', description='LDO, 3.3 V, 1 A, SOT-23-5 with thermal pad',
               left=['IN=1:power_in', 'EN=3:input'], right=['OUT=5:power_out', 'NC=4:no_connect'], bottom=['GND=2:power_in', 'EP=6:passive'])
fp = client.get_library_footprint('Package_TO_SOT_SMD:SOT-23-5', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'Texas_DYD_SOT-23-5-1EP'
for p in fp.pads:
    p.position = at(1.2825 if p.position.x > 0 else -1.2825, p.position.y / 1e6)
    p.padstack.copper_layers[0].size = at(0.865, 0.6)
for number, x, w, h, layers in ('6', 0, 1.3, 2.9, [L.BL_F_Cu]), ('', 0.207, 0.934, 1.7, [L.BL_F_Mask]), ('', 0.207, 0.86, 1.55, [L.BL_F_Paste]):
    p = Pad()
    p.number, p.pad_type, p.position = number, PadType.PT_SMD, at(x, 0)
    p.padstack.layers = layers
    p.padstack.copper_layers[0].shape, p.padstack.copper_layers[0].size = PadStackShape.PSS_RECTANGLE, at(w, h)
    fp.add_item(p)
client.save_library_footprint(fp)

# --- box header 2 x 5, 1.27 mm (XKB X1270WVS-2x05B): the pads of KiCad's bare header, its body 12.65 x 5.5 mm
fp = client.get_library_footprint('Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'BoxHeader_2x05_P1.27mm_SMD'
fp.items = [i for i in fp.items if isinstance(i, Pad)]
lines(L.BL_F_Fab, 0.1, box(2.75, -6.325, 6.325))
lines(L.BL_F_CrtYd, 0.05, box(3.7, -6.6, 6.6))
for s in (-1, 1):
    lines(L.BL_F_SilkS, 0.12, [(-2.87, s * 3.3), (-2.87, s * 6.45), (2.87, s * 6.45), (2.87, s * 3.3)])
lines(L.BL_F_SilkS, 0.12, [(-3.9, -3.1), (-4.4, -3.4), (-4.4, -2.8), (-3.9, -3.1)])
model = Footprint3DModel()
model.filename = '${KIPRJMOD}/wcam.3dshapes/BoxHeader_2x05_P1.27mm_SMD.step'
model.visible, model.opacity, model.scale = True, 1.0, Vector3D.from_xyz(1, 1, 1)
fp.add_item(model)
fp.reference_field.text.position, fp.value_field.text.position = at(0, -7.6), at(0, 0)
client.save_library_footprint(fp)
