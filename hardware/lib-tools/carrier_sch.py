# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Draws the carrier board's schematic, sheet by sheet, from `docs/carrier-board.md` and `docs/power.md` 3 and 5.
In hardware/carrier: `kc py ../lib-tools/carrier_sch.py` (skill `kicad`), after `carrier_lib.py`. Each sheet is drawn
once, when it is not there yet: to draw one anew, remove its sheet symbol first. Once the design has been edited by hand
it is the truth, and this only how it began. `check_carrier.py` checks it."""
import csv
import os

import kipy.common_types as ct
from kicad_agent.schematic import SPIN, vec
from kipy.proto.common.types import enums_pb2 as enums
from kipy.proto.schematic.schematic_types_pb2 import SheetSide
from kipy.geometry import Vector2
from kipy.schematic_types import SchematicText, SheetPin, SheetSymbol

repo = os.path.dirname(os.path.dirname(os.path.dirname(session.project)))


def G(v):
    return round(round(v / 1.27) * 1.27, 2)


def P(x, y):
    """On the 1.27 mm grid."""
    return (G(x), G(y))


def add(p, dx, dy):
    return (round(p[0] + dx, 2), round(p[1] + dy, 2))


# ---------------------------------------------------------------- what the parts are
R04, C04, C06, C08, C12 = ('Resistor_SMD:R_0402_1005Metric', 'Capacitor_SMD:C_0402_1005Metric', 'Capacitor_SMD:C_0603_1608Metric',
                           'Capacitor_SMD:C_0805_2012Metric', 'Capacitor_SMD:C_1206_3216Metric')
RES = {'0': 'C17168', '47': 'C25118', '100': 'C25076', '665': 'C25129', '750': 'C966737', '1k': 'C11702', '1.1k': 'C25860', '4.7k': 'C25900',
       '5.1k': 'C25905', '10k': 'C25744', '31.6k': 'C2998091', '33k': 'C25779', '36.5k': 'C25887', '41.2k': 'C2998053', '51.1k': 'C11629',
       '52.3k': 'C26982', '100k': 'C25741', '124k': 'C2933070', '178k': 'C324878', '226k': 'C100317', '267k': 'C270622', '330': 'C25104', '330k': 'C25778',
       '470k': 'C25790', '1M': 'C26083', '10k 0.1%': 'C190095', '29.4k 0.1%': 'C852690', '35.7k 0.1%': 'C2681604', '46.4k 0.1%': 'C2683025'}
CAP = {'12p C0G': (C04, 'C1547'), '22p C0G': (C04, 'C1555'), '47p C0G': (C04, 'C1567'), '2.2n 50V': (C04, 'C1531'), '3.3n 50V': (C04, 'C26404'),
       '10n 50V': (C04, 'C15195'), '22n 50V': (C04, 'C1532'), '100n 50V': (C04, 'C307331'), '100n 16V': (C04, 'C1525'),
       '1u 25V': (C04, 'C52923'), '1u 50V': (C06, 'C15849'), '4.7u 10V': (C04, 'C23733'), '4.7u 35V': (C06, 'C307467'),
       '10u 10V': (C06, 'C19702'), '10u 50V': (C12, 'C13585'), '22u 25V': (C08, 'C45783')}


def res(value, **kw):
    return dict(lib='Device:R', value=value, footprint=R04, LCSC=RES[value.removesuffix(' 1%')], **kw)


def cap(value, **kw):
    return dict(lib='Device:C', value=value, footprint=CAP[value][0], LCSC=CAP[value][1], **kw)


def cpol(value, footprint, lcsc):
    return dict(lib='Device:C_Polarized', value=value, footprint=footprint, LCSC=lcsc)


POLY330 = cpol('330u 6.3V 15mR', 'Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D', 'C116744')
POLY220 = cpol('220u 16V polymer', 'Capacitor_SMD:CP_Elec_6.3x7.7', 'C46550461')
EFUSE = dict(lib='wcam:TPS259470A', value='TPS259470ARPWR', footprint='wcam:TI_RPW0010A', LCSC='C3662799')


# ---------------------------------------------------------------- drawing
def part(e, at, lib, angle=0, dnp=False, **kw):
    q = e.place(lib, at=P(*at), angle=angle, **kw)
    if dnp:
        e.set(q, dnp=True)
    return q


def net(e, name, pin, stub=2.54):
    """A pin's net: a label, the ground symbol, or (None) a no-connect."""
    if name is None:
        e.no_connect(pin)
    elif name == 'GND' and pin.out == (0, 1):
        e.power('GND', pin)
    elif name == 'GND' and pin.out in ((1, 0), (-1, 0)):
        corner = add(pin.at, pin.out[0] * stub, 0)
        e.wire(pin, corner)
        e.wire(corner, add(corner, 0, 2.54))
        e.power('GND', add(corner, 0, 2.54))
    else:
        e.label(name, pin, kind='global', stub=stub)


def lab(e, name, at, way=(-1, 0), kind='global'):
    """A label on a wire's end, its words away from the wire."""
    item = e.label(name, at, kind=kind, stub=0)
    item.spin_style = SPIN[way]
    e.update(item, e.scope)


def vert(e, at, a, b, stub=0, **kw):
    """A two-pin part, upright, net a above, net b below."""
    p = part(e, at, **kw)
    for name, pin in ((a, p.pin(1)), (b, p.pin(2))):
        if name is not None:
            net(e, name, pin, stub or 2.54)
    return p


def flat(e, at, a, b, stub=2.54, **kw):
    """A two-pin part lying, pin 1 left."""
    p = part(e, at, angle=90, **kw)
    for name, pin in ((a, p.pin(1)), (b, p.pin(2))):
        if name is not None:
            net(e, name, pin, stub)
    return p


def note(e, at, text, size=1.27, bold=False):
    for i, line in enumerate(text.split('\n')):
        t = SchematicText()
        t.value = line
        t.position = vec(P(at[0], at[1] + i * 2.0 * size))
        a = t.text.attributes
        a.size = Vector2.from_xy(round(size * 1e6), round(size * 1e6))
        a.horizontal_alignment, a.vertical_alignment, a.bold = enums.HA_LEFT, enums.VA_CENTER, bold
        e.create(t)


def title(e, at, name, purpose):
    note(e, at, name, 2.54, True)
    note(e, (at[0], at[1] + 4.5), purpose)


def flag(e, name, at):
    at = P(*at)
    end = add(at, 7.62, 0)
    e.wire(at, end)
    if name != 'GND':
        lab(e, name, at)
    e.power('PWR_FLAG', end)


def page(name, size=None):
    n = next(s[0] for s in sch.sheets() if s[1] == name)
    if size:
        scope = sch.api.for_sheet(sch.sheet(n))
        p = scope.get_page_settings()
        p.page_size = ct.PageSize.Value(size)
        scope.set_page_settings(p)
    return n


def sheet_symbol(name, file, at, size, left=(), right=()):
    s = SheetSymbol()
    s.position, s.size = vec(P(*at)), vec(P(*size))
    s.name_field.text.value, s.filename_field.text.value = name, file
    pins = []
    for names, side, x in (left, SheetSide.SHS_LEFT, at[0]), (right, SheetSide.SHS_RIGHT, at[0] + size[0]):
        for i, text in enumerate(names):
            pin = SheetPin()
            pin.text.value, pin.side, pin.position = text, side, vec(P(x, at[1] + 5.08 + 5.08 * i))
            pins.append(pin)
    s.pins = pins
    for field, dy in (s.name_field, -1.27), (s.filename_field, size[1] + 1.27):
        field.visible = True
        field.text.position = vec((P(*at)[0], round(P(*at)[1] + dy, 2)))
        attrs = field.text.attributes
        attrs.size = Vector2.from_xy(1270000, 1270000)
        attrs.horizontal_alignment, attrs.vertical_alignment = enums.HA_LEFT, enums.VA_BOTTOM if dy < 0 else enums.VA_TOP
    return s


def have():
    return {s[1] for s in sch.sheets()}


def one_sheet(name, file, at, size, purpose, parent=1):
    with sch.edit(f'Sheet {name}', sheet=parent) as e:
        e.create(sheet_symbol(name, file, at, (63.5, 17.78)))
        note(e, (at[0], at[1] + 22.86), purpose)
    return page(name, size)


# ---------------------------------------------------------------- root
SHEETS = [  # name, file, place on the root, paper, purpose
    ('Inputs', 'inputs.kicad_sch', (25.4, 55.88), 'PS_A3', 'J1, J2; three eFuses onto BUS; bus capacitors; 3V3_MCU'),
    ('Converters', 'converters.kicad_sch', (116.84, 55.88), 'PS_A2', 'VM, 5V, 3V3W, 2V2; rail eFuses; clock gates'),
    ('PowerMCU', 'mcu.kicad_sch', (208.28, 55.88), 'PS_A3', 'STM32G031: rails, currents, button, SWD'),
    ('Module', 'module.kicad_sch', (25.4, 106.68), 'PS_A2', 'the module\'s socket; Ethernet, console, keys'),
    ('USB_HDMI', 'usb_hdmi.kicad_sch', (116.84, 106.68), 'PS_A3', 'HDMI to the screen; USB hub and ports'),
    ('Wireless_SD_RTC', 'wireless.kicad_sch', (208.28, 106.68), 'PS_A3', 'M.2 Wi-Fi, microSD, clock chip'),
    ('Array_Test', 'array_test.kicad_sch', (25.4, 157.48), 'PS_A3', 'array connector, test points, holes, marks')]

if 'Inputs' not in have():
    with sch.edit('Title of the carrier', sheet=1) as e:
        title(e, (25.4, 25.4), 'whisper-cam carrier board',
              'Schematic of docs/carrier-board.md and docs/power.md 3, 5. Not built, nothing measured.')
        note(e, (25.4, 36.83), 'Power: J1 batteries A, B and J2 USB-C 9 V -> three eFuses -> BUS -> VM (module), 5V (array, screen, USB),\n'
             '3V3W (Wi-Fi), 2V2 (array). MCU, always on: enables, currents, converter clock. Module: XA, XB, XJ.\n'
             'Off this board: port board (USB-C, HUSB238, TVS, USBLC6) on J2, contact board (contacts, 7 A fuses) on J1.')
for name, file, at, size, purpose in SHEETS:
    if name not in have():
        one_sheet(name, file, at, size, purpose)


# ---------------------------------------------------------------- inputs
def efuse(e, X, Y, ref, k, supply, usb):
    """One input channel. k: A, B, U."""
    at = lambda dx, dy: P(X + dx, Y + dy)
    u = part(e, (X, Y), ref=f'U1{ref}', **EFUSE)
    left, inp = at(-86.36, -7.62), u.pin('IN')
    e.wire(left, inp.at)
    lab(e, supply, left)
    for i, (dx, value) in enumerate(((-73.66, '1u 50V'), (-58.42, '100n 50V'))):
        c = part(e, (X + dx, Y - 3.81), ref=f'C1{ref}{i + 1}', **cap(value))
        e.power('GND', c.pin(2))
    top = part(e, (X - 40.64, Y - 3.81), ref=f'R1{ref}1', **res('1M 1%'))
    low = part(e, (X - 40.64, Y + 3.81), ref=f'R1{ref}2', **res('178k 1%' if usb else '226k 1%'))
    e.power('GND', low.pin(2))
    e.wire(at(-40.64, 0), u.pin('EN/UVLO').at)
    e.wire(at(-40.64, 0), at(-45.72, 0))
    lab(e, f'EN{k}', at(-45.72, 0))
    flat(e, (X - 55.88, Y + 12.7), f'OFF_{k}', f'EN{k}', ref=f'R1{ref}3', **res('33k'))
    if usb:
        e.label('OVLOU', u.pin('OVLO'), kind='global', stub=2.54)
        vert(e, (X + 68.58, Y - 3.81), 'VBUS', None, ref=f'R1{ref}6', **res('1M 1%'))
        vert(e, (X + 68.58, Y + 3.81), None, 'GND', ref=f'R1{ref}7', **res('124k 1%'))
        e.label('OVLOU', at(68.58, 0), kind='global', stub=0)
        e.wire(u.pin('ITIMER'), at(-27.94, 10.16))
        c = part(e, (X - 27.94, Y + 13.97), ref=f'C1{ref}4', **cap('22n 50V'))
        e.power('GND', c.pin(2))
    else:
        corner = at(-20.32, 5.08)
        e.wire(u.pin('OVLO').at, corner)
        e.power('GND', corner)
        e.no_connect(u.pin('ITIMER'))
    e.power('GND', u.pin('GND'))
    e.wire(u.pin('OUT').at, at(40.64, -7.62))
    e.label('BUS', at(40.64, -7.62), kind='global')
    e.label(f'FLT{k}', u.pin('FLT'), kind='global', stub=2.54)
    e.label(f'AUXOFF{k}', u.pin('AUXOFF'), kind='global', stub=2.54)
    e.wire(u.pin('ILM').at, at(27.94, 0))
    r = part(e, (X + 27.94, Y + 3.81), ref=f'R1{ref}4', **res('1.1k' if usb else '665'))
    e.power('GND', r.pin(2))
    r = part(e, (X + 38.1, Y), angle=90, ref=f'R1{ref}5', **res('100k'))
    e.wire(at(27.94, 0), r.pin(1).at)
    e.label(f'IM{k}', r.pin(2), kind='global', stub=2.54)
    e.wire(u.pin('DVDT').at, at(20.32, 10.16))
    c = part(e, (X + 20.32, Y + 13.97), ref=f'C1{ref}3', **cap('2.2n 50V'))
    e.power('GND', c.pin(2))


n = page('Inputs')
if not sch.parts(n):
    with sch.edit('Input eFuses', sheet=n) as e:
        title(e, (93.98, 15.24), 'Inputs: three TPS259470A onto BUS (6-9.5 V)', 'Backflow blocked: the highest source feeds, equal ones share. MCU switches a channel off by 33k on EN.')
        note(e, (96.52, 30.48), 'Battery A: on 6.3-6.75 V, off 5.7-6.15 V; 5.0 A (4.5-5.5). ILM 100k and resistor at the pin, under 50 pF.')
        efuse(e, 198.12, 50.8, '1', 'A', 'BATA', False)
        note(e, (96.52, 93.98), 'Battery B: as A.')
        efuse(e, 198.12, 114.3, '2', 'B', 'BATB', False)
        note(e, (96.52, 157.48), 'USB-C 9 V: on 7.7-8.2 V, off 7.0-7.5 V; OVLO off 10.5-11.3 V, back at 9.6 or more; 3.0 A (2.7-3.3); 22n: 18 ms of 2x limit.')
        efuse(e, 198.12, 177.8, '3', 'U', 'VBUS', True)
    with sch.edit('Connectors to the two small boards, bus, always-on', sheet=n) as e:
        note(e, (17.78, 43.18), 'J1 contact board (A+, GND, B+), 3 A a pin')
        j = part(e, (43.18, 60.96), 'Connector_Generic:Conn_01x08', mirror='y', ref='J1', value='S8B-XH-A: contact board',
                 footprint='Connector_JST:JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal', LCSC='C157914')
        for i, name in enumerate('BATA BATA GND GND GND GND BATB BATB'.split()):
            e.label(name, j.pin(i + 1), kind='global', stub=5.08)
        note(e, (17.78, 109.22), 'J2 port board: USB-C, HUSB238, TVS, USBLC6; 1 A a pin')
        j = part(e, (43.18, 129.54), 'Connector_Generic:Conn_01x10', mirror='y', ref='J2', value='SM10B-GHS-TB: port board',
                 footprint='Connector_JST:JST_GH_SM10B-GHS-TB_1x10-1MP_P1.25mm_Horizontal', LCSC='C2683602')
        for i, name in enumerate('VBUS VBUS VBUS GND GND GND USB_OTG_DM USB_OTG_DP SCL_PD SDA_PD'.split()):
            e.label(name, j.pin(i + 1), kind='global', stub=5.08)
        c = vert(e, (43.18, 167.64), 'VBUS', 'GND', ref='C141', **cap('4.7u 35V'))
        note(e, (25.4, 182.88), 'At VBUS (power.md 3). The SMBJ16A is on the port board.')
        note(e, (337.82, 25.4), 'BUS: 440 uF, takes a source pulled under 4 A')
        for i, ref in enumerate(('C101', 'C102')):
            vert(e, (345.44 + i * 17.78, 40.64), 'BUS', 'GND', ref=ref, **POLY220)
        for i, name in enumerate(('BATA', 'BATB', 'VBUS', 'BUS', 'AON')):
            flag(e, name, (345.44, 63.5 + i * 10.16))
        at = P(378.46, 63.5)
        e.wire(at, add(at, 0, 5.08))
        e.power('PWR_FLAG', at)
        e.power('GND', add(at, 0, 5.08))
    with sch.edit('Always-on supply', sheet=n) as e:
        note(e, (96.52, 223.52), 'Always on: 3V3_MCU from A, B and VBUS, whichever is highest (HT7533-1, 30 V in, 2.5 uA; 3 %).')
        d = part(e, (127.0, 243.84), 'Diode:BAT54C', ref='D101', value='BAT54C', LCSC='C916424')
        net(e, 'BATA', d.pin(1)), net(e, 'BATB', d.pin(2)), net(e, 'AON', d.pin(3), 5.08)
        d = part(e, (177.8, 243.84), 'Diode:BAT54C', ref='D102', value='BAT54C', LCSC='C916424')
        net(e, 'VBUS', d.pin(1)), e.no_connect(d.pin(2)), net(e, 'AON', d.pin(3), 5.08)
        u = part(e, (248.92, 243.84), 'Regulator_Linear:HT75xx-1-SOT89', ref='U101', value='HT7533-1', LCSC='C14289')
        e.power('GND', u.pin('GND'))
        net(e, 'AON', u.pin('VIN'), 15.24)
        net(e, '3V3_MCU', u.pin('VOUT'), 15.24)
        vert(e, (218.44, 243.84), 'AON', 'GND', ref='C142', **cap('1u 50V'))
        vert(e, (284.48, 243.84), '3V3_MCU', 'GND', ref='C143', **cap('10u 10V'))


# ---------------------------------------------------------------- the buck cell and the converters
def port(e, name, at, out):
    lab(e, name, P(*at), (out, 0), 'hierarchical')


n = page('Converters')
for i, (name, what) in enumerate((('Buck_VM', 'VM 4.10 V'), ('Buck_5V', '5 V: 4.98 V'), ('Buck_3V3W', '3V3W 3.33 V'))):
    if name not in have():
        with sch.edit(f'Sheet {name}', sheet=n) as e:
            e.create(sheet_symbol(name, 'buck.kicad_sch', (220.98, 40.64 + i * 93.98), (38.1, 25.4), ('EN', 'CLK'), ('VOUT', 'FB', 'PG')))
        page(name, 'PS_A4')

b = page('Buck_VM')
if not sch.parts(b):
    with sch.edit('TPS54620 cell, used three times', sheet=b) as e:
        X, Y = 139.7, 88.9
        at = lambda dx, dy: P(X + dx, Y + dy)
        title(e, (25.4, 20.32), 'Buck cell: TPS54620, 6 A (used for VM, 5V, 3V3W)', 'Feedback divider and output eFuse: on the parent sheet. Loop: power.md 3.')
        note(e, (25.4, 157.48), 'Layout: input capacitors, PVIN and GND in one tight loop, ground unbroken below; feedback from the output capacitors.\n'
             '2.2 uH FXL0630-2R2 (9.5 A), 0.6-1.2 A p-p. 920 kHz +-17 % on the 51.1k without a clock; 914 kHz from the MCU.\n'
             'SS 22n: 8 ms. EN floats = on: 100k down holds it off (its 1.2 uA make 0.12 V of it).')
        u = part(e, (X, Y), 'wcam:TPS54620RGY', ref='U301', value='TPS54620RGYR', LCSC='C29438')
        pin = lambda n: u.pin(str(n))
        rail = at(-101.6, -12.7)
        e.wire(rail, pin(4).at)
        lab(e, 'BUS', rail)
        tie = at(-17.78, -12.7)
        e.wire(pin(5).at, at(-17.78, -10.16))
        e.wire(pin(6).at, at(-17.78, -5.08))
        e.wire(tie, at(-17.78, -10.16), at(-17.78, -5.08))
        for i, (dx, value) in enumerate(((-88.9, '10u 50V'), (-71.12, '10u 50V'), (-53.34, '100n 50V'), (-35.56, '100n 50V'))):
            c = part(e, (X + dx, Y - 8.89), ref=f'C30{i + 1}', **cap(value))
            e.power('GND', c.pin(2))
        note(e, (43.18, 64.77), 'PVIN: 2x10u + 100n; VIN: 100n')
        e.wire(pin(10).at, at(-48.26, 0))
        port(e, 'EN', (X - 48.26, Y), -1)
        r = part(e, (X - 40.64, Y + 3.81), ref='R301', **res('100k'))
        e.power('GND', r.pin(2))
        e.wire(pin(9).at, at(-20.32, 5.08))
        c = part(e, (X - 20.32, Y + 8.89), ref='C305', **cap('22n 50V'))
        e.power('GND', c.pin(2))
        e.wire(pin(1).at, at(-48.26, 17.78))
        port(e, 'CLK', (X - 48.26, Y + 17.78), -1)
        r = part(e, (X - 30.48, Y + 21.59), ref='R302', **res('51.1k'))
        e.power('GND', r.pin(2))
        for k, dx in ((2, -5.08), (3, 0), (15, 5.08)):
            e.power('GND', pin(k))
        boot = part(e, (X + 22.86, Y - 8.89), ref='C306', **cap('100n 50V'))
        e.wire(pin(13).at, boot.pin(1).at)
        e.wire(pin(11).at, at(17.78, -7.62), at(17.78, -5.08))
        e.wire(pin(12).at, boot.pin(2).at)
        coil = part(e, (X + 35.56, Y - 5.08), 'Device:L', angle=90, ref='L301', value='2.2u 9.5A',
                    footprint='Inductor_SMD:L_Changjiang_FXL0630', LCSC='C167218')
        e.wire(boot.pin(2).at, coil.pin(1).at)
        e.wire(coil.pin(2).at, at(101.6, -5.08))
        port(e, 'VOUT', (X + 101.6, Y - 5.08), 1)
        for i, dx in enumerate((48.26, 66.04, 83.82)):
            c = part(e, (X + dx, Y - 1.27), ref=f'C30{7 + i}', **cap('22u 25V'))
            e.power('GND', c.pin(2))
        e.wire(pin(7).at, at(22.86, 2.54))
        port(e, 'FB', (X + 22.86, Y + 2.54), 1)
        e.wire(pin(14).at, at(22.86, 7.62))
        port(e, 'PG', (X + 22.86, Y + 7.62), 1)
        e.wire(pin(8).at, at(43.18, 12.7))
        r = part(e, (X + 30.48, Y + 16.51), ref='R303', **res('5.1k'))
        c = part(e, (X + 30.48, Y + 24.13), ref='C310', **cap('10n 50V'))
        e.power('GND', c.pin(2))
        c = part(e, (X + 43.18, Y + 16.51), ref='C311', **cap('47p C0G'))
        e.power('GND', c.pin(2))
if any(q.ref.endswith('?') for s in ('Buck_5V', 'Buck_3V3W') for q in sch.parts(page(s))):
    # the three uses of the cell: C3xx, C4xx, C5xx, the same last digits for the same part
    sch.annotate(page('Buck_VM'), page('Buck_5V'), page('Buck_3V3W'), by_use=100, dry=False)
    first = {(q.at, q.ref[0]): int(q.ref[1:]) for q in sch.parts(page('Buck_VM'))}
    for sheet, hundred in (('Buck_5V', 400), ('Buck_3V3W', 500)):
        m = page(sheet)
        with sch.edit(f'Numbers of {sheet} out of the way', sheet=m) as e:
            for i, q in enumerate(sch.parts(m)):
                e.set(q, new_ref=f'{q.ref[0]}{hundred + 9000 + i}')
        with sch.edit(f'Numbers of {sheet}', sheet=m) as e:
            for q in sch.parts(m):
                e.set(q, new_ref=f'{q.ref[0]}{hundred + first[q.at, q.ref[0]] % 100}')


def rail_efuse(e, X, Y, unit, ref, k, inp, out, top, link):
    """Behind a converter: OVLO divider top / 10k; `link`: VM's second solder link."""
    at = lambda dx, dy: P(X + dx, Y + dy)
    u = part(e, (X, Y), ref=unit, **EFUSE)
    left = at(-93.98, -7.62)
    e.wire(left, u.pin('IN').at)
    lab(e, inp, left)
    c = part(e, (X - 83.82, Y - 3.81), ref=f'C{ref}1', **cap('100n 50V'))
    e.power('GND', c.pin(2))
    r = part(e, (X - 40.64, Y - 3.81), ref=f'R{ref}1', **res('470k'))
    e.wire(r.pin(2).at, u.pin('EN/UVLO').at)
    r = part(e, (X - 55.88, Y - 3.81), ref=f'R{ref}2', **res(top))
    e.wire(r.pin(2).at, at(-55.88, 5.08), u.pin('OVLO').at)
    e.label(f'OVLO{k}', at(-33.02, 5.08), kind='local', stub=0)
    low = part(e, (X - 55.88, Y + 8.89), ref=f'R{ref}3', **res('10k 0.1%'))
    e.power('GND', low.pin(2))
    if link:
        jp = part(e, (X - 71.12, Y + 10.16), 'Jumper:SolderJumper_2_Open', angle=90, ref='JP202', value='VM 5V: OVLO',
                  footprint='Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm')
        e.set(jp, in_bom=False)
        ends = sorted((jp.pin(1), jp.pin(2)), key=lambda q: q.at[1])
        e.wire(at(-55.88, 5.08), at(-71.12, 5.08))
        r = part(e, (X - 71.12, Y + 19.05), ref=f'R{ref}6', **res('46.4k 0.1%'))
        e.wire(ends[1].at, r.pin(1).at)
        e.power('GND', r.pin(2))
        note(e, (X - 93.98, Y + 27.94), 'Solder link OPEN: cuts at 4.65-4.83 V. CLOSED (VM at 5 V, with JP201): 5.39-5.62 V.')
    e.no_connect(u.pin('ITIMER'))
    e.power('GND', u.pin('GND'))
    e.wire(u.pin('OUT').at, at(40.64, -7.62))
    e.label(out, at(40.64, -7.62), kind='global')
    e.label(f'FLT{k}', u.pin('FLT'), kind='global', stub=2.54)
    e.label('RAIL_FLT', u.pin('AUXOFF'), kind='global', stub=2.54)
    e.wire(u.pin('ILM').at, at(27.94, 0))
    r = part(e, (X + 27.94, Y + 3.81), ref=f'R{ref}4', **res('750'))
    e.power('GND', r.pin(2))
    r = part(e, (X + 38.1, Y), angle=90, ref=f'R{ref}5', **res('100k'))
    e.wire(at(27.94, 0), r.pin(1).at)
    e.label(f'ILM{k}', r.pin(2), kind='global', stub=2.54)
    e.wire(u.pin('DVDT').at, at(20.32, 10.16))
    c = part(e, (X + 20.32, Y + 13.97), ref=f'C{ref}2', **cap('3.3n 50V'))
    e.power('GND', c.pin(2))
    for i, dx in enumerate((60.96, 86.36)[:2 if link else 1]):
        vert(e, (X + dx, Y + 7.62), out, 'GND', ref=f'C{ref}{3 + i}', **POLY330)


if not sch.parts(n):
    with sch.edit('Converters: enables, clocks, feedback', sheet=n) as e:
        title(e, (25.4, 15.24), 'Converters: three equal TPS54620 cells on one clock, two rail eFuses, 2.2 V',
              'EN of VM and 5V from the MCU, of 3V3W from the module (XJ 24, 1.8 V) through 1k. The clock comes on before the first EN and stays.')
        cells = ((0, 'ENM', 'CLKM', 'CONVM', 'FBM', 'PGM', '41.2k 1%', 'VM: 0.8 V x (1 + 41.2/10) = 4.10 V.\nWith JP201 closed (36.5k beside 10k): 5.00 V.'),
                 (1, 'EN5', 'CLK5', 'CONV5', 'FB5', 'PG5', '52.3k 1%', '5V: 4.98 V'),
                 (2, 'ENW', 'CLKW', '3V3W', 'FBW', 'PGW', '31.6k 1%', '3V3W: 3.33 V; Wi-Fi card, 1 A peak. EN wants 1.26 V at most.'))
        for i, en, clk, out, fb, pg, top, words in cells:
            y = G(40.64 + i * 93.98)
            for k, name in enumerate((en, clk)):
                e.wire(P(220.98, y + 5.08 + 5.08 * k), P(215.9, y + 5.08 + 5.08 * k))
                lab(e, name, P(215.9, y + 5.08 + 5.08 * k))
            for k, name in enumerate((out, fb, pg)):
                e.wire(P(259.08, y + 5.08 + 5.08 * k), P(264.16, y + 5.08 + 5.08 * k))
                e.label(name, P(264.16, y + 5.08 + 5.08 * k), kind='global', stub=0)
            vert(e, (304.8, y + 7.62), out, None, ref=f'R2{i}1', **res(top))
            low = vert(e, (304.8, y + 15.24), None, 'GND', ref=f'R2{i}2', **res('10k'))
            e.label(fb, P(304.8, y + 11.43), kind='global', stub=0)
            note(e, (220.98, y - 7.62), words)
        y = G(40.64)
        jp = part(e, (327.66, y + 16.51), 'Jumper:SolderJumper_2_Open', angle=90, ref='JP201', value='VM 5V: FB',
                  footprint='Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm')
        e.set(jp, in_bom=False)
        ends = sorted((jp.pin(1), jp.pin(2)), key=lambda q: q.at[1])
        e.label('FBM', ends[0], kind='global', stub=2.54)
        r = part(e, (327.66, y + 29.21), ref='R203', **res('36.5k 1%'))
        e.wire(ends[1].at, r.pin(1).at)
        e.power('GND', r.pin(2))
        note(e, (340.36, y + 19.05), 'Both links or none:\nJP201 here, JP202 at U201.')
        flat(e, (187.96, 40.64 + 2 * 93.98 + 5.08), 'WIFI_PWR_EN', 'ENW', ref='R223', **res('1k'))
        for i, name in enumerate(('CONVM', 'CONV5', '3V3W', 'VM', '5V', '2V2')):
            flag(e, name, (25.4 + i * 30.48, 269.24))
        note(e, (25.4, 259.08), 'Power flags: these rails come through a coil or an eFuse.')
    with sch.edit('Clock gates', sheet=n) as e:
        note(e, (25.4, 40.64), 'One clock for the three: PB3 (914 kHz) through a gate each; PC15 low = gates on.')
        for unit, out in ((1, 'CLKM'), (2, 'CLK5'), (3, 'CLKW'), (4, None)):
            u = part(e, (101.6, 33.02 + unit * 35.56), '74xx:74LVC125', unit=unit, ref='U203', value='74LVC125APW',
                     footprint='Package_SO:TSSOP-14_4.4x5mm_P0.65mm', LCSC='C6059')
            enable, a, y = {1: '123', 2: '456', 3: ('10', '9', '8'), 4: ('13', '12', '11')}[unit]
            if out:
                net(e, 'CLK914', u.pin(a), 5.08)
                net(e, out, u.pin(y), 5.08)
                net(e, 'CLK_OEn', u.pin(enable), 2.54)
            else:
                e.no_connect(u.pin(y))
                e.label('3V3_MCU', u.pin(enable), kind='global', stub=2.54)
                corner = add(u.pin(a).at, -5.08, 0)
                e.wire(u.pin(a), corner)
                e.power('GND', corner)
        u = part(e, (152.4, 96.52), '74xx:74LVC125', unit=5, ref='U203', value='74LVC125APW',
                 footprint='Package_SO:TSSOP-14_4.4x5mm_P0.65mm', LCSC='C6059')
        net(e, '3V3_MCU', u.pin('14')), e.power('GND', u.pin('7'))
        vert(e, (172.72, 96.52), '3V3_MCU', 'GND', ref='C230', **cap('100n 16V'))
        vert(e, (45.72, 76.2), '3V3_MCU', 'CLK_OEn', ref='R233', **res('100k'))
    with sch.edit('Rail eFuses', sheet=n) as e:
        note(e, (391.16, 30.48), 'Rail eFuses: a converter failing short is cut off. 4.45 A (4.0-4.8). OVLO and 10k: both 0.1 %.\n'
             'No TVS on the rails, on purpose (power.md 3).')
        rail_efuse(e, 492.76, 66.04, 'U201', 25, 'VM', 'CONVM', 'VM', '29.4k 0.1%', True)
        note(e, (391.16, 162.56), '5V: cuts at 5.40-5.60 V.')
        rail_efuse(e, 492.76, 180.34, 'U202', 26, '5', 'CONV5', '5V', '35.7k 0.1%', False)
    with sch.edit('2.2 V for the array', sheet=n) as e:
        note(e, (81.28, 320.04), '2V2 for the array\'s regulators: TPS62A02A, forced PWM 2.4 MHz, 0.6 V x (1 + 267/100) = 2.20 V. EN to IN.')
        u = part(e, (152.4, 350.52), 'Regulator_Switching:TPS62A02APDDC', ref='U204', value='TPS62A02APDDCR',
                 footprint='Package_TO_SOT_SMD:TSOT-23-6', LCSC='C25687169')
        e.wire(u.pin('VIN').at, P(116.84, 347.98))
        lab(e, '5V', P(116.84, 347.98))
        e.wire(u.pin('EN').at, P(139.7, 350.52), P(139.7, 347.98))
        c = part(e, (127.0, 351.79), ref='C241', **cap('10u 10V'))
        e.power('GND', c.pin(2))
        e.power('GND', u.pin('GND'))
        e.no_connect(u.pin('PG'))
        coil = part(e, (172.72, 347.98), 'Device:L', angle=90, ref='L201', value='1u 12A',
                    footprint='Inductor_SMD:L_Changjiang_FXL0630', LCSC='C167216')
        e.wire(u.pin('SW').at, coil.pin(1).at)
        e.wire(coil.pin(2).at, P(223.52, 347.98))
        e.label('2V2', P(223.52, 347.98), kind='global')
        for i, x in enumerate((190.5, 205.74)):
            c = part(e, (x, 351.79), ref=f'C24{2 + i}', **cap('22u 25V'))
            e.power('GND', c.pin(2))
        e.label('FB22', u.pin('FB'), kind='global', stub=2.54)
        vert(e, (248.92, 347.98), '2V2', None, ref='R241', **res('267k'))
        vert(e, (248.92, 355.6), None, 'GND', ref='R242', **res('100k'))
        e.label('FB22', P(248.92, 351.79), kind='global', stub=0)


# ---------------------------------------------------------------- power MCU
n = page('PowerMCU')
if not sch.parts(n):
    with sch.edit('Power MCU', sheet=n) as e:
        title(e, (25.4, 15.24), 'Power microcontroller STM32G031G8U6 (power.md 5)',
              'Always on, Stop 1 when off. Reset or no program: inputs on, converters off.')
        u = part(e, (190.5, 106.68), 'MCU_ST_STM32G0:STM32G031G8Ux', ref='U601', value='STM32G031G8U6',
                 footprint='wcam:ST_UFQFPN-28_4x4mm_P0.5mm', LCSC='C432211')
        nets = {1: 'RAIL_FLT', 2: 'CLK_OEn', 5: 'NRST', 6: 'BTN_MCU', 7: 'IMA', 8: 'UART_TX_MCU', 9: 'UART_RX_MCU', 10: 'VSA', 11: 'VSB', 12: 'VSU',
                13: 'HOST_ON', 14: 'IMB', 15: 'IMU', 16: 'OFF_B', 17: 'OFF_A', 18: 'LED_R', 19: 'LED_G', 20: 'SWDIO', 21: 'SWCLK', 22: 'OFF_U',
                23: 'CLK914', 24: 'PWRKEY', 25: 'ENM', 26: 'SCL', 27: 'SDA', 28: 'EN5'}
        for q in u.pins:
            if int(q.number) in nets:
                e.label(nets[int(q.number)], q, kind='global', stub=7.62)
        e.label('3V3_MCU', u.pin('VDD'), kind='global', stub=2.54)
        e.power('GND', u.pin('VSS'))
        for i, (ref, c) in enumerate((('C601', cap('4.7u 10V')), ('C602', cap('100n 16V')))):
            vert(e, (223.52 + i * 15.24, 58.42), '3V3_MCU', 'GND', ref=ref, **c)
        vert(e, (259.08, 58.42), 'NRST', 'GND', ref='C603', **cap('100n 16V'))
        note(e, (25.4, 40.64), 'Voltage at IN of A, B, USB (8.4 V reads 2.08 V):')
        for i, (supply, pin) in enumerate((('BATA', 'VSA'), ('BATB', 'VSB'), ('VBUS', 'VSU'))):
            x = 33.02 + i * 30.48
            vert(e, (x, 55.88), supply, None, ref=f'R61{i}', **res('1M 1%'))
            vert(e, (x, 63.5), None, 'GND', ref=f'R62{i}', **res('330k 1%'))
            e.wire(P(x, 59.69), P(x + 7.62, 59.69))
            c = part(e, (x + 7.62, 63.5), ref=f'C61{i}', **cap('10n 50V'))
            e.power('GND', c.pin(2))
            e.wire(P(x + 7.62, 59.69), P(x + 10.16, 59.69))
            e.label(pin, P(x + 10.16, 59.69), kind='global', stub=0)
        note(e, (25.4, 83.82), 'Currents: ILM (182 uA/A, 0.61 V at 5 A on 665R) through 100k at the eFuse, 10n here:')
        for i, name in enumerate(('IMA', 'IMB', 'IMU')):
            vert(e, (33.02 + i * 25.4, 96.52), name, 'GND', ref=f'C62{i}', **cap('10n 50V'))
        note(e, (25.4, 111.76), 'Module running: from its 3.3 V')
        vert(e, (33.02, 129.54), '3V3_HOST', None, ref='R630', **res('100k'))
        vert(e, (33.02, 137.16), None, 'GND', ref='R631', **res('1M'))
        e.label('HOST_ON', P(33.02, 133.35), kind='global', stub=0)
        note(e, (60.96, 111.76), 'UART to the module (PA2 high-impedance until HOST_ON):')
        flat(e, (83.82, 127.0), 'UART_MOD_TX', 'UART_RX_MCU', stub=5.08, ref='R632', **res('1k'))
        flat(e, (83.82, 137.16), 'UART_TX_MCU', 'UART_MOD_RX', stub=5.08, ref='R633', **res('1k'))
        note(e, (25.4, 162.56), 'Module power key: drain to XA 99 (Radxa, closed) or XA 92 (Pi CM5) by the three-way solder link.')
        q = part(e, (58.42, 185.42), 'Transistor_FET:2N7002', ref='Q601', value='2N7002', LCSC='C8545')
        net(e, 'PWRKEY', q.pin('G'), 5.08), e.power('GND', q.pin('S'))
        vert(e, (38.1, 193.04), 'PWRKEY', 'GND', ref='R634', **res('100k'))
        jp = part(e, (96.52, 172.72), 'Jumper:SolderJumper_3_Bridged12', ref='JP601', value='power key',
                  footprint='Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm')
        e.set(jp, in_bom=False)
        e.label('PWRON_L', jp.pin(1), kind='global', stub=2.54)
        e.label('RESET_L', jp.pin(3), kind='global', stub=2.54)
        e.wire(q.pin('D'), P(96.52, 180.34), jp.pin(2))
        note(e, (78.74, 190.5), 'pads 1-2 bridged: XA 99')
        note(e, (25.4, 213.36), 'Button (J10): ESD diode at the plug, 1k, 100n; pull-up inside PA0. LEDs: red 1k, green 330 (3.3 V).')
        j = part(e, (48.26, 238.76), 'Connector_Generic:Conn_01x05', mirror='y', ref='J10', value='SM05B-GHS-TB: button, light',
                 footprint='Connector_JST:JST_GH_SM05B-GHS-TB_1x05-1MP_P1.25mm_Horizontal', LCSC='C189896')
        for i, name in enumerate(('BTN', 'GND', 'LEDR_J', 'LEDG_J', 'GND')):
            e.label(name, j.pin(i + 1), kind='global', stub=5.08)
        d = part(e, (83.82, 243.84), 'Device:D_TVS', angle=90, ref='D601', value='H3V3LD5B',
                 footprint='Diode_SMD:D_SOD-523', LCSC='C20615817')
        ends = sorted((d.pin(1), d.pin(2)), key=lambda x: x.at[1])
        net(e, 'BTN', ends[0]), e.power('GND', ends[1])
        flat(e, (106.68, 233.68), 'BTN', 'BTN_MCU', ref='R635', **res('1k'))
        vert(e, (129.54, 243.84), 'BTN_MCU', 'GND', ref='C630', **cap('100n 16V'))
        flat(e, (106.68, 256.54), 'LED_R', 'LEDR_J', ref='R636', **res('1k'))
        flat(e, (106.68, 266.7), 'LED_G', 'LEDG_J', ref='R637', **res('330'))
        note(e, (149.86, 142.24), "VM and 5V EN on PB5, PB8, not PA11, PA12: a blank chip runs ST's loader (AN2606),\n"
             "which drives those high (PA2 too: hence 1k in the UART). The LEDs on PA11, PA12 may glow then.")
        note(e, (172.72, 162.56), 'I2C1: the array\'s TMP102 (0x48) on J8; HUSB238 (0x08) by 0R links (unpowered without USB: measure).')
        vert(e, (180.34, 187.96), '3V3_MCU', 'SCL', ref='R638', **res('4.7k'))
        vert(e, (198.12, 187.96), '3V3_MCU', 'SDA', ref='R639', **res('4.7k'))
        flat(e, (231.14, 175.26), 'SCL', 'SCL_PD', ref='R640', **res('0'))
        flat(e, (231.14, 187.96), 'SDA', 'SDA_PD', ref='R641', **res('0'))
        note(e, (279.4, 162.56), 'SWD (back side). BOOT0 is SWCLK: option bits.')
        j = part(e, (320.04, 190.5), 'Connector_Generic:Conn_02x05_Odd_Even', ref='J11', value='SWD 2x5 1.27',
                 footprint='wcam:BoxHeader_2x05_P1.27mm_SMD', LCSC='C2962219')
        for k, name in enumerate(('3V3_MCU', 'SWDIO', 'GND', 'SWCLK', 'GND', None, None, None, 'GND', 'NRST'), 1):
            if name == 'GND':
                e.label('GND', j.pin(k), kind='global', stub=5.08)
            else:
                net(e, name, j.pin(k), 5.08)


# ---------------------------------------------------------------- the module's socket
MODULE = {
    'XA1': {3: 'MDI3_P', 4: 'MDI1_P', 5: 'MDI3_N', 6: 'MDI1_N', 9: 'MDI2_N', 10: 'MDI0_N', 11: 'MDI2_P', 12: 'MDI0_P', 21: 'nJTAG_EN', 28: 'TDI',
            30: 'TCK', 31: 'TMS', 51: 'CONSOLE_RX', 55: 'CONSOLE_TX', 57: 'SD_CLK', 61: 'SD_D3', 62: 'SD_CMD', 63: 'SD_D0', 67: 'SD_D1',
            69: 'SD_D2', 73: 'VCCIO_FLASH', 75: 'SD_PWR_ON', 77: 'VM', 78: 'GPIO_VREF', 79: 'VM', 81: 'VM', 83: 'VM', 84: '3V3_HOST', 85: 'VM',
            86: '3V3_HOST', 87: 'VM', 88: '1V8_HOST', 90: '1V8_HOST', 92: 'RESET_L', 93: 'MASKROM', 99: 'PWRON_L', 100: 'TDO'},
    'XB1': {102: 'PCIE_CLKREQ', 103: 'USB_OTG_DM', 105: 'USB_OTG_DP', 106: 'HDMI_5VM', 109: 'PCIE_PERST', 110: 'PCIE_CLK_P', 112: 'PCIE_CLK_N',
            116: 'PCIE_RX_P', 118: 'PCIE_RX_N', 122: 'PCIE_TX_P', 124: 'PCIE_TX_N', 151: 'HDMI_CEC', 153: 'HDMI_HPD', 170: 'TMDS_D2_P',
            172: 'TMDS_D2_N', 176: 'TMDS_D1_P', 178: 'TMDS_D1_N', 182: 'TMDS_D0_P', 184: 'TMDS_D0_N', 188: 'TMDS_CK_P', 190: 'TMDS_CK_N',
            199: 'HDMI_SDA', 200: 'HDMI_SCL'},
    'XJ1': {18: 'FAN_PWM', 24: 'WIFI_PWR_EN', 26: 'RECOVERY', 40: 'UART_MOD_TX', 45: 'USB1_DP', 47: 'USB1_DM', 63: 'USB0_DP', 65: 'USB0_DM',
            69: 'RTC_SDA', 71: 'RTC_SCL', 74: 'SD_DET', 89: 'UART_MOD_RX', 92: '3V3_HOST'}}
pins_csv = list(csv.DictReader(open(f'{repo}/docs/radxa-cm5-pins.csv')))
n = page('Module')
if not sch.parts(n):
    for i, (ref, conn, lib, value, x) in enumerate((('XA1', 'U13-A', 'wcam:CM5_XA', 'XA: module U13-A', 101.6),
                                                     ('XB1', 'U13-B', 'wcam:CM5_XB', 'XB: module U13-B', 294.64),
                                                     ('XJ1', 'J1', 'wcam:CM5_XJ', 'XJ: module J1', 487.68))):
        with sch.edit(f'Module connector {ref}', sheet=n) as e:
            if i == 0:
                title(e, (25.4, 15.24), 'Socket of the computer module: Radxa CM5 (our own RK3588 module later)',
                      'Pin names are the module\'s signals (docs/radxa-cm5-pins.csv). Pins left open: not used. 1.8 V GPIO1 pins: all open but HPD.')
            u = part(e, (x, 111.76), lib, ref=ref, value=value, footprint=f'wcam:DF40C-100DS_{ref[:2]}', LCSC='C597931')
            signal = {int(r['pin']): r['radxa_cm5_signal'] for r in pins_csv if r['connector'] == conn}
            for q in u.pins:
                k = int(q.number)
                if signal[k] == 'GND':
                    e.label('GND', q, kind='global', stub=5.08)
                elif k in MODULE[ref]:
                    e.label(MODULE[ref][k], q, kind='global', stub=5.08)
                else:
                    e.no_connect(q)
    with sch.edit('Around the module', sheet=n) as e:
        note(e, (25.4, 195.58), 'XJ counts mirror-wise: odd and even rows swapped against XA, XB; own footprint. BEFORE ORDERING, on a module:\n'
             'the contact at -4.17, 31.22 mm (XJ 92) beeps to XA 84. Nothing under the module. Three footprints and the outline are placed by\n'
             'coordinates (mm from the chip\'s middle): XA 20.98, 8.13; XB -13.08, 8.13; XJ 4.03, 29.68; MK1 0, 0.')
        mk = part(e, (406.4, 203.2), 'wcam:CM5_Outline', ref='MK1', value='CM5 outline, 4 holes', footprint='wcam:CM5_Module_Outline_Holes')
        e.set(mk, in_bom=False)
        e.power('GND', mk.pin(1))
        note(e, (25.4, 215.9), 'Links')
        flat(e, (55.88, 231.14), '5V', 'HDMI_5VM', stub=5.08, ref='R701', **res('0'))
        note(e, (25.4, 238.76), 'XB 106 (5V_HDMI): in on Radxa, OUT on a Pi CM5.')
        flat(e, (55.88, 254.0), 'GPIO_VREF', '3V3_HOST', stub=5.08, ref='R702', dnp=True, **res('0'))
        note(e, (25.4, 261.62), 'DNP: for a Pi CM5 only (Radxa drives XA 78 itself).')
        flat(e, (55.88, 276.86), 'USB_OTG_DP', 'USB1_DP', stub=5.08, ref='R703', dnp=True, **res('0'))
        flat(e, (55.88, 287.02), 'USB_OTG_DM', 'USB1_DM', stub=5.08, ref='R704', dnp=True, **res('0'))
        note(e, (25.4, 297.18), 'DNP: Pi CM5 or CM-Q64 have no XJ: hub from XB 103/105, bench only.\n'
             'Set VM to 5 V first (JP201, JP202). Layout: no stubs.')
    with sch.edit('Ethernet to the array', sheet=n) as e:
        note(e, (144.78, 215.9), 'Ethernet to the array, no magnetics here (the array\'s jack has them). A 0402 place in each wire,\n'
             '0R; 100n if it does not link. Proves itself on the first board. 100 Ohm pairs, equal to 1 mm.')
        j = part(e, (269.24, 254.0), 'Connector_Generic:Conn_01x09', ref='J5', value='SM09B-GHS-TB: Ethernet',
                 footprint='Connector_JST:JST_GH_SM09B-GHS-TB_1x09-1MP_P1.25mm_Horizontal', LCSC='C265420')
        for k, (xa, plug) in enumerate((('MDI0_P', 1), ('MDI0_N', 2), ('MDI1_P', 3), ('MDI1_N', 6), ('MDI2_P', 4), ('MDI2_N', 5),
                                        ('MDI3_P', 7), ('MDI3_N', 8)), 1):
            flat(e, (185.42, 223.52 + k * 10.16), xa, f'ETH{plug}', ref=f'R71{k}', **res('0'))
            e.label(f'ETH{plug}', j.pin(k), kind='global', stub=7.62)
        e.no_connect(j.pin(9))
        note(e, (251.46, 279.4), 'J5 pin 1..8 = plug pin 1,2,3,6,4,5,7,8 (net names);\nround stranded AWG 28/26 patch cable.')
    with sch.edit('Console, maskrom key', sheet=n) as e:
        note(e, (340.36, 215.9), 'Console 1.5 Mbaud (J12 unfitted: GND, TX, RX)')
        j = part(e, (381.0, 236.22), 'Connector_Generic:Conn_01x03', dnp=True, ref='J12', value='console',
                 footprint='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical', LCSC='C49257')
        e.label('GND', j.pin(1), kind='global', stub=5.08)
        net(e, 'CONSOLE_TX', j.pin(2), 5.08), net(e, 'CONSOLE_RX', j.pin(3), 5.08)
        note(e, (340.36, 264.16), 'Maskrom: hold at power-on (XA 93).\nReset (XA 92), recovery (XJ 26), fan PWM (XJ 18): pads on Array_Test.')
        sw = part(e, (381.0, 281.94), 'Switch:SW_Push', ref='SW701', value='maskrom',
                  footprint='wcam:SW_Push_XKB_TS-1187A', LCSC='C318884')
        net(e, 'MASKROM', sw.pin(1), 5.08), net(e, 'GND', sw.pin(2), 5.08)


# ---------------------------------------------------------------- HDMI, USB
PTC = {'F802': ('1.5A PTC', 'Fuse:Fuse_1206_3216Metric', 'C135341'), 'F803': ('0.75A PTC', 'Fuse:Fuse_0805_2012Metric', 'C269105')}


def ptc(e, at, ref, name):
    value, footprint, lcsc = PTC.get(ref, ('0.5A PTC', 'Fuse:Fuse_0805_2012Metric', 'C269104'))
    return flat(e, at, '5V', name, stub=5.08, lib='Device:Polyfuse', ref=ref, value=value, footprint=footprint, LCSC=lcsc)


n = page('USB_HDMI')
if not sch.parts(n):
    with sch.edit('HDMI to the screen', sheet=n) as e:
        title(e, (20.32, 15.24), 'HDMI to the screen (J3)', 'Levels and pull-ups are on the module. 100 Ohm pairs, equal to 0.1 mm, to each other 5 mm.')
        note(e, (20.32, 30.48), 'Each TMDS wire: a 0402 place, 0R (Radxa IO board: a second 220n there).')
        j = part(e, (152.4, 81.28), 'Connector:HDMI_A', ref='J3', value='HDMI-A: screen',
                 footprint='wcam:HDMI_A_XUNPU_HDMI-001S_Horizontal', LCSC='C720616')
        k = 0
        for lane, pins in (('D2', (1, 3)), ('D1', (4, 6)), ('D0', (7, 9)), ('CK', (10, 12))):
            for pol, pin in zip('PN', pins):
                flat(e, (60.96, 43.18 + k * 10.16), f'TMDS_{lane}_{pol}', f'HDMI_{lane}_{pol}', ref=f'R80{k + 1}', **res('0'))
                e.label(f'HDMI_{lane}_{pol}', j.pin(pin), kind='global', stub=7.62)
                k += 1
        for pin, name in (13, 'HDMI_CEC'), (15, 'HDMI_SCL'), (16, 'HDMI_SDA'), (19, 'HDMI_HPD'):
            e.label(name, j.pin(pin), kind='global', stub=7.62)
        e.no_connect(j.pin(14))
        e.label('HDMI_5V', j.pin(18), kind='global', stub=2.54)
        low = [j.pin(q) for q in ('2', '5', '8', '11', '17', 'SH')]
        bar = max(q.at[1] for q in low) + 2.54
        for q in low:
            e.wire(q.at, (q.at[0], bar))
        e.wire((min(q.at[0] for q in low), bar), (max(q.at[0] for q in low), bar))
        e.power('GND', (j.pin('8').at[0], bar))
        ptc(e, (60.96, 134.62), 'F801', 'HDMI_5V')
        flag(e, 'HDMI_5V', (101.6, 144.78))
    with sch.edit('USB hub', sheet=n) as e:
        title(e, (228.6, 15.24), 'USB hub CH334R', 'From USB host 1 of the module. Ports: screen\'s touch, key board, Bluetooth, spare. Reset open.')
        u = part(e, (302.26, 81.28), 'Interface_USB:CH334R', ref='U801', value='CH334R',
                 footprint='Package_SO:QSOP-16_3.9x4.9mm_P0.635mm', LCSC='C4154405')
        for pin, name in ((11, 'USB1_DP'), (10, 'USB1_DM'), (8, 'TOUCH_DP'), (7, 'TOUCH_DM'), (6, 'KEYS_DP'), (5, 'KEYS_DM'),
                          (4, 'M2_USB_DP'), (3, 'M2_USB_DM'), (2, 'SPARE_DP'), (1, 'SPARE_DM')):
            e.label(name, u.pin(str(pin)), kind='global', stub=7.62)
        e.no_connect(u.pin('9'))
        e.label('5V', u.pin('12'), kind='global', stub=7.62)
        e.label('HUB_V33', u.pin('13'), kind='global', stub=2.54)
        e.power('GND', u.pin('14'))
        e.label('HUB_XO', u.pin('15'), kind='global', stub=5.08)
        e.label('HUB_XI', u.pin('16'), kind='global', stub=5.08)
        y = part(e, (248.92, 101.6), 'Device:Crystal_GND24', ref='Y801', value='12MHz 12pF', footprint='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', LCSC='C133337')
        net(e, 'HUB_XI', y.pin(1), 2.54), net(e, 'HUB_XO', y.pin(3), 2.54)
        e.power('GND', y.pin(2), stub=0) if y.pin(2).out == (0, 1) else net(e, 'GND', y.pin(2))
        net(e, 'GND', y.pin(4)) if y.pin(4).out == (0, 1) else e.label('GND', y.pin(4), kind='global', stub=2.54)
        note(e, (233.68, 116.84), '12 MHz, 12 pF load, no capacitors: about 16 pF each inside the hub.')
        vert(e, (353.06, 55.88), '5V', 'GND', ref='C801', **cap('1u 25V'))
        vert(e, (368.3, 55.88), 'HUB_V33', 'GND', ref='C802', **cap('10u 10V'))
        vert(e, (383.54, 55.88), 'HUB_V33', 'GND', ref='C803', **cap('100n 16V'))
    with sch.edit('USB ports', sheet=n) as e:
        title(e, (20.32, 160.02), '5 V for what hangs outside: a PTC each', 'J6 camera is alone on USB host 0 of the module. 90 Ohm pairs. Held at 60 C: F802 1.06 A, F803 0.53 A.')
        for i, (ref, fref, supply, data, words) in enumerate((('J4', 'F802', '5V_J4', 'TOUCH', 'screen: two USB-C, 0.8 A'),
                                                             ('J6', 'F803', '5V_J6', 'USB0', 'camera'),
                                                             ('J7', 'F804', '5V_J7', 'KEYS', 'key board'),
                                                             ('J9', 'F805', '5V_J9', 'SPARE', 'spare'))):
            x = 40.64 + i * 91.44
            big = ref == 'J4'
            ptc(e, (x + 7.62, 182.88), fref, supply)
            n_pins = 6 if big else 4
            j = part(e, (x + 45.72, 213.36), f'Connector_Generic:Conn_01x0{n_pins}', ref=ref, value=f'SM0{n_pins}B-GHS-TB: {words}',
                     footprint=f'Connector_JST:JST_GH_SM0{n_pins}B-GHS-TB_1x0{n_pins}-1MP_P1.25mm_Horizontal',
                     LCSC='C133065' if big else 'C189895')
            names = (supply, supply, f'{data}_DM', f'{data}_DP', 'GND', 'GND') if big else (supply, f'{data}_DM', f'{data}_DP', 'GND')
            for k, name in enumerate(names, 1):
                e.label(name, j.pin(k), kind='global', stub=7.62)
            note(e, (x, 233.68), f'{ref}: {words}; ' + ('1,2 5V; 3 D-; 4 D+; 5,6 GND' if big else '1 5V; 2 D-; 3 D+; 4 GND'))


# ---------------------------------------------------------------- Wi-Fi, SD, clock
n = page('Wireless_SD_RTC')
if not sch.parts(n):
    with sch.edit('M.2 socket for the Wi-Fi card', sheet=n) as e:
        title(e, (17.78, 15.24), 'Wi-Fi: M.2 E-key socket, card 2230', 'Own 3.3 V (3V3W), switched by the module. Antennas behind the plastic back shell.')
        j = part(e, (99.06, 111.76), 'Connector:Bus_M.2_Socket_E', ref='J901', value='M.2 E APCI0085-P002A',
                 footprint='wcam:M.2_E_Lotes_APCI0085', LCSC='C841649')
        nets = {3: 'M2_USB_DP', 5: 'M2_USB_DM', 35: 'PCIE_TXC_P', 37: 'PCIE_TXC_N', 41: 'PCIE_RX_P', 43: 'PCIE_RX_N', 47: 'PCIE_CLK_P',
                49: 'PCIE_CLK_N', 50: 'SUSCLK', 52: 'PCIE_PERST', 53: 'PCIE_CLKREQ', 54: 'WDIS2', 56: 'WDIS1'}
        e.label('3V3W', j.pin('2'), kind='global', stub=2.54)
        e.power('GND', j.pin('1'))
        stacked = {j.pin('2').at, j.pin('1').at}
        for q in j.pins:
            if int(q.number) in nets:
                e.label(nets[int(q.number)], q, kind='global', stub=5.08)
            elif q.at not in stacked:
                e.no_connect(q)
        note(e, (17.78, 170.18), 'Series capacitors on the module\'s transmit pair:')
        flat(e, (43.18, 180.34), 'PCIE_TX_P', 'PCIE_TXC_P', stub=5.08, ref='C901', **cap('100n 16V'))
        flat(e, (43.18, 193.04), 'PCIE_TX_N', 'PCIE_TXC_N', stub=5.08, ref='C902', **cap('100n 16V'))
        for i, (a, b, ref) in enumerate((('3V3W', 'WDIS1', 'R901'), ('3V3W', 'WDIS2', 'R902'), ('3V3W', 'PCIE_CLKREQ', 'R903'),
                                         ('PCIE_PERST', 'GND', 'R904'))):
            vert(e, (27.94 + i * 25.4, 215.9), a, b, ref=ref, **res('10k'))
        note(e, (17.78, 241.3), 'W_DISABLE 10k up; CLKREQ 10k up to 3V3W; PERST direct, 10k down.')
        for i, (ref, c) in enumerate((('C903', cap('10u 10V')), ('C904', cap('100n 16V')), ('C905', cap('100n 16V')))):
            vert(e, (127.0 + i * 17.78, 215.9), '3V3W', 'GND', ref=ref, **c)
        note(e, (121.92, 241.3), 'At the socket\'s pins 2, 4, 72, 74.')
        h = part(e, (187.96, 215.9), 'Mechanical:MountingHole_Pad', ref='H901', value='M2.5 nut 1.5 mm', footprint='wcam:SMT_Nut_M2.5x1.5_Sinhoo',
                 LCSC='C2915629')
        e.set(h, in_bom=True)
        e.power('GND', h.pin(1))
        note(e, (167.64, 246.38), 'Nut 30 mm from the socket (card 2230).\nCard\'s underside 1.25-1.5 mm up (Lotes drawing).')
    with sch.edit('microSD', sheet=n) as e:
        title(e, (228.6, 15.24), 'microSD behind a load switch', 'No pull-ups: the module changes the lines from 3.3 to 1.8 V. SD_PWR_ON is driven by our device tree.')
        sw = part(e, (264.16, 53.34), 'wcam:TPS22919DCK', ref='U901', value='TPS22919', LCSC='C2149796',
                  footprint='Package_TO_SOT_SMD:SOT-363_SC-70-6')
        net(e, '3V3_HOST', sw.pin('IN'), 5.08), e.power('GND', sw.pin('GND')), net(e, 'SD_PWR_ON', sw.pin('ON'), 5.08)
        e.no_connect(sw.pin('NC'))
        net(e, 'SD_VDD', sw.pin('OUT'), 5.08), net(e, 'SD_VDD', sw.pin('QOD'), 5.08)
        vert(e, (241.3, 76.2), '3V3_HOST', 'SD_PWR_ON', ref='R905', **res('100k'))
        for i, (ref, c, a) in enumerate((('C906', cap('1u 25V'), '3V3_HOST'), ('C907', cap('10u 10V'), 'SD_VDD'), ('C908', cap('100n 16V'), 'SD_VDD'))):
            vert(e, (292.1 + i * 15.24, 53.34), a, 'GND', ref=ref, **c)
        j = part(e, (355.6, 109.22), 'Connector:Micro_SD_Card_Det1', ref='J902', value='TF-01A', footprint='wcam:microSD_HRO_TF-01A', LCSC='C91145')
        for k, name in enumerate(('SD_D2', 'SD_D3', 'SD_CMD', 'SD_VDD', 'SD_CLK', 'GND', 'SD_D0', 'SD_D1', 'SD_DET'), 1):
            e.label(name, j.pin(str(k)), kind='global', stub=7.62)
        e.power('GND', j.pin('SH'))
        vert(e, (388.62, 78.74), 'VCCIO_FLASH', 'SD_DET', ref='R906', **res('100k'))
        note(e, (320.04, 132.08), 'Card detect is 1.8 V: straight to XJ 74, 100k to XA 73.')
        note(e, (228.6, 99.06), 'ESD arrays on the six lines (pins 6, 7, 9, 10 run through).')
        for i, (ref, lines_) in enumerate((('D901', ('SD_CLK', 'SD_CMD', 'SD_D0', 'SD_D1')), ('D902', ('SD_D2', 'SD_D3', None, None)))):
            d = part(e, (256.54 + i * 48.26, 116.84), 'Power_Protection:TPD4E05U06DQA', ref=ref, value='TPD4E05U06DQAR',
                     footprint='Package_SON:USON-10_2.5x1.0mm_P0.5mm', LCSC='C138714')
            for (pin, thru), name in zip(((1, 10), (2, 9), (4, 7), (5, 6)), lines_):
                for k in (pin, thru):
                    net(e, name, d.pin(str(k)), 2.54)
            e.power('GND', d.pin('3'))
    with sch.edit('Clock chip', sheet=n) as e:
        title(e, (228.6, 144.78), 'Clock chip PCF8563 (0x51, registers as the module\'s HYM8563)',
              'On I2C6 (pull-ups on the module). The batteries get taken out: the coin cell keeps the time.')
        u = part(e, (322.58, 195.58), 'Timer_RTC:PCF8563T', ref='U902', value='PCF8563T/5', footprint='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', LCSC='C7440')
        for pin, name in (1, 'OSCI'), (2, 'OSCO'), (5, 'RTC_SDA'), (6, 'RTC_SCL'), (7, 'CLK32'):
            e.label(name, u.pin(str(pin)), kind='global', stub=5.08)
        e.no_connect(u.pin('3'))
        e.label('VRTC', u.pin('8'), kind='global', stub=2.54)
        e.power('GND', u.pin('4'))
        y = part(e, (279.4, 195.58), 'Device:Crystal', angle=90, ref='Y901', value='32.768kHz 12.5pF',
                 footprint='Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm', LCSC='C32346')
        ends = sorted((y.pin(1), y.pin(2)), key=lambda q: q.at[1])
        net(e, 'OSCI', ends[0], 5.08), net(e, 'OSCO', ends[1], 5.08)
        vert(e, (254.0, 195.58), 'OSCI', 'GND', ref='C909', **cap('12p C0G'))
        d = part(e, (368.3, 180.34), 'Diode:BAT54C', ref='D903', value='BAT54C', LCSC='C916424')
        net(e, '3V3_HOST', d.pin(1), 5.08), net(e, 'VBAT_D', d.pin(2), 5.08), net(e, 'VRTC', d.pin(3), 5.08)
        bt = part(e, (388.62, 223.52), 'Device:Battery_Cell', ref='BT901', value='CR1220 holder', footprint='wcam:BatteryHolder_QJ_CR1220-2', LCSC='C70381')
        net(e, 'COIN', bt.pin(1), 5.08), e.power('GND', bt.pin(2))
        flat(e, (360.68, 215.9), 'VBAT_D', 'COIN', ref='R907', **res('1k'))
        vert(e, (340.36, 223.52), 'VRTC', 'GND', ref='C910', **cap('100n 16V'))
        flag(e, 'VRTC', (340.36, 243.84))
        flat(e, (271.78, 228.6), 'CLK32', 'SUSCLK', stub=5.08, ref='R908', dnp=True, **res('0'))
        vert(e, (248.92, 241.3), '3V3W', 'CLK32', ref='R909', dnp=True, **res('10k'))
        note(e, (228.6, 256.54), 'DNP: 32 kHz to the card (M.2 pin 50). CLKOUT is open drain: fit both R908 and R909.')


# ---------------------------------------------------------------- array connector, test points, mechanics
CLIPS = ['BATA', 'BATB', 'VBUS', 'BUS', 'CONVM', 'CONV5', 'VM', '5V', '2V2', '3V3_MCU', 'GND', 'GND', 'GND']
PADS = ['ENA', 'ENB', 'ENU', 'ENM', 'EN5', 'IMA', 'IMB', 'IMU', 'RAIL_FLT', 'FLTA', 'FLTB', 'FLTU', 'AUXOFFA', 'AUXOFFB', 'AUXOFFU',
        'FLTVM', 'FLT5', 'ILMVM', 'ILM5', 'PGM', 'PG5', 'PGW', '3V3_HOST', '1V8_HOST', '3V3W', 'SCL', 'SDA', 'UART_TX_MCU', 'UART_RX_MCU',
        'HOST_ON', 'NRST', 'RESET_L', 'RECOVERY', 'FAN_PWM', 'SD_VDD', 'HDMI_5V', '5V_J4', '5V_J6', 'nJTAG_EN']
n = page('Array_Test')
if not sch.parts(n):
    with sch.edit('Array connector', sheet=n) as e:
        title(e, (17.78, 15.24), 'Array connector J8 (docs/array-board.md 6, pin for pin)', '2x10 box header, right angle; straight ribbon, 20 cm or less. Do not plug live.')
        j = part(e, (81.28, 63.5), 'Connector_Generic:Conn_02x10_Odd_Even', ref='J8', value='X9555WR-2x10: array',
                 footprint='Connector_IDC:IDC-Header_2x10_P2.54mm_Horizontal', LCSC='C2884508')
        names = '5V 5V GND GND 2V2 2V2 GND GND TCK_J GND TMS_J TDI TDO nJTAG_EN GND SCL SDA 3V3_ARR GND GND'.split()
        for k, name in enumerate(names, 1):
            e.label(name, j.pin(k), kind='global', stub=10.16)
        flat(e, (38.1, 101.6), 'TCK', 'TCK_J', stub=5.08, ref='R1001', **res('47'))
        flat(e, (38.1, 111.76), 'TMS', 'TMS_J', stub=5.08, ref='R1002', **res('47'))
        flat(e, (38.1, 121.92), '3V3_MCU', '3V3_ARR', stub=5.08, ref='R1003', **res('100'))
        vert(e, (86.36, 111.76), 'TCK_J', 'GND', ref='C1001', dnp=True, **cap('22p C0G'))
        vert(e, (106.68, 111.76), 'TMS_J', 'GND', ref='C1002', dnp=True, **cap('22p C0G'))
        vert(e, (127.0, 111.76), '3V3_HOST', 'nJTAG_EN', ref='R1004', dnp=True, **res('10k'))
        note(e, (17.78, 137.16), "R1004 unfitted: the array pulls nJTAG_EN up with 100k. With the module off,\n10k to 3V3_HOST would pull the line low.")
        note(e, (17.78, 132.08), 'C1001, C1002 unfitted (value open). SCL, SDA: the array\'s TMP102, pull-ups at the MCU.')
    with sch.edit('Test clips', sheet=n) as e:
        note(e, (170.18, 30.48), 'Clips (Keystone 5015): on the back side (towards the screen, away from the grounded frame), outside x -55..55.')
        for i, name in enumerate(CLIPS):
            x, y = 182.88 + (i % 7) * 30.48, 45.72 + (i // 7) * 20.32
            t = part(e, (x, y), 'Connector:TestPoint', ref=f'TP{i + 1}', value=name, footprint='wcam:TestPoint_Keystone_5015', LCSC='C2906768')
            if name == 'GND':
                e.power('GND', t.pin(1))
            else:
                e.label(name, t.pin(1), kind='global', stub=2.54)
    with sch.edit('Test pads', sheet=n) as e:
        note(e, (170.18, 88.9), 'Pads (bare copper, nothing to buy). 3V3_WIFI is the net 3V3W.')
        for i, name in enumerate(PADS):
            x, y = (182.88 + (i % 7) * 30.48, 101.6 + (i // 7) * 20.32) if i < 34 else (396.24, 101.6 + (i - 34) * 20.32)
            t = part(e, (x, y), 'Connector:TestPoint', ref=f'TP{i + 21}', value=name, footprint='TestPoint:TestPoint_Pad_D1.0mm')
            e.set(t, in_bom=False)
            e.label(name, t.pin(1), kind='global', stub=2.54)
    with sch.edit('Holes and fiducials', sheet=n) as e:
        note(e, (17.78, 213.36), 'Board 172 x 82 mm, 4 layers. Six M2.5 screws at the rim into the frame (ground), four more through the module (MK1).')
        for i in range(6):
            h = part(e, (27.94 + i * 22.86, 231.14), 'Mechanical:MountingHole_Pad', ref=f'H{i + 1}', value='M2.5',
                     footprint='MountingHole:MountingHole_2.7mm_M2.5_Pad_Via')
            e.set(h, in_bom=False)
            e.power('GND', h.pin(1))
        for i in range(3):
            f = part(e, (182.88 + i * 25.4, 231.14), 'Mechanical:Fiducial', ref=f'FID{i + 1}', value='1 mm', footprint='Fiducial:Fiducial_1mm_Mask2mm')
            e.set(f, in_bom=False)
