# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Makes the carrier board's library `wcam`: symbols of parts KiCad has none of, the module's connectors, and footprints.
Run in hardware/carrier: `kc py ../lib-tools/carrier_lib.py` (skill `kicad`). Module pins and pads come from
`docs/radxa-cm5-pins.csv` and `docs/radxa-cm5-footprint.csv`; 3D models from `carrier_models.py`.
Rewrites the library's items; parts already placed keep their old copy: `kc update`."""
import csv
import os

from kipy.board_types import BoardLayer as L, BoardSegment, Footprint, Footprint3DModel, Pad
from kipy.common_types import LibraryTableEntry
from kipy.geometry import Vector2, Vector3D
from kipy.proto.board.board_types_pb2 import PadStackShape, PadType
from kipy.proto.common.types import base_types_pb2 as base, enums_pb2 as enums
from kipy.proto.common.types.library_types_pb2 import LibraryTableScope as S, LibraryType as T
from kipy.proto.schematic import schematic_types_pb2 as spb
from kipy.schematic_types import SchematicGraphicShape, SchematicPin, SchematicSymbol

client = session.client
here = os.path.dirname(session.project)
repo = os.path.dirname(os.path.dirname(here))
at = lambda x, y: Vector2.from_xy(round(x * 1e6), round(y * 1e6))
E = base.ElectricalPinType
U = 1270000

for kind, file in ((T.LT_SYMBOL, 'wcam.kicad_sym'), (T.LT_FOOTPRINT, 'wcam.pretty')):
    if not os.path.exists(f'{here}/{file}'):
        row = LibraryTableEntry()
        row.nickname, row.uri, row.type = 'wcam', '${KIPRJMOD}/' + file, kind
        client.add_library_table_entry(row, S.LTS_PROJECT)
        client.create_library(kind, S.LTS_PROJECT, 'wcam')

# ---------------------------------------------------------------- symbols
KINDS = {'in': E.EPT_INPUT, 'out': E.EPT_OUTPUT, 'pas': E.EPT_PASSIVE, 'pwi': E.EPT_POWER_INPUT, 'pwo': E.EPT_POWER_OUTPUT,
         'oc': E.EPT_OPEN_COLLECTOR, 'nc': E.EPT_NO_CONNECT}


def symbol(name, ref, value, footprint, datasheet, description, pins, half_w, half_h):
    """`pins`: (number, name, kind, side, offset): offset along the side from the middle, in mm, y down."""
    s = SchematicSymbol()
    s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', name
    s.proto.show_pin_names = s.proto.show_pin_numbers = True
    s.proto.pin_name_offset.value_nm = 508000
    body = SchematicGraphicShape()
    body.proto.shape.attributes.stroke.width.value_nm = 254000
    body.proto.shape.attributes.fill.fill_type = base.GraphicFillType.GFT_FILLED_WITH_BACKGROUND_BODY_COLOR
    r = body.proto.shape.rectangle
    r.top_left.CopyFrom(at(-half_w, -half_h).proto)
    r.bottom_right.CopyFrom(at(half_w, half_h).proto)
    s.add_item(body)
    for number, pname, kind, side, off in pins:
        way, x, y = {'left': (1, -half_w - 2.54, off), 'right': (2, half_w + 2.54, off),
                     'top': (4, off, -half_h - 2.54), 'bottom': (3, off, half_h + 2.54)}[side]
        pin = SchematicPin()
        pin.name, pin.number, pin.electrical_type, pin.length = pname, str(number), KINDS[kind], 2540000
        pin.position, pin.orientation, pin.visible = at(x, y), way, True
        pin.name_text_size = pin.number_text_size = U
        pin.shape = spb.SPS_LINE
        s.add_item(pin)
    for field, text, visible, y in ((s.reference_field, ref, True, -half_h - 3.81), (s.value_field, value, True, half_h + 3.81),
                                    (s.footprint_field, footprint, False, 0), (s.datasheet_field, datasheet, False, 0),
                                    (s.description_field, description, False, 0)):
        field.text.value, field.visible, field.text.position = text, visible, at(0, y)
        field.proto.allow_auto_place = True
        field.text.attributes.size = Vector2.from_xy(U, U)
        field.text.attributes.horizontal_alignment, field.text.attributes.vertical_alignment = enums.HA_CENTER, enums.VA_CENTER
    client.save_library_symbol(s)


# OUT is passive, not a power output: three of them meet on the bus; the sheets carry a power flag on each rail
symbol('TPS259470A', 'U', 'TPS259470ARPWR', 'wcam:TI_RPW0010A', 'https://www.ti.com/lit/ds/symlink/tps25947.pdf',
       'eFuse 2.7-23 V, adjustable overvoltage lockout, blocks reverse current, QFN-HR-10 2x2', [
           (5, 'IN', 'pwi', 'left', -7.62), (1, 'EN/UVLO', 'in', 'left', 0), (2, 'OVLO', 'in', 'left', 5.08), (10, 'ITIMER', 'pas', 'left', 10.16),
           (6, 'OUT', 'pas', 'right', -7.62), (4, 'FLT', 'oc', 'right', -5.08), (3, 'AUXOFF', 'oc', 'right', -2.54), (9, 'ILM', 'pas', 'right', 0),
           (7, 'DVDT', 'pas', 'right', 10.16), (8, 'GND', 'pwi', 'bottom', 0)], 12.7, 12.7)
symbol('TPS54620RGY', 'U', 'TPS54620RGYR', 'wcam:TI_RHL0014A', 'https://www.ti.com/lit/ds/symlink/tps54620.pdf',
       'Buck 4.5-17 V, 6 A, VQFN-14 3.5x3.5', [
           (4, 'PVIN', 'pwi', 'left', -12.7), (5, 'PVIN', 'pas', 'left', -10.16), (6, 'VIN', 'pwi', 'left', -5.08), (10, 'EN', 'in', 'left', 0),
           (9, 'SS/TR', 'pas', 'left', 5.08), (1, 'RT/CLK', 'in', 'left', 17.78),
           (13, 'BOOT', 'pas', 'right', -12.7), (11, 'PH', 'out', 'right', -7.62), (12, 'PH', 'pas', 'right', -5.08), (7, 'VSENSE', 'in', 'right', 2.54),
           (14, 'PWRGD', 'oc', 'right', 7.62), (8, 'COMP', 'pas', 'right', 12.7),
           (2, 'GND', 'pwi', 'bottom', -5.08), (3, 'GND', 'pas', 'bottom', 0), (15, 'PAD', 'pas', 'bottom', 5.08)], 10.16, 22.86)
symbol('CM5_Outline', 'MK', 'CM5 outline, 4 holes', 'wcam:CM5_Module_Outline_Holes', '',
       'Outline of the computer module and its four M2.5 holes, grounded; origin at the chip middle', [(1, 'GND', 'pas', 'bottom', 0)], 12.7, 5.08)

# the module's three connectors: a pin per contact, named as in the pin table, odd numbers left, even right
pins_csv = list(csv.DictReader(open(f'{repo}/docs/radxa-cm5-pins.csv')))
for name, conn, first, value in (('CM5_XA', 'U13-A', 1, 'XA: module U13-A'), ('CM5_XB', 'U13-B', 101, 'XB: module U13-B'),
                                 ('CM5_XJ', 'J1', 1, 'XJ: module J1')):
    table = {int(r['pin']): r['radxa_cm5_signal'] for r in pins_csv if r['connector'] == conn}
    assert sorted(table) == list(range(first, first + 100)), conn
    pins = []
    for i in range(100):
        number = first + i
        signal = table[number]
        kind = 'pas'
        if signal == 'VCC_SYSIN':
            kind = 'pwi'
        elif (conn, number) in (('U13-A', 84), ('U13-A', 88)):
            kind = 'pwo'                        # the module's own 3.3 V and 1.8 V rails: one pin of each tells ERC
        pins.append((number, signal, kind, 'left' if i % 2 == 0 else 'right', (i // 2) * 2.54 - 63.5 + 1.27))
    symbol(name, 'J', value, f'wcam:DF40C-100DS_{name[-2:]}', 'https://www.hirose.com/product/series/DF40',
           'Hirose DF40C-100DS-0.4V(51), 1.5 mm stack, for the computer module', pins, {'CM5_XB': 27.94, 'CM5_XJ': 22.86}.get(name, 17.78), 64.77)

# KiCad's load switch calls QOD an open collector, which ERC holds against its own tie to OUT (the datasheet's way)
s = client.get_library_symbol('Power_Management:TPS22919DCK')
s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', 'TPS22919DCK'
next(p for p in s.pins if p.name == 'QOD').electrical_type = E.EPT_PASSIVE
client.save_library_symbol(s)


# a power symbol for each rail KiCad has none of: supplies are the schematic's only global nets
for rail in ('BUS', 'BATA', 'BATB', 'VM', '5V', '2V2', '3V3W', '3V3_MCU', '3V3_HOST', '1V8_HOST'):
    s = client.get_library_symbol('power:+5V')
    s.proto.id.library_nickname, s.proto.id.entry_name = 'wcam', rail
    s.value_field.text.value = rail
    s.description_field.text.value = f'Power symbol: global net {rail}'
    client.save_library_symbol(s)


# ---------------------------------------------------------------- footprints
def fp_new(name):
    fp = Footprint()
    fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', name
    return fp


def smd(fp, number, x, y, w, h, layers=(L.BL_F_Cu, L.BL_F_Mask, L.BL_F_Paste), round_=False):
    p = Pad()
    p.number, p.pad_type, p.position = str(number), PadType.PT_SMD, at(x, y)
    p.padstack.layers = list(layers)
    p.padstack.copper_layers[0].shape = PadStackShape.PSS_CIRCLE if round_ else PadStackShape.PSS_RECTANGLE
    p.padstack.copper_layers[0].size = at(w, h)
    fp.add_item(p)


def hole(fp, number, x, y, drill, size, plated=True):
    """`drill`, `size`: one number, or (w, h) of a slot."""
    dw, dh = drill if isinstance(drill, tuple) else (drill, drill)
    w, h = size if isinstance(size, tuple) else (size, size)
    p = Pad()
    p.number, p.position = str(number), at(x, y)
    p.pad_type = PadType.PT_PTH if plated else PadType.PT_NPTH
    p.padstack.layers = [L.BL_F_Cu, L.BL_In1_Cu, L.BL_In2_Cu, L.BL_B_Cu, L.BL_F_Mask, L.BL_B_Mask]
    p.padstack.drill.diameter = at(dw, dh)
    if dw != dh:
        p.proto.pad_stack.drill.shape = 2                     # DS_OBLONG
    for layer in p.padstack.copper_layers:
        layer.shape, layer.size = PadStackShape.PSS_CIRCLE if w == h else PadStackShape.PSS_OVAL, at(w, h)
    fp.add_item(p)


def lines(fp, layer, width, points):
    for a, b in zip(points, points[1:]):
        line = BoardSegment()
        line.layer, line.start, line.end = layer, at(*a), at(*b)
        line.attributes.stroke.width = round(width * 1e6)
        fp.add_item(line)


rect = lambda x1, y1, x2, y2: [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]


def model(fp, name):
    m = Footprint3DModel()
    m.filename = name if '/' in name else '${KIPRJMOD}/wcam.3dshapes/' + name + '.step'
    m.visible, m.opacity, m.scale = True, 1.0, Vector3D.from_xyz(1, 1, 1)
    fp.add_item(m)


def save(fp, ref_y, value_y=0):
    fp.reference_field.text.position, fp.value_field.text.position = at(0, ref_y), at(0, value_y)
    fp.value_field.text.value = fp.proto.id.entry_name
    fp.value_field.layer = L.BL_F_Fab
    client.save_library_footprint(fp)


# --- the array link's transformer, CND-tek G2406S (C507595): land and body from the maker's drawing
# module side TD (pins 1-12) left, cable side MX (13-24) right; pins of one winding face each other
# (the flat cable's connector, FFC_40P_0.5mm_AFC01-S40FCA-00 and its model, is a copy of the array's: not made here)
left, right = [], []
for k in range(4):
    y = -19.05 + 10.16 * k
    left += [(3 * k + 1, f'TCT{k + 1}', 'pas', 'left', y), (3 * k + 2, f'TD{k + 1}+', 'pas', 'left', y + 2.54),
             (3 * k + 3, f'TD{k + 1}-', 'pas', 'left', y + 5.08)]
    right += [(24 - 3 * k, f'MCT{k + 1}', 'pas', 'right', y), (23 - 3 * k, f'MX{k + 1}+', 'pas', 'right', y + 2.54),
              (22 - 3 * k, f'MX{k + 1}-', 'pas', 'right', y + 5.08)]
symbol('G2406S', 'T', 'G2406S', 'wcam:Transformer_CND_G2406S', 'https://www.lcsc.com/datasheet/C507595.pdf',
       'Gigabit Ethernet transformer, four 1CT:1CT channels with common mode chokes on the MX side', left + right, 10.16, 21.59)

fp = fp_new('Transformer_CND_G2406S')
for i in range(12):
    smd(fp, i + 1, -5.5 + i, 4.675, 0.6, 1.35)
    smd(fp, 24 - i, -5.5 + i, -4.675, 0.6, 1.35)
lines(fp, L.BL_F_Fab, 0.1, [(-7.55, -3.55), (7.55, -3.55), (7.55, 3.55), (-6.55, 3.55), (-7.55, 2.55), (-7.55, -3.55)])
lines(fp, L.BL_F_CrtYd, 0.05, rect(-7.8, -5.6, 7.8, 5.6))
for s in (-1, 1):
    lines(fp, L.BL_F_SilkS, 0.12, [(s * 6.2, -3.66), (s * 7.66, -3.66), (s * 7.66, 3.66), (s * 6.2, 3.66)])
lines(fp, L.BL_F_SilkS, 0.3, [(-6.6, 4.4), (-6.6, 5.0)])          # beside pin 1
model(fp, 'Transformer_CND_G2406S')
fp.proto.attributes.description = 'CND-tek G2406S, 24 pins at 1.0 mm, 15.1 x 7.1 mm body, 4.38 mm high at most'
save(fp, -6.8)

# --- the module: pads from the table (mm from the chip's middle), each connector's footprint about its own middle
pads = list(csv.reader(open(f'{repo}/docs/radxa-cm5-footprint.csv')))[1:]
for ref, name in (('XA', 'DF40C-100DS_XA'), ('XB', 'DF40C-100DS_XB'), ('XJ', 'DF40C-100DS_XJ')):
    rows = [r for r in pads if r[0] == ref]
    assert len(rows) == 100
    cx = (min(float(r[3]) for r in rows) + max(float(r[3]) for r in rows)) / 2
    cy = (min(float(r[4]) for r in rows) + max(float(r[4]) for r in rows)) / 2
    fp = fp_new(name)
    for r in rows:
        smd(fp, r[2], float(r[3]) - cx, float(r[4]) - cy, float(r[5]), float(r[6]))
    lying = ref == 'XJ'
    w, h = (11.3, 1.69) if lying else (1.69, 11.3)
    lines(fp, L.BL_F_Fab, 0.1, rect(-w, -h, w, h))
    lines(fp, L.BL_F_CrtYd, 0.05, rect(-11.55, -2.15, 11.55, 2.15) if lying else rect(-2.15, -11.55, 2.15, 11.55))
    first = next(r for r in rows if r[2] == ('101' if ref == 'XB' else '1'))
    x1, y1 = float(first[3]) - cx, float(first[4]) - cy
    mx, my = (x1 + 2.0, y1) if lying else (x1, y1 - 1.9)          # a bar beside the first pad
    lines(fp, L.BL_F_SilkS, 0.15, [(mx, my - 0.35), (mx, my + 0.35)] if lying else [(mx - 0.35, my), (mx + 0.35, my)])
    model(fp, 'DF40C-100DS_H' if lying else 'DF40C-100DS_V')
    fp.proto.attributes.description = f'DF40C-100DS as module connector {ref}; middle at x {cx:.2f}, y {cy:.2f} from the chip middle'
    save(fp, 3.4 if lying else -13.0)

fp = fp_new('CM5_Module_Outline_Holes')
for r in pads:
    if r[0] in ('H1', 'H2', 'H3', 'H4'):
        hole(fp, 1, float(r[3]), float(r[4]), float(r[5]), 4.5)
o1, o2 = ([float(v) for v in r[3:5]] for r in pads if r[0].startswith('OUTLINE'))
lines(fp, L.BL_F_Fab, 0.1, rect(o1[0], o1[1], o2[0], o2[1]))
lines(fp, L.BL_F_SilkS, 0.12, rect(o1[0], o1[1], o2[0], o2[1]))
model(fp, 'CM5_module_board')
fp.proto.attributes.description = 'CM5 module 41 x 56 mm and its four 2.6 mm holes; origin the chip middle. XA 20.98 8.13, XB -13.08 8.13, XJ 4.03 29.68'
save(fp, -24, 2)

# --- TI RPW0010A: land of the datasheet (p. 73), four L-shaped corner pads and two bars for IN and OUT
fp = fp_new('TI_RPW0010A')
for n, sx, sy in ((1, -1, -1), (4, -1, 1), (7, 1, 1), (10, 1, -1)):
    smd(fp, n, sx * 0.9, sy * 0.7, 0.6, 0.3)
    smd(fp, n, sx * 0.725, sy * 0.875, 0.25, 0.65)
for n, x, y in ((2, -0.9, -0.225), (3, -0.9, 0.225), (8, 0.9, 0.225), (9, 0.9, -0.225)):
    smd(fp, n, x, y, 0.6, 0.25)
smd(fp, 5, -0.25, 0, 0.3, 2.4)
smd(fp, 6, 0.25, 0, 0.3, 2.4)
lines(fp, L.BL_F_Fab, 0.1, rect(-1, -1, 1, 1))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-1.45, -1.45, 1.45, 1.45))
lines(fp, L.BL_F_SilkS, 0.12, [(-1.55, -0.95), (-1.55, -0.45)])
model(fp, 'TI_RPW0010A')
save(fp, -2.3, 2.3)

# --- TI RHL0014A (datasheet p. 45); the pad's two tongues top and bottom are part of pad 15
fp = fp_new('TI_RHL0014A')
for n, x in ((1, -0.75), (14, 0.75)):
    smd(fp, n, x, -1.65, 0.24, 0.6)
for n, x in ((7, -0.75), (8, 0.75)):
    smd(fp, n, x, 1.65, 0.24, 0.6)
for i in range(5):
    smd(fp, 2 + i, -1.65, -1.0 + 0.5 * i, 0.6, 0.24)
    smd(fp, 13 - i, 1.65, -1.0 + 0.5 * i, 0.6, 0.24)
smd(fp, 15, 0, 0, 2.05, 2.05, (L.BL_F_Cu, L.BL_F_Mask))
for x in (-0.275, 0.275):
    for y in (-1.45, 1.45):
        smd(fp, 15, x, y, 0.2, 0.95)
for x in (-0.52, 0.52):
    for y in (-0.52, 0.52):
        smd(fp, '', x, y, 0.85, 0.85, (L.BL_F_Paste,))
lines(fp, L.BL_F_Fab, 0.1, rect(-1.75, -1.75, 1.75, 1.75))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-2.2, -2.2, 2.2, 2.2))
lines(fp, L.BL_F_SilkS, 0.12, [(-1.9, -1.9), (-1.35, -1.9)])
model(fp, 'TI_RHL0014A')
save(fp, -3.0, 3.0)

# --- HDMI-A, XUNPU HDMI-001S (its drawing): 19 contacts, four shell slots; the mouth is at +y
fp = fp_new('HDMI_A_XUNPU_HDMI-001S_Horizontal')
for i in range(19):
    smd(fp, i + 1, 4.5 - 0.5 * i, 0, 0.3, 2.6)
for x in (-7.25, 7.25):
    hole(fp, 'SH', x, 0.76, (0.9, 2.7), (1.5, 3.3))
    hole(fp, 'SH', x, 6.72, (0.9, 1.7), (1.5, 2.3))
lines(fp, L.BL_F_Fab, 0.1, rect(-7.48, 0.5, 7.48, 11.1))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-8.25, -1.55, 8.25, 11.35))
lines(fp, L.BL_F_SilkS, 0.12, [(-7.6, 8.1), (-7.6, 11.2), (7.6, 11.2), (7.6, 8.1)])
lines(fp, L.BL_F_SilkS, 0.12, [(4.5, -2.1), (5.0, -1.7)])
model(fp, 'HDMI_A_XUNPU_HDMI-001S')
save(fp, -2.8, 5.0)

# --- M.2 E socket Lotes APCI0085: TE's footprint in KiCad has the same land; Lotes' right peg is 1.45, not 1.7
fp = client.get_library_footprint('Connector_PCBEdge:TE_M.2_E_2x38-1MP_P0.5mm', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'M.2_E_Lotes_APCI0085'
for p in fp.pads:
    if p.number == '' and p.position.x > 0:
        p.padstack.drill.diameter = at(1.6, 1.6)
        p.padstack.copper_layers[0].size = at(1.6, 1.6)
fp.items = [i for i in fp.items if not isinstance(i, Footprint3DModel)]
model(fp, 'M.2_E_Lotes_APCI0085')
client.save_library_footprint(fp)

# --- soldered nut M2.5: hole for its 4.09 spigot, ring for its 5.56 flange
fp = fp_new('SMT_Nut_M2.5x1.5_Sinhoo')
hole(fp, 1, 0, 0, 4.22, 6.2)
for x, y, w, h in ((0, -2.6, 2.6, 0.8), (0, 2.6, 2.6, 0.8), (-2.6, 0, 0.8, 2.6), (2.6, 0, 0.8, 2.6)):
    smd(fp, '', x, y, w, h, (L.BL_F_Paste,))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-3.35, -3.35, 3.35, 3.35))
model(fp, 'SMT_Nut_M2.5x1.5')
save(fp, -4.2)

# --- CR1220 holder Q&J CR1220-2 (its drawing): 1 is +
fp = fp_new('BatteryHolder_QJ_CR1220-2')
smd(fp, 1, 7.815, 0, 4.35, 2.3)
smd(fp, 2, -8.15, 0, 4.04, 2.3)
for x in (-3.75, 3.75):
    hole(fp, '', x, 0, 1.2, 1.2, plated=False)
lines(fp, L.BL_F_Fab, 0.1, rect(-7.4, -7.4, 7.4, 7.4))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-10.45, -7.65, 10.25, 7.65))
lines(fp, L.BL_F_SilkS, 0.12, [(-6.9, -1.7), (-6.9, -7.5), (6.9, -7.5), (6.9, -1.7)])
lines(fp, L.BL_F_SilkS, 0.12, [(-6.9, 1.7), (-6.9, 7.5), (6.9, 7.5), (6.9, 1.7)])
lines(fp, L.BL_F_SilkS, 0.15, [(8.0, -3.0), (9.2, -3.0)])
lines(fp, L.BL_F_SilkS, 0.15, [(8.6, -3.6), (8.6, -2.4)])
model(fp, 'CR1220_QJ_CR1220-2')
save(fp, -8.8, 3.0)

# --- microSD HRO TF-01A (its drawing): 1-8 the card's contacts, 9 the card switch, SH the shell; the card goes in from +y
fp = fp_new('microSD_HRO_TF-01A')
for i in range(9):
    smd(fp, i + 1, 4.4 - 1.1 * i, 0, 0.7, 1.3)
for x, y, h in ((-5.5, 0.85, 1.4), (9.18, 0.85, 1.4), (-5.5, 10.55, 2.0), (10.02, 10.55, 2.0)):
    smd(fp, 'SH', x, y, 1.2, h)
for x in (-2.69, 5.31):
    hole(fp, '', x, 10.83, 1.0, 1.0, plated=False)
lines(fp, L.BL_F_Fab, 0.1, rect(-5.2, 0.35, 9.6, 14.8))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-6.35, -0.9, 10.85, 15.05))
lines(fp, L.BL_F_SilkS, 0.12, [(-5.3, 2.0), (-5.3, 9.2)])
lines(fp, L.BL_F_SilkS, 0.12, [(9.7, 2.0), (9.7, 9.2)])
lines(fp, L.BL_F_SilkS, 0.12, [(-5.3, 11.9), (-5.3, 14.9), (9.7, 14.9), (9.7, 11.9)])
model(fp, 'microSD_HRO_TF-01A')
save(fp, -1.9, 6.0)

# --- the camera head's FFC socket Hirose FH34SRJ-22S-0.5SH (C2889325): land of its data sheet; contacts above and below, mouth at +y.
# Numbered as the Raspberry Pi counts the cable's wires with its contacts UP, away from this board: 1 left. Hirose's contact 1 is our 22.
fp = fp_new('FFC_22P_0.5mm_FH34SRJ_contacts-up')
for i in range(22):
    smd(fp, i + 1, -5.25 + 0.5 * i, 0, 0.3, 0.8)
for x in (-6.25, 6.25):
    smd(fp, 'MP', x, 2.5, 0.4, 0.8)
lines(fp, L.BL_F_Fab, 0.1, rect(-6.5, -0.77, 6.5, 3.03))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-6.75, -1.0, 6.75, 3.3))
for s in (-1, 1):
    lines(fp, L.BL_F_SilkS, 0.12, [(s * 5.75, -0.9), (s * 6.62, -0.9), (s * 6.62, 1.8)])
lines(fp, L.BL_F_SilkS, 0.12, [(-6.95, 0.0), (-7.45, -0.3), (-7.45, 0.3), (-6.95, 0.0)])
model(fp, 'FFC_22P_0.5mm_FH34SRJ')
save(fp, -2.0, 1.2)

# --- Keystone 5015 test loop and the SWD box header: KiCad's lands, our models
fp = client.get_library_footprint('TestPoint:TestPoint_Keystone_5015_Micro_Mini', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'TestPoint_Keystone_5015'
fp.items = [i for i in fp.items if not isinstance(i, Footprint3DModel)]
model(fp, 'Keystone_5015')
client.save_library_footprint(fp)

fp = client.get_library_footprint('Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD', pcb.api.document)
fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', 'BoxHeader_2x05_P1.27mm_SMD'
fp.items = [i for i in fp.items if isinstance(i, Pad)]
lines(fp, L.BL_F_Fab, 0.1, rect(-2.75, -6.325, 2.75, 6.325))
lines(fp, L.BL_F_CrtYd, 0.05, rect(-3.7, -6.6, 3.7, 6.6))
for s in (-1, 1):
    lines(fp, L.BL_F_SilkS, 0.12, [(-2.87, s * 3.3), (-2.87, s * 6.45), (2.87, s * 6.45), (2.87, s * 3.3)])
lines(fp, L.BL_F_SilkS, 0.12, [(-3.9, -3.1), (-4.4, -3.4), (-4.4, -2.8), (-3.9, -3.1)])
model(fp, 'BoxHeader_2x05_P1.27mm_SMD')
save(fp, -7.6)

# --- KiCad's lands for the MCU and the tact switch, with our models: KiCad's do not exist
for source, name, shape in (('Package_DFN_QFN:QFN-28_4x4mm_P0.5mm', 'ST_UFQFPN-28_4x4mm_P0.5mm', 'QFN-28_4x4x0.55'),
                            ('Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A', 'SW_Push_XKB_TS-1187A', 'SW_XKB_TS-1187A')):
    fp = client.get_library_footprint(source, pcb.api.document)
    fp.proto.id.library_nickname, fp.proto.id.entry_name = 'wcam', name
    fp.items = [i for i in fp.items if not isinstance(i, Footprint3DModel)]
    model(fp, shape)
    client.save_library_footprint(fp)
