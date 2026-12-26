# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Draws the array board's schematic, sheet by sheet, from `docs/array-board.md` and the csv files beside it.
In hardware/array: `kc py ../lib-tools/array_sch.py` (skill `kicad`). Each sheet is drawn once, when it is not there yet:
to draw one anew, remove its sheet symbol first. What a person changes afterwards stays.

buffer.kicad_sch is one drawing used 13 times, a buffer with its 16 microphones. In use b, with line = 8b + 2n + k:
microphone and capacitor 2 line + 1 (SELECT high) and 2 line + 2 (low); series resistor R 4b+n+1; link R 101+4b+n; buffer U b+1."""
import kipy.common_types as ct
from kicad_agent.schematic import vec
from kipy.proto.schematic.schematic_types_pb2 import SheetSide
from kipy.schematic_types import SheetPin, SheetSymbol

R0402, C1206 = 'Resistor_SMD:R_0402_1005Metric', 'Capacitor_SMD:C_1206_3216Metric'
C0G = dict(value='100n C0G', footprint=C1206, LCSC='C170182')
ZERO = dict(value='0', footprint=R0402, LCSC='C17168')
BUFFERS = 13


def P(*v):
    """On the 1.27 mm grid."""
    return tuple(round(round(x / 1.27) * 1.27, 2) for x in v)


def page(name, size=None):
    """A sheet's page number by its name; sets its paper too."""
    n = int(next(n for n, s, *_ in sch.sheets() if s == name))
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
            pin.text.value, pin.side, pin.position = text, side, vec(P(x, at[1] + 5.08 + 2.54 * i))
            pins.append(pin)
    s.pins = pins
    return s


have = {name for _, name, *_ in sch.sheets()}

# ---- 13 buffers with 16 microphones each
if 'B0' not in have:
    p = sch.api.get_page_settings()
    p.page_size = ct.PageSize.Value('PS_A3')
    sch.api.set_page_settings(p)
    place = lambda b: P(38.1 + (b % 5) * 76.2, 30.48 + (b // 5) * 45.72)
    data = [f'D{i}' for i in range(8)]
    for b in range(BUFFERS):                    # one block each: sheets made together get one page number
        with sch.edit(f'Sheet of clock buffer {b}', sheet=1) as e:
            e.create(sheet_symbol(f'B{b}', 'buffer.kicad_sch', place(b), P(25.4, 30.48), ['CLK', '1V8'], data))
    with sch.edit('Nets of the 13 buffers', sheet=1) as e:
        for b in range(BUFFERS):
            x, y = place(b)
            e.label(f'CLKB{b}', P(x, y + 5.08), kind='global')
            e.label('1V8_A' if b < 6 else '1V8_B', P(x, y + 7.62), kind='global')
            for i in range(8):
                e.label(f'PDM{8 * b + i}', P(x + 25.4, y + 5.08 + 2.54 * i), kind='global')

    n0 = page('B0', 'PS_A3')
    for n in range(4):
        X, Y = 33.02, 38.1 + n * 58.42
        with sch.edit(f'Microphones on output {n}', sheet=n0) as e:
            link = e.place('Device:R', at=P(X, Y), angle=90, ref=f'R{101 + n}', **ZERO)
            e.label('1V8', link.pin(1), kind='hierarchical', stub=5.08)
            drops = []
            for i in range(4):
                ref, line = 4 * n + i + 1, 2 * n + i // 2
                x, y = P(X + 40.64 + i * 53.34, Y + 22.86)
                m = e.place('wcam:SPH0655LM4H-1', at=(x, y), ref=f'MK{ref}', footprint='wcam:Knowles_LGA-5_port0.8_ring1.2mm', LCSC='C22376158')
                c = e.place('Device:C', at=P(x - 22.86, y), ref=f'C{ref}', **C0G)
                drops += [(P(x - 22.86)[0], c.pin(1)), (x, m.pin('VDD'))]
                e.power('GND', c.pin(2))
                e.power('GND', m.pin('GND'))
                e.label(f'D{line}', m.pin('DATA'), kind='hierarchical', stub=5.08)
                e.label(f'MCLK{n}', m.pin('CLOCK'), stub=5.08)
                if i % 2:
                    e.power('GND', m.pin('SEL'))
                else:
                    e.label(f'VM{n}', m.pin('SEL'), stub=5.08)
            y, end = P(Y)[0], P(drops[-1][0] + 10.16)[0]
            e.wire(link.pin(2), (end, y))
            e.power('PWR_FLAG', (end, y))
            for x, pin in drops:
                e.wire((x, y), pin)
            e.label(f'VM{n}', link.pin(2), stub=2.54)
    with sch.edit('Texts of the microphones', sheet=n0) as e:
        for q in sch.parts(str(n0)):
            if q.ref.startswith('MK'):
                x, y = q.at
                e.text(q, 'reference', to=(x + 19.05, y - 12.7))
                e.text(q, 'value', to=(x + 19.05, y - 10.16))
    X, Y = P(337.82, 99.06)
    with sch.edit('Clock buffer', sheet=n0) as e:
        u = e.place('wcam:LMK1C1104', at=(X, Y), ref='U1', LCSC='C1855734')
        c = e.place('Device:C', at=P(X - 38.1, Y), ref='C301', **C0G)
        e.label('CLK', u.pin('CLKIN'), kind='hierarchical', stub=10.16)
        e.label('1V8', u.pin('1G'), kind='hierarchical', stub=5.08)
        e.label('1V8', u.pin('VDD'), kind='hierarchical', stub=5.08)
        e.label('1V8', c.pin(1), kind='hierarchical', stub=5.08)
        e.power('GND', u.pin('GND'))
        e.power('GND', c.pin(2))
        for n in range(4):
            r = e.place('Device:R', at=P(X + 38.1, Y - 15.24 + n * 10.16), angle=90, ref=f'R{n + 1}', **ZERO)
            e.wire(u.pin(f'Y{n}'), r.pin(1))
            e.label(f'MCLK{n}', r.pin(2), stub=5.08)
    first = {(q.at, q.ref[:1]): q.ref for q in sch.parts(str(n0))}
    assert len({n for n, *_ in sch.sheets()}) == len(sch.sheets()), 'page numbers'
    step = lambda ref: 16 if ref[0] in 'MC' and ref != 'C301' else 1 if ref in ('U1', 'C301') else 4
    for b in range(1, BUFFERS):
        n = page(f'B{b}')
        with sch.edit(f'Numbers of B{b}', sheet=n) as e:
            for q in sch.parts(str(n)):
                ref = first[q.at, q.ref[:1]]
                head = ref.rstrip('0123456789')
                e.set(q, new_ref=f'{head}{int(ref[len(head):]) + b * step(ref)}')

# ---- from here on every sheet is used once; nets between them are global labels. Values and numbers of the parts:
R = lambda value, lcsc, **kw: dict(value=value, footprint=R0402, LCSC=lcsc, **kw)
R33, R22, R4K7, R100K = R('33', 'C25105'), R('22', 'C25092'), R('4.7k', 'C25900'), R('100k', 'C25741')
C100N = dict(value='100n 16V X7R', footprint='Capacitor_SMD:C_0402_1005Metric', LCSC='C1525')
C1U = dict(value='1u 25V X5R', footprint='Capacitor_SMD:C_0402_1005Metric', LCSC='C52923')
C10U = dict(value='10u 10V X5R', footprint='Capacitor_SMD:C_0603_1608Metric', LCSC='C19702')
BEAD = dict(value='120R@100MHz', footprint='Inductor_SMD:L_0603_1608Metric', LCSC='C14709')
import os
repo = os.path.dirname(os.path.dirname(os.path.dirname(session.project)))
wiring = [l.strip().split(',') for l in open(f'{repo}/docs/array-208-wiring.csv') if l[0].isdigit()]


def one_sheet(name, file, at, size):
    """Makes a sheet on the root sheet, returns its page."""
    with sch.edit(f'Sheet {name}', sheet=1) as e:
        e.create(sheet_symbol(name, file, P(*at), P(25.4, 12.7)))
    return page(name, size)


def net(e, name, pin, stub=5.08):
    e.power('GND', pin) if name == 'GND' else e.label(name, pin, kind='global', stub=stub)


def two(e, lib, at, a, b, stub=2.54, **kw):
    """A two-pin part, upright, net a above and b below."""
    p = e.place(lib, at=P(*at), **kw)
    net(e, a, p.pin(1), stub)
    net(e, b, p.pin(2), stub)
    return p


# ---- data lines and clocks: series resistors at the FPGA, pull-downs not fitted
if 'Lines' not in have:
    n = one_sheet('Lines', 'lines.kicad_sch', (38.1, 182.88), 'PS_A2')
    for b in range(BUFFERS):
        with sch.edit(f'Data lines and clock of buffer {b}', sheet=n) as e:
            for i in range(8):
                line, (x, y) = 8 * b + i, P(45.72 + i * 60.96, 33.02 + b * 27.94)
                r = e.place('Device:R', at=(x, y), angle=90, ref=f'R{201 + line}', **ZERO)
                d = e.place('Device:R', at=P(x + 11.43, y + 6.35), ref=f'R{401 + line}', **R100K)
                e.label(f'PDM{line}', r.pin(1), kind='global', stub=2.54)
                corner = P(x + 11.43, y)
                e.wire(r.pin(2), corner)
                e.wire(corner, d.pin(1))
                e.wire(corner, P(x + 16.51, y))
                e.label(f'FD{line}', P(x + 16.51, y), kind='global')
                e.power('GND', d.pin(2))
            r = e.place('Device:R', at=P(541.02, 33.02 + b * 27.94), angle=90, ref=f'R{601 + b}', **R33)
            e.label(f'FCLK{b}', r.pin(1), kind='global', stub=2.54)
            e.label(f'CLKB{b}', r.pin(2), kind='global', stub=2.54)
    with sch.edit('Pull-downs not fitted', sheet=n) as e:
        for line in range(104):
            e.set(f'R{401 + line}', dnp=True)

# ---- FPGA
if 'FPGA' not in have:
    n = one_sheet('FPGA', 'fpga.kicad_sch', (76.2, 182.88), 'PS_A2')
    ball = {r[3]: f'FD{int(r[0])}' for r in wiring} | {r[7]: f'FCLK{int(r[1])}' for r in wiring}
    ball |= dict(zip('B15 B16 C14 C15 C16 D14 K16 D16 E14 E15 E16 F12 F13 F14 F15 L16 P11 R16'.split(),
                     'TXC TXD0 TXD1 TXD2 TXD3 TXCTL RXC RXD0 RXD1 RXD2 RXD3 RXCTL PHYRSTB MDC MDIO CLK125 CLK24 LED'.split()))
    ball |= {'R10': 'CFG2', 'P10': 'CFG1', 'N10': 'CFG0', 'R9': 'PROGRAMN', 'T9': 'INITN', 'P9': 'DONE', 'N9': 'MCLK', 'N8': 'CSSPIN', 'R8': 'SN',
             'T8': 'MOSI', 'T7': 'MISO', 'M7': 'FIO2', 'N7': 'FIO3', 'T10': 'TCK', 'R11': 'TDI', 'T11': 'TMS', 'M10': 'TDO'}
    ball |= {'P7': 'DBG0', 'R6': 'DBG1', 'R7': 'DBG2', 'T6': 'DBG3', 'A15': 'DBG4'}       # spare balls to a pad each; DBG4 is 1.8 V
    RAIL = {'VCC': '1V1', 'VCCAUX': '2V5_AUX', 'VCCIO0': '1V8_LOG', 'VCCIO1': '1V8_LOG', 'VCCIO6': '1V8_LOG', 'VCCIO7': '1V8_LOG',
            'VCCIO2': '2V5', 'VCCIO3': '3V3', 'VCCIO8': '3V3'}
    for unit in range(1, 9):
        with sch.edit(f'FPGA unit {unit}', sheet=n) as e:
            u = e.place('wcam:LFE5U-25F-xBG256', at=P(81.28 + ((unit - 1) % 4) * 137.16, 73.66 + ((unit - 1) // 4) * 106.68), unit=unit, ref='U20', LCSC='C1550762')
            grounds = sorted((q for q in u.pins if q.name == 'GND'), key=lambda q: q.at)
            if grounds:                         # 27 balls on one line
                y = P(grounds[0].at[1] + 5.08)[0]
                for q in grounds:
                    e.wire(q, (q.at[0], y))
                e.wire((grounds[0].at[0], y), (grounds[-1].at[0], y))
                e.power('GND', P(u.at[0], y))
            for pin in u.pins:
                name = pin.name.split('/')[0]
                if name == 'GND':
                    continue
                elif name in RAIL:
                    e.label(RAIL[name], pin, kind='global', stub=2.54)
                elif pin.number in ball:
                    e.label(ball.pop(pin.number), pin, kind='global', stub=2.54)
                else:
                    e.no_connect(pin)
    assert not ball, ball
    # decoupling: (rail, how many 10 uF, 1 uF, 100 nF), docs/array-board.md 3
    k, x, y = 401, 40.64, 292.1
    for rail, tens, ones, hundreds in (('1V1', 3, 0, 6), ('2V5_AUX', 1, 0, 2), ('1V8_LOG', 4, 0, 8), ('2V5', 1, 0, 2), ('3V3', 1, 0, 2), ('3V3', 0, 1, 1)):
        with sch.edit(f'Decoupling of the FPGA, {rail}', sheet=n) as e:
            for kind in [C10U] * tens + [C1U] * ones + [C100N] * hundreds:
                two(e, 'Device:C', (x, y), rail, 'GND', ref=f'C{k}', **kind)
                k, x = k + 1, x + 25.4
                if x > 560:
                    x, y = 40.64, y + 38.1
    with sch.edit('Bead of the auxiliary supply', sheet=n) as e:
        b = e.place('Device:FerriteBead', at=P(x + 12.7, y), ref='FB1', angle=90, **BEAD)
        net(e, '2V5', b.pin(1))
        net(e, '2V5_AUX', b.pin(2), 12.7)
        e.power('PWR_FLAG', P(b.pin(2).at[0] + 5.08, b.pin(2).at[1]))


def chip(e, lib, at, nets, stub=5.08, open_pins=(), **kw):
    """A part with a net on each pin: {number: net}; pins of one net and place (stacked) once; `open_pins` left open."""
    u = e.place(lib, at=P(*at), **kw)
    done = set()
    for pin in u.pins:
        if pin.at in done:
            continue
        done.add(pin.at)
        if pin.number in nets:
            net(e, nets[pin.number], pin, stub)
        elif pin.number in open_pins:
            e.no_connect(pin)
        elif pin.type != 'no_connect':
            raise ValueError(f'{kw.get("ref")}: pin {pin.number} {pin.name} has no net')
    return u


def point(e, at, name, ref):
    """A test point with its ground beside it."""
    t = e.place('Connector:TestPoint_2Pole', at=P(*at), ref=ref, value=name, footprint='wcam:TestPoint_2Pads_SMD_P2.54mm')
    e.label(name, t.pin(1), kind='global', stub=2.54)
    e.power('GND', t.pin(2), stub=2.54)


def link(e, at, a, b, ref):
    """0 ohm to lift, for measuring a rail's current."""
    r = e.place('Device:R', at=P(*at), angle=90, ref=ref, value='0', footprint='Resistor_SMD:R_0805_2012Metric', LCSC='C17477')
    net(e, a, r.pin(1), 2.54)
    net(e, b, r.pin(2), 12.7)
    e.power('PWR_FLAG', P(r.pin(2).at[0] + 5.08, r.pin(2).at[1]))


# ---- supplies
if 'Power' not in have:
    n = one_sheet('Power', 'power.kicad_sch', (114.3, 182.88), 'PS_A3')
    k = 501
    for i, (rail, ref) in enumerate((('1V8_A', 'U24'), ('1V8_B', 'U25'))):
        x, y = 114.3, 50.8 + i * 55.88
        with sch.edit(f'Microphone supply {rail}', sheet=n) as e:
            b = e.place('Device:FerriteBead', at=P(x - 63.5, y - 2.54), angle=90, ref=f'FB{2 + i}', **BEAD)
            net(e, '2V2', b.pin(1), 2.54)
            net(e, f'{rail}_IN', b.pin(2), 12.7)
            e.power('PWR_FLAG', P(b.pin(2).at[0] + 5.08, b.pin(2).at[1]))
            two(e, 'Device:C', (x - 30.48, y + 5.08), f'{rail}_IN', 'GND', ref=f'C{k}', **C1U)
            chip(e, 'Regulator_Linear:TPS7A20xxxDBV', (x, y), {'1': f'{rail}_IN', '2': 'GND', '3': f'{rail}_IN', '5': rail},
                 ref=ref, value='TPS7A2018PDBVR', LCSC='C963430')
            two(e, 'Device:C', (x + 35.56, y + 5.08), rail, 'GND', ref=f'C{k + 1}', **C1U)
            k += 2
    with sch.edit('1.8 V of the FPGA', sheet=n) as e:
        b = e.place('Device:FerriteBead', at=P(50.8, 160.02), angle=90, ref='FB4', **BEAD)
        net(e, '1V8_A', b.pin(1), 2.54)
        net(e, '1V8_LOG', b.pin(2), 12.7)
        e.power('PWR_FLAG', P(b.pin(2).at[0] + 5.08, b.pin(2).at[1]))
    with sch.edit('3.3 V', sheet=n) as e:
        x, y = 300.99, 50.8
        two(e, 'Device:C', (x - 38.1, y + 5.08), '5V', 'GND', ref='C505', **C1U)
        chip(e, 'wcam:TLV75733PDYD', (x, y), {'1': '5V', '3': '5V', '5': '3V3_REG', '2': 'GND', '6': 'GND'}, ref='U26', LCSC='C22399950')
        two(e, 'Device:C', (x + 38.1, y + 5.08), '3V3_REG', 'GND', ref='C506', **C10U)
        link(e, (x + 72.39, y - 2.54), '3V3_REG', '3V3', 'R776')
    with sch.edit('2.5 V', sheet=n) as e:
        x, y = 300.99, 106.68
        two(e, 'Device:C', (x - 38.1, y + 5.08), '3V3', 'GND', ref='C507', **C1U)
        chip(e, 'Regulator_Linear:TLV75725PDBV', (x, y), {'1': '3V3', '3': '3V3', '5': '2V5', '2': 'GND'}, ref='U27', value='TLV75725PDBVR', LCSC='C2872563')
        two(e, 'Device:C', (x + 38.1, y + 5.08), '2V5', 'GND', ref='C508', **C10U)
    with sch.edit('1.1 V, after 3.3 V', sheet=n) as e:
        x, y = 300.99, 165.1
        two(e, 'Device:C', (x - 38.1, y + 5.08), '2V2', 'GND', ref='C509', **C1U)
        chip(e, 'Regulator_Linear:TLV75801PDRV', (x, y), {'6': '2V2', '4': 'CORE_EN', '1': '1V1_REG', '2': 'CORE_FB', '3': 'GND', '7': 'GND'},
             ref='U28', value='TLV75801PDRVR', LCSC='C2876308')
        two(e, 'Device:R', (x + 38.1, y - 2.54), '1V1_REG', 'CORE_FB', ref='R701', **R('10k', 'C25744'))
        two(e, 'Device:R', (x + 38.1, y + 38.1), 'CORE_FB', 'GND', ref='R702', **R('10k', 'C25744'))
        two(e, 'Device:C', (x + 63.5, y + 5.08), '1V1_REG', 'GND', ref='C510', **C10U)
        link(e, (x + 72.39, y + 38.1), '1V1_REG', '1V1', 'R777')
        two(e, 'Device:R', (x - 63.5, y - 2.54), '3V3', 'CORE_EN', ref='R703', **R('10k', 'C25744'))
        two(e, 'Device:C', (x - 63.5, y + 38.1), 'CORE_EN', 'GND', ref='C511', value='2.2u 16V X5R', footprint='Capacitor_SMD:C_0603_1608Metric', LCSC='C23630')
    with sch.edit('Test points of the rails', sheet=n) as e:
        for i, rail in enumerate(('5V', '2V2', '1V8_A', '1V8_B', '1V8_LOG', '3V3', '2V5', '1V1', '1V0')):
            point(e, (50.8 + (i % 3) * 45.72, 203.2 + (i // 3) * 15.24), rail, f'TP{i + 1}')

# ---- Ethernet
if 'Ethernet' not in have:
    n = one_sheet('Ethernet', 'ethernet.kicad_sch', (152.4, 182.88), 'PS_A3')
    with sch.edit('PHY', sheet=n) as e:
        chip(e, 'wcam:RTL8211FD', (160.02, 86.36), {
            '20': 'TXC', '18': 'TXD0', '17': 'TXD1', '16': 'TXD2', '15': 'TXD3', '19': 'TXCTL', '27': 'PHY_RXC', '25': 'RXD0', '24': 'RXD1', '23': 'RXD2',
            '22': 'RXD3', '26': 'RXCTL', '13': 'MDC', '14': 'MDIO', '12': 'PHYRSTB', '35': 'PHY_CLKOUT', '1': 'MDI0_P', '2': 'MDI0_N', '4': 'MDI1_P',
            '5': 'MDI1_N', '6': 'MDI2_P', '7': 'MDI2_N', '9': 'MDI3_P', '10': 'MDI3_N', '36': 'XTAL_IN', '37': 'XTAL_OUT', '39': 'RSET', '32': 'CFG_EXT',
            '33': 'CFG_LDO0', '34': 'CFG_LDO1', '30': '1V0', '29': '3V3', '11': '3V3_PHYA', '40': '3V3_PHYA', '28': '2V5', '3': '1V0', '8': '1V0', '38': '1V0',
            '21': '1V0', '41': 'GND'}, open_pins=('31',), ref='U23', LCSC='C2687133')
    with sch.edit('Jack', sheet=n) as e:
        chip(e, 'wcam:HR911130C', (299.72, 76.2), {
            '1': 'JACK_CT', '2': 'MDI0_P', '3': 'MDI0_N', '4': 'MDI1_P', '7': 'MDI1_N', '5': 'MDI2_P', '6': 'MDI2_N', '8': 'MDI3_P', '9': 'MDI3_N',
            '10': 'SHIELD', 'SH': 'SHIELD'}, open_pins=('11', '12', '13', '14'), ref='J3', LCSC='C50933')
        two(e, 'Device:C', (254, 127), 'JACK_CT', 'GND', ref='C521', **C100N)
        two(e, 'Device:C', (284.48, 127), 'SHIELD', 'GND', ref='C522', value='1n 2kV X7R', footprint=C1206, LCSC='C9196')
        two(e, 'Device:R', (314.96, 127), 'SHIELD', 'GND', ref='R721', **R('1M', 'C26083'))
        two(e, 'Device:R', (345.44, 127), 'SHIELD', 'GND', ref='R722', **ZERO)
    with sch.edit('Crystal, reference, series resistors', sheet=n) as e:
        c = e.place('Device:Crystal_GND24', at=P(284.48, 170.18), ref='Y2', value='25MHz 12pF', footprint='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', LCSC='C9006')
        net(e, 'XTAL_IN', c.pin(1))
        net(e, 'XTAL_OUT', c.pin(3))
        e.power('GND', c.pin(2))
        for i, (a, ref) in enumerate((('XTAL_IN', 'C523'), ('XTAL_OUT', 'C524'))):
            two(e, 'Device:C', (254 + i * 60.96, 205.74), a, 'GND', ref=ref, value='15p C0G', footprint='Capacitor_SMD:C_0402_1005Metric', LCSC='C1548')
        two(e, 'Device:R', (345.44, 170.18), 'RSET', 'GND', ref='R723', **R('2.49k 1%', 'C25884'))
        two(e, 'Device:R', (375.92, 170.18), 'PHY_RXC', 'RXC', ref='R724', **R22)
        two(e, 'Device:R', (375.92, 205.74), 'PHY_CLKOUT', 'CLK125', ref='R725', **R22)
    with sch.edit('Straps and pulls', sheet=n) as e:
        up_down = [('CFG_EXT', '3V3', 0), ('CFG_LDO0', '3V3', 0), ('CFG_LDO1', 'GND', 0), ('RXD1', '2V5', 0), ('RXD0', '2V5', 0), ('RXD2', 'GND', 0), ('RXD3', '2V5', 0),
                   ('PHY_RXC', 'GND', 0), ('RXCTL', 'GND', 0), ('PHYRSTB', 'GND', 0), ('MDC', 'GND', 0), ('RXD1', 'GND', 1), ('RXD0', 'GND', 1)]
        for i, (a, b, unfitted) in enumerate(up_down):
            two(e, 'Device:R', (33.02 + (i % 7) * 27.94, 170.18 + (i // 7) * 38.1), *((b, a) if b != 'GND' else (a, b)), ref=f'R{731 + i}', **R4K7)
        two(e, 'Device:R', (33.02 + 6 * 27.94, 208.28), '2V5', 'MDIO', ref='R744', **R('1.5k', 'C25867'))
    with sch.edit('Not fitted', sheet=n) as e:
        for ref in ('R722', 'R742', 'R743'):
            e.set(ref, dnp=True)
    with sch.edit('Decoupling of the PHY', sheet=n) as e:
        caps = [('3V3', C100N), ('3V3_PHYA', C100N), ('3V3_PHYA', C100N), ('3V3_PHYA', C10U), ('2V5', C100N), ('2V5', C1U), ('1V0', C1U), ('1V0', C100N), ('1V0', C100N),
                ('1V0', C100N), ('1V0', C100N)]
        for i, (rail, kind) in enumerate(caps):
            two(e, 'Device:C', (33.02 + i * 27.94, 254), rail, 'GND', ref=f'C{531 + i}', **kind)
        b = e.place('Device:FerriteBead', at=P(363.22, 251.46), angle=90, ref='FB5', **BEAD)
        net(e, '3V3', b.pin(1), 2.54)
        net(e, '3V3_PHYA', b.pin(2), 12.7)
        e.power('PWR_FLAG', P(b.pin(2).at[0] + 5.08, b.pin(2).at[1]))
    with sch.edit('Test points of the PHY', sheet=n) as e:
        for i, name in enumerate(('CLK125', 'MDC', 'MDIO', 'PHYRSTB')):
            point(e, (38.1, 38.1 + i * 15.24), name, f'TP{11 + i}')

# ---- configuration, clock, connectors, temperature
if 'Config' not in have:
    n = one_sheet('Config', 'config.kicad_sch', (190.5, 182.88), 'PS_A2')
    with sch.edit('Flash', sheet=n) as e:
        chip(e, 'Memory_Flash:W25Q128JVS', (96.52, 60.96), {'1': 'CSSPIN', '2': 'MISO', '3': 'FIO2', '4': 'GND', '5': 'MOSI', '6': 'FLASH_CLK', '7': 'FIO3', '8': '3V3'},
             ref='U21', value='W25Q128JVSIQ', LCSC='C97521')
        two(e, 'Device:R', (147.32, 60.96), 'MCLK', 'FLASH_CLK', ref='R751', **R33)
        two(e, 'Device:C', (172.72, 60.96), '3V3', 'GND', ref='C551', **C100N)
        two(e, 'Device:C', (198.12, 60.96), '3V3', 'GND', ref='C552', **C1U)
    with sch.edit('Configuration pins', sheet=n) as e:
        pulls = [('CFG2', 'GND', ZERO), ('CFG1', '3V3', R4K7), ('CFG0', 'GND', ZERO), ('PROGRAMN', '3V3', R4K7), ('INITN', '3V3', R4K7), ('DONE', '3V3', R4K7),
                 ('MCLK', '3V3', R('1k', 'C11702')), ('CSSPIN', '3V3', R4K7), ('SN', '3V3', R4K7), ('MOSI', '3V3', R('10k', 'C25744')), ('FIO2', '3V3', R4K7),
                 ('FIO3', '3V3', R4K7), ('TCK', 'GND', R4K7), ('TDI', '3V3', R4K7), ('TMS', '3V3', R4K7), ('TDO', '3V3', R4K7)]
        pulls.append(('MISO', '3V3', R('10k', 'C25744')))     # both data lines: FPGA-TN-02039, master SPI, note 4
        for i, (a, b, kind) in enumerate(pulls):
            two(e, 'Device:R', (45.72 + (i % 8 if i < 16 else 8) * 27.94, 116.84 + (i // 8 % 2) * 38.1), *((b, a) if b != 'GND' else (a, b)), ref=f'R{752 + i}' if i < 16 else 'R775', **kind)
    with sch.edit('Oscillator, LED', sheet=n) as e:
        chip(e, 'Oscillator:ASE-xxxMHz', (96.52, 208.28), {'1': '3V3_OSC', '2': 'GND', '3': 'OSC_OUT', '4': '3V3_OSC'}, ref='Y1', value='OXETGLJANF-24MHZ', LCSC='C295524')
        b = e.place('Device:FerriteBead', at=P(45.72, 198.12), angle=90, ref='FB6', **BEAD)
        net(e, '3V3', b.pin(1), 2.54)
        net(e, '3V3_OSC', b.pin(2), 12.7)
        e.power('PWR_FLAG', P(b.pin(2).at[0] + 5.08, b.pin(2).at[1]))
        two(e, 'Device:C', (147.32, 208.28), '3V3_OSC', 'GND', ref='C553', **C100N)
        two(e, 'Device:C', (172.72, 208.28), '3V3_OSC', 'GND', ref='C554', **C1U)
        two(e, 'Device:R', (198.12, 208.28), 'OSC_OUT', 'CLK24', ref='R768', **R33)
        two(e, 'Device:R', (223.52, 208.28), 'LED', 'LED_A', ref='R769', **R('1k', 'C11702'))
        d = e.place('Device:LED', at=P(223.52, 243.84), angle=90, ref='D1', value='red', footprint='LED_SMD:LED_0603_1608Metric', LCSC='C2286')
        net(e, 'LED_A', d.pin('A'), 2.54)
        e.power('GND', d.pin('K'))
    with sch.edit('Connector to the carrier', sheet=n) as e:
        names = '5V 5V GND GND 2V2 2V2 GND GND H_TCK GND H_TMS H_TDI H_TDO nJTAG_EN GND SCL SDA 3V3_MCU GND GND'.split()
        chip(e, 'Connector_Generic:Conn_02x10_Odd_Even', (345.44, 71.12), {str(i + 1): s for i, s in enumerate(names)}, stub=12.7, ref='J1', value='to the carrier',
             footprint='Connector_IDC:IDC-Header_2x10_P2.54mm_Vertical', LCSC='C2977593')
        two(e, 'Device:C', (411.48, 60.96), '5V', 'GND', ref='C555', **C10U)
        two(e, 'Device:C', (436.88, 60.96), '2V2', 'GND', ref='C556', **C10U)
        for i, rail in enumerate(('5V', '2V2', '3V3_MCU')):
            at = P(462.28 + i * 25.4, 60.96)
            e.label(rail, at, kind='global')
            e.power('PWR_FLAG', at)
        at = P(538.48, 60.96)
        e.power('PWR_FLAG', at)
        e.wire(at, P(538.48, 66.04))
        e.power('GND', P(538.48, 66.04))
    with sch.edit('JTAG from the carrier, high-impedance without 3.3 V', sheet=n) as e:
        gates = {1: ('H_TCK', 'TCK'), 2: ('H_TMS', 'TMS'), 3: ('H_TDI', 'TDI'), 4: ('TDO', 'TDO_R')}
        for unit in range(1, 6):
            u = e.place('74xx:74LVC125', at=P(325.12 + (unit - 1) * 50.8, 149.86), unit=unit, ref='U22', value='74LVC125APW', LCSC='C6059',
                        footprint='Package_SO:TSSOP-14_4.4x5mm_P0.65mm')
            if unit == 5:
                net(e, '3V3', u.pin('14'))
                net(e, 'GND', u.pin('7'))
                continue
            enable, a, y = {1: '123', 2: '456', 3: ('10', '9', '8'), 4: ('13', '12', '11')}[unit]
            net(e, 'nJTAG_EN', u.pin(enable))
            net(e, gates[unit][0], u.pin(a), 2.54)
            net(e, gates[unit][1], u.pin(y), 2.54)
        two(e, 'Device:R', (325.12, 203.2), 'TDO_R', 'H_TDO', ref='R770', **R('330', 'C25104'))
        two(e, 'Device:R', (353.06, 203.2), 'H_TCK', 'GND', ref='R771', **R100K)
        for i, name in enumerate(('H_TMS', 'H_TDI', 'nJTAG_EN')):
            two(e, 'Device:R', (381 + i * 27.94, 203.2), '3V3', name, ref=f'R{772 + i}', **R100K)
        two(e, 'Device:C', (464.82, 203.2), '3V3', 'GND', ref='C557', **C100N)
    with sch.edit('JTAG on the bench', sheet=n) as e:
        chip(e, 'Connector:Conn_ARM_JTAG_SWD_10', (337.82, 271.78), {'1': '3V3', '2': 'TMS', '3': 'GND', '4': 'TCK', '6': 'TDO', '8': 'TDI', '9': 'GND'}, open_pins=('10',),
             ref='J2', value='JTAG', footprint='wcam:BoxHeader_2x05_P1.27mm_SMD', LCSC='C2962219')
    with sch.edit('Temperature at the rim', sheet=n) as e:
        chip(e, 'Sensor_Temperature:TMP102xxDRL', (431.8, 271.78), {'1': 'SCL', '2': 'GND', '4': 'GND', '5': '3V3_MCU', '6': 'SDA'}, open_pins=('3',), ref='U30',
             value='TMP102AIDRLR', LCSC='C99269')
        two(e, 'Device:C', (482.6, 271.78), '3V3_MCU', 'GND', ref='C558', **C0G)
    with sch.edit('Test points of the configuration, clock inputs', sheet=n) as e:
        for i, name in enumerate(['DONE', 'INITN', 'PROGRAMN', 'CLK24'] + [f'CLKB{b}' for b in range(BUFFERS)] + [f'DBG{i}' for i in range(5)] + ['TXC']):
            point(e, (50.8 + (i % 6) * 45.72, 299.72 + (i // 6) * 15.24), name, f'TP{15 + i}')

# the words beside power flags only collide with labels
for n, name, *_ in sch.sheets():
    flags = [q for q in sch.parts(n, power=True) if q.ref.startswith("#FLG")]
    if flags and name in ("FPGA", "Power", "Ethernet", "Config") and name not in have:
        with sch.edit("Flags without their words", sheet=int(n)) as e:
            for q in flags:
                e.text(q, "value", visible=False)

# ---- holes and marks
if 'Mechanics' not in have:
    n = one_sheet('Mechanics', 'mechanics.kicad_sch', (228.6, 182.88), 'PS_A4')
    with sch.edit('Mounting holes and fiducials', sheet=n) as e:
        for i in range(10):
            e.place('Mechanical:MountingHole', at=P(50.8 + (i % 5) * 25.4, 50.8 + (i // 5) * 25.4), ref=f'H{i + 1}', value='M2, 3.2 mm',
                    footprint='MountingHole:MountingHole_3.2mm_M3')
        for i in range(3):
            e.place('Mechanical:Fiducial', at=P(50.8 + i * 25.4, 114.3), ref=f'FID{i + 1}', value='1 mm', footprint='Fiducial:Fiducial_1mm_Mask2mm')
if {'Mechanics', 'Config', 'Power', 'Ethernet'} - have:
    for n, *_ in sch.sheets():
        odd = [p.ref for p in sch.parts(n) if p.ref.startswith(('H', 'FID', 'TP'))]
        if odd:
            with sch.edit('Not to buy: test points, holes, marks', sheet=int(n)) as e:
                for ref in odd:
                    e.set(ref, in_bom=False)
