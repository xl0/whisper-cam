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
