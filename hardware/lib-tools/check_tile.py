#!/usr/bin/env python3
# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Checks the 32-microphone board's schematic, and the ports on the saved board, against `docs/boards/small-board.md`, the data sheets, and the FPGA's balls against those
of the array (`gateware/scripts/pins.py`). The expectations are written here from the documents. In hardware/tile:

    kc export netlist -o OUT && python3 ../lib-tools/check_tile.py OUT/tile.net [ARRAY.net CARRIER.net]

With the netlists of the array and the carrier the flat cable's plug is compared with theirs too, else with `docs/boards/array-link.md` only.
The netlist's reader and the helpers (`net`, `on`, `between`, `near`, ...) are those of `check_carrier.py`: its head up to the first
check, and its last part on order numbers, footprints and 3D models, are run from its source."""
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
carrier = (HERE / "check_carrier.py").read_text()
part = lambda first, last: carrier[carrier.index(first):carrier.index(last)]
exec(part("import csv", "# ---------------------------------------------------------------- the module's pins").replace('HW / "carrier"', 'HW / "tile"'))

# ---------------------------------------------------------------- the FPGA's balls
lpf = subprocess.run([sys.executable, "scripts/pins.py", "208", "--board", "array"], cwd=HW.parent / "gateware",
                     capture_output=True, text=True, check=True).stdout
array = dict(re.findall(r'LOCATE COMP "([^"]+)" SITE "([^"]+)"', lpf))
NAMES = {"rgmii_txc": "TXC", "rgmii_tx_ctl": "TXCTL", "rgmii_rxc": "RXC", "rgmii_rx_ctl": "RXCTL", "phy_rst_n": "PHYRSTB", "phy_mdc": "MDC",
         "phy_mdio": "MDIO", "led": "LED", "clk_osc": "CLK24", "clk125": "CLK125"}
want = {ball: NAMES.get(port) or port.replace("rgmii_txd[", "TXD").replace("rgmii_rxd[", "RXD").rstrip("]")
        for port, ball in array.items() if not port.startswith(("pdm", "uart", "dbg", "car_on"))}      # those the small board has on its own balls
check(len(want) == 18, f"{len(want)} balls from the array beside the microphones', not 18")
want |= {"N8": "CSSPIN", "R8": "SN", "T8": "MOSI", "T7": "MISO", "N9": "MCLK", "R9": "PROGRAMN", "T9": "INITN", "P9": "DONE", "P10": "CFG1",
         "N10": "GND", "R10": "GND", "T10": "TCK", "R11": "TDI", "T11": "TMS", "M10": "TDO", "P7": "DBG0", "R6": "DBG1"}
# the table in the specification: `| `PDM0` A14 | ...`, this board's own balls
spec = (DOCS / "boards/small-board.md").read_text()
table = dict(re.findall(r"`(PDM\d+|FCLK[01]|UART_[TR]X|ULPI_\w+|USB_VBUS|CAR_ON)` ([A-T]\d+)", spec))
check(len(table) == 35, f"the specification gives {len(table)} balls of its own, not 35")
iodb = (HW.parent / ".local/tools/oss-cad-suite/share/trellis/database/ECP5/LFE5U-25F/iodb.json")
if iodb.exists():
    sys.path.insert(0, str(HW.parent / "gateware/scripts"))
    import pins as gateware
    bank = {ball: (b, function) for b, balls in gateware.banks().items() for ball, function in balls}
    for name, ball in table.items():
        want_bank = {"P": (0, 1), "F": (0, 1), "C": (8,)}.get(name[0], (7,) if name.startswith("ULPI") else (8,) if name == "USB_VBUS" else (3,))
        check(bank[ball][0] in want_bank, f"{name}: {ball} is in bank {bank[ball][0]}, not {want_bank}")
    check("PCLKT" in bank[table["ULPI_CLK"]][1], "ULPI_CLK is on no clock input")
for name, ball in table.items():
    check(ball not in want, f"{name}: {ball} is taken")
    want[ball] = name
SUPPLY = {"1V1": "G6 G7 G9 L8 L9 L10", "2V5_AUX": "G11 L7", "1V8_LOG": "F6 F7 F10 F11", "1V8_USB": "J6 J7 H6 H7", "2V5": "H11 J11", "3V3": "K11 L11 L6",
          "GND": "A1 A16 D2 D15 F8 F9 G8 G10 H1 H8 H9 H10 H16 J8 J9 J10 K6 K7 K8 K9 K10 N2 N15 T1 T5 T12 T16"}
want |= {b: n for n, balls in SUPPLY.items() for b in balls.split()}
check(len(parts["U20"]["pins"]) == 256, "U20 has not 256 balls")
for ball in sorted(parts["U20"]["pins"]):
    check(net(f"U20.{ball}") == want.get(ball), f"ball {ball} is on {net(f'U20.{ball}')}, want {want.get(ball)}")

positions = [r.split(",") for r in (DOCS / "array-32.csv").read_text().splitlines() if r[0] in "-0123456789"]
check(len(positions) == 32, "array-32.csv has not 32 positions")
MICS = {"SPH0655LM4H-1": "C22376158", "SPH0641LU4H-1": "C2879853"}
for kind, size in ((k, h) for k in MICS for h in ("0.6", "0.8")):                        # 2 x 2 groups of 8, a pair on a line alike
    group = [p for p in positions if p[5:] == [kind, size]]
    check(len(group) == 8 and all(len([p for p in group if p[2] == q[2]]) == 2 for q in group), f"{kind}, hole {size}: not four whole pairs")
for i, (_, _, line, clock, select, kind, size) in enumerate(positions, 1):                          # MK1.. in the file's order
    on(f"MK{i}.1", f"PDM{line}"), on(f"MK{i}.4", f"MCLK{clock}"), on(f"MK{i}.2", f"VMIC_{clock}" if select == "1" else "GND")
    have = parts[f"MK{i}"]
    check((have["value"], have["lcsc"], have["footprint"]) == (kind, MICS.get(kind), f"wcam:Knowles_LGA-5_port{size}_ring1.2mm"), f"MK{i}: type or hole")
check((parts["U20"]["value"], parts["U20"]["lcsc"]) == ("LFE5U-25F-7BG256I", "C1550762"), "FPGA's order number")

# ---------------------------------------------------------------- microphones: line i has 2i+1 (SELECT high) and 2i+2, four to a clock net
OUTPUT = {1: "3", 3: "8", 2: "5", 4: "7", 5: "3", 6: "8", 7: "5", 0: "7"}                 # LMK1C1104 Y0-Y3 by clock net (8 as 0)
for line in range(16):
    group = line // 2 + 1
    for ref, high in ((f"MK{2 * line + 1}", True), (f"MK{2 * line + 2}", False)):
        on(f"{ref}.1", f"PDM{line}"), on(f"{ref}.4", f"MCLK{group}"), on(f"{ref}.3", "GND"), on(f"{ref}.5", f"VMIC_{group}")
        on(f"{ref}.2", f"VMIC_{group}" if high else "GND")
        check({net(f"C{ref[2:]}.1"), net(f"C{ref[2:]}.2")} == {f"VMIC_{group}", "GND"}, f"C{ref[2:]}")
for group in range(1, 9):
    between("VMIC", f"VMIC_{group}", "0", "feed of a clock net's microphones")
    out, mic = f"U{1 + (group > 4)}.{OUTPUT[group % 8]}", f"MK{4 * group}.4"
    series(out, "47nH", mic, f"clock net {group}")
    check([parts[r]["lcsc"] for r, _ in two_pin(net(out), net(mic))] == ["C27151"], f"clock net {group}: the coil is not C27151")
for i, u in enumerate(("U1", "U2")):
    on(f"{u}.1", f"CLKB{i}"), on(f"{u}.2", "VMIC"), on(f"{u}.6", "VMIC"), on(f"{u}.4", "GND")
    between(f"FCLK{i}", f"CLKB{i}", "33", "clock to a buffer")

# ---------------------------------------------------------------- PHY - transformer - flat cable's plug - jack
PAIRS = ("0_P", "0_N", "1_P", "1_N", "2_P", "2_N", "3_P", "3_N")
for name, phy, td, plug, jack in zip(PAIRS, (1, 2, 4, 5, 6, 7, 9, 10), (12, 11, 9, 8, 6, 5, 3, 2), (12, 11, 9, 8, 6, 5, 3, 2), (1, 2, 3, 6, 4, 5, 7, 8)):
    on(f"U23.{phy}", f"MDI{name}", "PHY"), on(f"T1.{td}", f"MDI{name}", "transformer")        # as T1001 on the carrier: dot to dot, 25 - n
    for node in (f"T1.{25 - td}", f"J5.{plug}", f"J2.{jack}"):
        on(node, f"LINE{name}", "cable side")
    check(len(nets[f"MDI{name}"]) == 2 and len(nets[f"LINE{name}"]) == 3, f"pair {name}: something else on it")
same("T1.1", "T1.4", "T1.7", "T1.10", what="PHY side's taps"), caps(net("T1.1"), "GND", ["100n 16V X7R"], "PHY side's taps")
common = net("C544.1")
for pin in (24, 21, 18, 15):
    between(net(f"T1.{pin}"), common, "75 1%", "cable side's tap")
check(len(nets[common]) == 5, "the four 75 ohm and their capacitor, nothing else")
caps(common, "CHASSIS", ["1n 2kV X7R"], "common of the 75 ohm")
on("J2.SH", "CHASSIS"), between("CHASSIS", "GND", "1n 2kV X7R", "shield"), between("CHASSIS", "GND", "1M", "shield")
for name, rail in (("CFG_EXT", "3V3"), ("CFG_LDO0", "3V3"), ("CFG_LDO1", "GND"), ("RXD1", "2V5"), ("PHYRSTB", "GND"), ("MDC", "GND")):
    between(name, rail, "4.7k", "strap or pull of the PHY")
between("MDIO", "2V5", "1.5k", "MDIO"), between("RSET", "GND", "2.49k 1%", "RSET")
series("J2.10", "1k", "U23.34", "green LED, active high as CFG_LDO1 is low"), on("J2.9", "GND")
on("J2.11", "CFG_LDO0", "yellow LED, active low as CFG_LDO0 is high"), between(net("J2.12"), "3V3", "1k", "yellow LED")
for pins_, name in (((3, 8, 38, 21, 30), "1V0"), ((11, 40), "3V3_PHYA"), ((29,), "3V3"), ((28,), "2V5"), ((41,), "GND")):
    for p in pins_:
        on(f"U23.{p}", name, "PHY")

# ---------------------------------------------------------------- the flat cable's plug: the table of array-link.md, and the other boards'
want = {}
for line in (DOCS / "boards/array-link.md").read_text().splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    for numbers, signal in zip(cells[::2], cells[1::2]):
        if re.fullmatch(r"\d+(-\d+|(, \d+)*)", numbers):
            a = [int(v) for v in re.findall(r"\d+", numbers)]
            a = range(a[0], a[1] + 1) if "-" in numbers else a
            names = re.findall(r"`(\w+)`", signal) or [signal]
            names = [names[0] + "_N", names[0] + "_P"] if "-, +" in signal else names
            want |= dict(zip(a, names if len(names) > 1 else names * len(a)))
check(sorted(want) == list(range(1, 41)), f"array-link.md gives {len(want)} of 40 pins")
HERE_ = {"5V": "5V_CAR", "2V2": "2V2_CAR", "DBG0": "DBG0_X", "DBG1": "DBG1_X", **{n: f"H_{n}" for n in ("TCK", "TMS", "TDI", "TDO")}}
for n, name in want.items():
    on(f"J5.{n}", HERE_.get(name, name.replace("MDI", "LINE")), "flat cable")
on("J5.MP", "GND")
check(parts["J5"]["lcsc"] == "C262674" and parts["J5"]["footprint"] == "wcam:FFC_40P_0.5mm_AFC01-S40FCA-00", "flat cable's plug")


def pins_of(file, ref):
    """{pin: last part of its net's name} of one part in another board's netlist, and that part's order number and footprint."""
    other = sexp(Path(file).read_text())
    part_, = [c for c in all_(all_(other, "components")[0], "comp") if one(c, "ref") == ref]
    lcsc = {one(p, "name"): one(p, "value") for p in all_(part_, "property")}.get("LCSC")
    return {one(q, "pin"): one(n, "name").rsplit("/", 1)[-1] for n in all_(all_(other, "nets")[0], "net") for q in all_(n, "node") if one(q, "ref") == ref}, lcsc


if len(sys.argv) > 3:
    for file, ref, turn in ((sys.argv[2], "J1", lambda n: n), (sys.argv[3], "J8", lambda n: 41 - n)):
        theirs, lcsc = pins_of(file, ref)
        check(lcsc == "C262674", f"{ref}: another plug")
        for n, name in want.items():
            have = theirs.get(str(turn(n)), "")
            power = name in ("GND", "5V", "2V2")
            check(have in (name, f"{name}_CAR") if power else have not in ("", "GND", "5V", "2V2"), f"{ref} of the other board, way {n} ({name}): {have}")
            if not power and name[:3] in ("MDI", "SCL", "SDA", "nJT") and ref == "J1":
                check(have == name.replace("MDI", "LINE"), f"array J1.{n} is {have}, not {name.replace("MDI", "LINE")}")
# JTAG from there: 74LVC125, on only while the carrier feeds and holds nJTAG_EN low
for a, y, oe, ina, outa in (("2", "3", "1", "H_TCK", "TCK"), ("5", "6", "4", "H_TMS", "TMS"), ("9", "8", "10", "H_TDI", "TDI"), ("12", "11", "13", "TDO", None)):
    on(f"U22.{a}", ina), on(f"U22.{oe}", "JTAG_OE")
    if outa:
        on(f"U22.{y}", outa)
series("U22.11", "330", "J5.31", "TDO to the carrier"), on("U22.14", "3V3"), on("U22.7", "GND")
on("Q771.1", "5V_CAR"), on("Q771.2", "nJTAG_EN"), on("Q771.3", "JTAG_OE"), between("JTAG_OE", "3V3", "100k", "'125 off")
between("H_TCK", "GND", "100k", "host side"), between("H_TMS", "3V3_MCU", "100k", "host side"), between("H_TDI", "3V3_MCU", "100k", "host side")
for p, name in ((1, "SCL"), (6, "SDA"), (2, "GND"), (4, "GND"), (5, "3V3_MCU")):
    on(f"U30.{p}", name, "thermometer")
ALLOWED = {"3V3_MCU": {"J5", "U30", "C558", "R772", "R773"}, "nJTAG_EN": {"J5", "Q771"}, "SCL": {"J5", "U30"}, "SDA": {"J5", "U30"}, "H_TDO": {"J5", "R770"},
           "2V2_CAR": {"J5", "C556", "U39"}, "5V_CAR": {"J5", "C555", "U38", "U39", "Q771", "Q902", "R911", "R915"}}
for name, refs in ALLOWED.items():
    check({r for r, _ in nets[name] if not r.startswith("#")} == refs, f"on {name}: {sorted({r for r, _ in nets[name]})}")

# ---------------------------------------------------------------- both sockets
for j, dp, dn, cc, esd, rail in (("J1", "U33.28", "U33.27", ("CC1", "CC2"), "D801", "VBUS_P"), ("J6", "U40.18", "U40.19", ("D_CC1", "D_CC2"), "D802", "VBUS_D")):
    same(f"{j}.A6", f"{j}.B6", dp, what="D+, no resistor"), same(f"{j}.A7", f"{j}.B7", dn, what="D-, no resistor")
    on(f"{j}.A5", cc[0]), on(f"{j}.B5", cc[1]), between(cc[0], "GND", "5.1k", "CC"), between(cc[1], "GND", "5.1k", "CC")
    check({net(f"{esd}.{p}") for p in (1, 2, 4, 5)} == {*cc, net(dp), net(dn)}, "ESD part")
    for a, b in ((1, 10), (2, 9), (4, 7), (5, 6)):
        same(f"{esd}.{a}", f"{esd}.{b}")
    for p in ("A4", "A9", "B4", "B9"):
        on(f"{j}.{p}", rail)
    direct = sum(farads(r) for r, _ in two_pin(rail, "GND", kinds="C"))
    check(1e-6 <= direct < 10e-6, f"{direct * 1e6:.1f} uF straight on {rail}")

# ---------------------------------------------------------------- "Program": CH347F (data sheet 1.4, table 4), alive on its port's VBUS only
for p, name in ((21, "3V3_CH"), (6, "3V3_CH"), (20, "GND"), (29, "GND")):
    on(f"U33.{p}", name, "CH347F")
on("U35.2", "VBUS_P"), on("U35.3", "3V3_CH"), on("U35.1", "GND")
check({r for r, _ in nets["3V3_CH"] if r[0] == "U"} == {"U33", "U35"}, "something else on 3V3_CH")
for p in (3, 10, 18):
    check(net(f"U33.{p}") is None, f"CH347F pin {p} (reset, pull-up inside; read at reset) is not open")
check({net("Y3.1"), net("Y3.2")} == {net("U33.1"), net("U33.2")} and parts["Y3"]["value"].startswith("8MHz"), "CH347F's crystal")
for p in (1, 2):
    between(net(f"U33.{p}"), "GND", "22p C0G", "CH347F's crystal")
SWITCH = {23: "TCK", 26: "TMS", 25: "TDI", 24: "TDO", 19: "UART_RX", 22: "UART_TX"}         # CH347F's pin: the FPGA's net, through U34, An to Bn
for p, name in SWITCH.items():
    b = next((int(q) for r, q in nets[name] if r == "U34"), None)
    check(b in range(11, 19), f"{name} is not at the switch")
    if name in ("TDO", "UART_TX"):
        same(f"U33.{p}", f"U34.{20 - b}", what=name)
    else:
        series(f"U33.{p}", "330", f"U34.{20 - b}", f"{name}: weaker than U22 or an adapter at J4")
    check({r for r, _ in nets[net(f"U34.{20 - b}")]} <= {"U34", "U33", "R806", "R807", "R808", "R809"}, f"{name}: something else on the CH347F's side")
on("U34.20", "3V3"), on("U34.10", "GND"), same("U34.19", "Q801.3"), on("Q801.2", "GND"), between(net("Q801.3"), "3V3", "100k", "switch open")
between("VBUS_P", net("Q801.1"), "10k", "switch"), between(net("Q801.1"), "GND", "100k", "switch")

# ---------------------------------------------------------------- "Data": USB3320C (DS00001792E, table 2-1, figure 8-1)
ULPI = {2: "NXT", 3: "D0", 4: "D1", 5: "D2", 6: "D3", 7: "D4", 9: "D5", 10: "D6", 13: "D7", 31: "DIR", 29: "STP", 27: "RESETB"}
for p, name in ULPI.items():
    on(f"U40.{p}", f"ULPI_{name}")
series("U40.1", "33", f"U20.{table['ULPI_CLK']}", "60 MHz"), between("ULPI_RESETB", "GND", "4.7k", "reset until the FPGA runs")
for p, name in {20: "3V3", 21: "3V3", 23: "3V3", 28: "1V8_USB", 30: "1V8_USB", 32: "1V8_USB", 8: "1V8_USB", 11: "1V8_USB", 14: "1V8_USB", 33: "GND", 26: "CLK24_USB"}.items():
    on(f"U40.{p}", name, "USB3320C (REFSEL 111: 24 MHz)")
for p in (12, 15, 16, 17, 25):
    check(net(f"U40.{p}") is None, f"USB3320C pin {p} is not open")
between(net("U40.24"), "GND", "8.06k 1%", "RBIAS"), series("U40.22", "10k", "J6.A4", "VBUS sense, device")
series("Y1.3", "150", "U40.26", "24 MHz"), series("Y1.3", "33", "U20.P11", "24 MHz")
on("U41.1", "2V2"), on("U41.3", "2V2"), on("U41.5", "1V8_USB")
between("VBUS_D", "USB_VBUS", "33k", "is Data plugged"), between("USB_VBUS", "GND", "35.7k 0.1%", "is Data plugged")      # 2.1 V at 4.4 V with 10 uA of input leakage, VIH is 2.0

# ---------------------------------------------------------------- JTAG pulls, pin row
for name, rail in (("TCK", "GND"), ("TMS", "3V3"), ("TDI", "3V3"), ("TDO", "3V3")):
    between(name, rail, "4.7k", "JTAG pull")
for p, name in enumerate((None, "GND", "TCK", "TMS", "TDI", "TDO", "UART_TX", "UART_RX", None, None, "GND", "GND"), 1):
    if name:
        on(f"J4.{p}", name, "pin row")
between(net("J4.1"), "3V3", "100", "pin row"), on("J4.9", "DBG0_X"), on("J4.10", "DBG1_X"), between(net("J4.9"), "DBG0", "33", "pin row"), between(net("J4.10"), "DBG1", "33", "pin row")

# ---------------------------------------------------------------- flash
for p, name in ((1, "CSSPIN"), (2, "MISO"), (5, "MOSI"), (6, "FLASH_CLK"), (8, "3V3"), (4, "GND")):
    on(f"U21.{p}", name, "flash")

# ---------------------------------------------------------------- supply: three eFuses onto 5V_SW, then the carrier before them
same("J3.1", "Q901.3"), on("J3.2", "GND"), check(parts["Q901"]["value"] == "AO3407A", "Q901: gate must bear 12 V"), on("Q901.2", "LAB_5V"), between(net("Q901.1"), "GND", "100k", "Q901")
check({r for r, _ in nets["VBUS_P"] if r[0] != "#"} == {"J1", "R803", "U35", "C806", "C901", "C902", "R901", "R902", "U31"}, f"on VBUS_P: {sorted({r for r, _ in nets['VBUS_P']})}")
check({r for r, _ in nets["VBUS_D"] if r[0] != "#"} == {"J6", "R823", "R828", "C921", "C922", "R921", "R922", "U36"}, f"on VBUS_D: {sorted({r for r, _ in nets['VBUS_D']})}")
for u, source in (("U31", "VBUS_P"), ("U36", "VBUS_D"), ("U37", "LAB_5V")):
    on(f"{u}.5", source), on(f"{u}.6", "5V_SW"), on(f"{u}.8", "GND"), between(source, net(f"{u}.1"), "470k", "eFuse EN")
    check(parts[u]["value"] == "TPS259470ARPWR", f"{u} is not the kind that blocks backwards")
    for p in (3, 4, 10):
        check(net(f"{u}.{p}") is None, f"eFuse pin {p} is not open")
    span((1.183, 1.223), one_r(source, net(f"{u}.2"), "OVLO"), one_r(net(f"{u}.2"), "GND", "OVLO"), 0.001, "eFuse cuts at", (5.4, 5.6))
    limit = 3334 / ohms(one_r(net(f"{u}.9"), "GND", "ILM"))
    near(limit, 1.34, "eFuse limit, A")
    slew = 2000e-12 / farads(one_r(net(f"{u}.7"), "GND", "dVdT", "C"))                    # V/ms
    near(slew, 0.606, "eFuse slew, V/ms")
for u, own, out in (("U38", "5V_SW", "5V_MUX"), ("U39", "2V2_REG", "2V2_MUX")):             # TPS2116, priority to VIN1, the carrier
    for p, name in ((3, out[:-3] + "CAR"), (6, own), (2, out), (7, out), (1, "GND"), (4, "CAR_PR"), (5, "5V_CAR")):
        on(f"{u}.{p}", name, "switch")
carrier_on = [vref * (1 + ohms(one_r("5V_CAR", "CAR_PR", "divider")) / ohms(one_r("CAR_PR", "GND", "divider"))) for vref in (0.92, 1.08)]
check(3.8 < carrier_on[0] and carrier_on[1] < 4.75, f"the carrier is taken from {carrier_on[0]:.2f}-{carrier_on[1]:.2f} V")
on("U38.8", "CAR_ON"), between("CAR_ON", "3V3", "10k", "open drain"), check(net("U39.8") is None, "U39.8 is not open")
between("5V_CAR", "GND", "1k", "empties the carrier's capacitors")
on("Q902.1", "5V_CAR"), on("Q902.2", "GND"), on("Q902.3", "EN_2V2"), on("U32.1", "EN_2V2"), between("EN_2V2", "5V", "100k", "own converter")
for a, b in (("5V_MUX", "5V"), ("2V2_MUX", "2V2"), (net("U3.1"), "VMIC"), ("3V3_REG", "3V3"), ("1V1_REG", "1V1")):
    r = between(a, b, "0", "link for a meter")
    check(r and parts[r]["footprint"].endswith("0805_2012Metric"), f"link {r} is not 0805")
divider = lambda vref, out, fb: vref * (1 + ohms(one_r(out, fb, "divider")) / ohms(one_r(fb, "GND", "divider")))
on("U32.4", "5V")
v22 = divider(0.6, "2V2_REG", net("U32.6"))
near(v22, 2.28, "2V2")
for p in (6, 7, 9, 10):
    on(f"U3.{p}", "VMIC_IN")
near(divider(0.8, net("U3.1"), net("U3.3")), 1.8, "VMIC")
near(divider(0.55, "1V1", net("U28.2")), 1.1, "1V1")
on("U28.6", "2V2"), on("U26.6", "5V"), on("U26.1", "5V"), on("U26.4", "3V3_REG"), on("U26.2", "GND"), on("U26.7", "GND"), on("U27.1", "3V3"), between("3V3", net("U28.4"), "10k", "core waits for 3.3 V"), between(net("U28.4"), "GND", "2.2u 16V X5R", "core waits")
for rail in ("5V_SW", "5V", "2V2", "VMIC", "1V8_LOG", "1V8_USB", "3V3", "2V5", "1V1", "1V0", *(f"MCLK{i}" for i in range(1, 9)), "CLKB0", "CLKB1", "PDM0", "PDM7", "PDM8", "PDM15"):
    check(any(r.startswith("TP") and net(f"{r}.2") == "GND" for r, _ in nets.get(rail, [])), f"no test point with ground on {rail}")

# ---------------------------------------------------------------- the board: ports at their positions, noisy parts away from them
board = sexp((HW / "tile/tile.kicad_pcb").read_text())
spot, holder = {}, {}
for f in all_(board, "footprint"):
    ref = next(p[2] for p in all_(f, "property") if p[1] == "Reference")
    holder[ref] = f
    spot[ref] = tuple(map(float, all_(all_(f, "transform")[0], "translate")[0][1:3]))
ports = [(150 - float(x), 100 - float(y)) for x, y, *_ in positions]                                                   # seen from the parts' side
for i, port in enumerate(ports, 1):                                                       # a microphone's origin is its port
    check(math.dist(spot[f"MK{i}"], port) < 0.002, f"MK{i}: port at {spot[f'MK{i}']}, not {port}")
    drill = [float(one(pad, "drill")) for pad in all_(holder[f"MK{i}"], "pad") if pad[2] == "np_thru_hole"]
    check(drill == [float(positions[i - 1][6])], f"MK{i}: hole of {drill} mm on the board")
near_port = lambda ref: min(math.dist(spot[ref], port) for port in ports)
cell = {r for rail in ("2V2_REG", "5V") for r, _ in two_pin(rail, "GND", kinds="C") if min(math.dist(spot[r], spot[u]) for u in ("U32", "L1")) < 8}       # the converter's own
for ref, p in parts.items():
    if re.search("X[57]R", p["value"]):                                                   # 1.5: half of the longest of them
        check(near_port(ref) - 1.5 >= 10, f"{ref}, class 2, is nearer than 10 mm to a port")
    if ref in {"U32", "L1", "U33", "U40"} | cell:
        check(near_port(ref) >= 25, f"{ref}, which switches, is nearer than 25 mm to a port: {near_port(ref):.1f}")

# loads, A: typical, peak (`power.md` 2: the array's own numbers, for this board an upper bound; USB3320C table 4-1; CH347F's data sheet;
# the network chip in power-down: an estimate)
load = {"mics": (0.072, 0.082), "banks": (0.01, 0.01), "core": (0.25, 0.40), "2V5": (0.07, 0.15), "phy, flash": (0.22, 0.32), "LEDs": (0.004, 0.004),
        "usb 3V3": (0.0075, 0.012), "usb 1V8": (0.035, 0.041)}
quiet = {"2V5": (0.03, 0.05), "phy, flash": (0.03, 0.05), "LEDs": (0, 0)}
CASES = {"network": load | {"usb 3V3": (0, 0), "usb 1V8": (0, 0)}, "network and data": load, "data at a phone": load | quiet, "carrier": load}
bulk = sum(farads(r) for r, _ in two_pin("5V", "GND", kinds="C"))
MAX = {"VMIC": 0.5, "1V1": 0.5, "1V8_USB": 0.5, "2V5": 1.0, "3V3": 1.0, "2V2": 2.0, "5V": 0.85 * limit}      # A; the eFuse's limit is good to 15 %
result = {}
for case, now in CASES.items():
    rows = []
    for i in (0, 1):
        total = lambda *names: sum(now[n][i] for n in names)
        v22_a = total("mics", "banks", "core", "usb 1V8")
        v33 = total("2V5", "phy, flash", "LEDs", "usb 3V3")
        own = 0 if case == "carrier" else v22_a * v22 / 5 / 0.85
        rows.append({"VMIC": total("mics", "banks"), "1V1": total("core"), "1V8_USB": total("usb 1V8"), "2V5": total("2V5"), "3V3": v33, "2V2": v22_a, "5V": v33 + own})
    result[case] = rows
    for rail, most in MAX.items():
        check(rows[1][rail] < most, f"{case}, {rail}: {rows[1][rail]:.2f} A peak, {most:.2f} allowed")
check(result["data at a phone"][1]["5V"] < 0.5, "more than 0.5 A at a phone")
check(1.15 * limit < 1.55, "the eFuse's limit is above what a 1.5 A port gives")
check(bulk * slew * 1e3 < 0.1, "inrush above 0.1 A")
check(bulk > 130e-6, "5V: too little against the dip between two USB ports")
exec(part("# ---------------------------------------------------------------- parts: order number", "# the module's pads are where"))
for e in errors:
    print("FAIL", e)
for case, rows in result.items():
    print(f"{case}:", "  ".join(f"{r} {rows[0][r]:.2f}/{rows[1][r]:.2f}" for r in MAX))
print("limits:", "  ".join(f"{r} {MAX[r]:.2f}" for r in MAX), f"A; inrush into {bulk * 1e6:.0f} uF: {bulk * slew * 1e6:.0f} mA")
print(f"{count} checks, {len(errors)} failed; {len(parts)} parts in the schematic, {bought} to fit")
sys.exit(1 if errors else 0)
