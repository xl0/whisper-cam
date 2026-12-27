#!/usr/bin/env python3
# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Checks the 32-microphone board's schematic against `docs/tile-requirements.md`, the data sheets, and the FPGA's balls against those
of the array (`gateware/scripts/pins.py`). The expectations are written here from the documents. In hardware/tile:

    kc export netlist -o OUT && python3 ../lib-tools/check_tile.py OUT/tile.net

The netlist's reader and the helpers (`net`, `on`, `between`, `near`, ...) are those of `check_carrier.py`: its head up to the first
check, and its last part on order numbers, footprints and 3D models, are run from its source."""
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
        for port, ball in array.items() if not port.startswith("pdm")}
check(len(want) == 18, f"{len(want)} balls from the array beside the microphones', not 18")
want |= {"N8": "CSSPIN", "R8": "SN", "T8": "MOSI", "T7": "MISO", "N9": "MCLK", "R9": "PROGRAMN", "T9": "INITN", "P9": "DONE", "P10": "CFG1",
         "N10": "GND", "R10": "GND", "T10": "TCK", "R11": "TDI", "T11": "TMS", "M10": "TDO", "P7": "DBG0", "R6": "DBG1"}
# the table in the specification: `| 0 | A6 |`-like cells "Line, ball" and the two clocks
spec = (DOCS / "tile-requirements.md").read_text()
table = dict(re.findall(r"`(PDM\d+|FCLK[01]|UART_[TR]X)` ([A-T]\d+)", spec))
check(len(table) == 20, f"the specification gives {len(table)} balls of its own, not 20")
data, clocks = ({b for p, b in array.items() if p.startswith(x)} for x in ("pdm_d", "pdm_clk"))
for name, ball in table.items():
    if name[0] != "U":
        check(ball in (data if name[0] == "P" else clocks), f"{name}: {ball} is no such ball of the array")
    check(ball not in want, f"{name}: {ball} is taken")
    want[ball] = name
SUPPLY = {"1V1": "G6 G7 G9 L8 L9 L10", "2V5_AUX": "G11 L7", "1V8_LOG": "F6 F7 F10 F11 J6 J7 H6 H7", "2V5": "H11 J11", "3V3": "K11 L11 L6",
          "GND": "A1 A16 D2 D15 F8 F9 G8 G10 H1 H8 H9 H10 H16 J8 J9 J10 K6 K7 K8 K9 K10 N2 N15 T1 T5 T12 T16"}
want |= {b: n for n, balls in SUPPLY.items() for b in balls.split()}
check(len(parts["U20"]["pins"]) == 256, "U20 has not 256 balls")
for ball in sorted(parts["U20"]["pins"]):
    check(net(f"U20.{ball}") == want.get(ball), f"ball {ball} is on {net(f'U20.{ball}')}, want {want.get(ball)}")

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
    series(f"U{1 + (group > 4)}.{OUTPUT[group % 8]}", "0", f"MK{4 * group}.4", f"clock net {group}")
for i, u in enumerate(("U1", "U2")):
    on(f"{u}.1", f"CLKB{i}"), on(f"{u}.2", "VMIC"), on(f"{u}.6", "VMIC"), on(f"{u}.4", "GND")
    between(f"FCLK{i}", f"CLKB{i}", "33", "clock to a buffer")

# ---------------------------------------------------------------- PHY and jack
for pin, name in zip((1, 2, 4, 5, 6, 7, 9, 10), ("0_P", "0_N", "1_P", "1_N", "2_P", "2_N", "3_P", "3_N")):
    on(f"U23.{pin}", f"MDI{name}", "PHY")
for pin, name in zip((2, 3, 4, 7, 5, 6, 8, 9), ("0_P", "0_N", "1_P", "1_N", "2_P", "2_N", "3_P", "3_N")):      # HR911130C, p. 1
    on(f"J2.{pin}", f"MDI{name}", "jack")
check(nets[net("J2.1")] and {r for r, _ in nets[net("J2.1")]} == {"J2", "C542"}, "the jack's tap has more than its capacitor")
between(net("J2.1"), "GND", "100n 16V X7R", "the jack's common centre tap")
same("J2.10", "J2.SH"), between("CHASSIS", "GND", "1n 2kV X7R", "shield"), between("CHASSIS", "GND", "1M", "shield")
for name, rail in (("CFG_EXT", "3V3"), ("CFG_LDO0", "3V3"), ("CFG_LDO1", "GND"), ("RXD1", "2V5"), ("PHYRSTB", "GND"), ("MDC", "GND")):
    between(name, rail, "4.7k", "strap or pull of the PHY")
between("MDIO", "2V5", "1.5k", "MDIO"), between("RSET", "GND", "2.49k 1%", "RSET")
series("J2.11", "1k", "U23.34", "green LED, active high as CFG_LDO1 is low"), on("J2.12", "GND")
on("J2.13", "CFG_LDO0", "yellow LED, active low as CFG_LDO0 is high"), between(net("J2.14"), "3V3", "1k", "yellow LED")
for pins_, name in (((3, 8, 38, 21, 30), "1V0"), ((11, 40), "3V3_PHYA"), ((29,), "3V3"), ((28,), "2V5"), ((41,), "GND")):
    for p in pins_:
        on(f"U23.{p}", name, "PHY")

# ---------------------------------------------------------------- USB: CH347F (data sheet 1.4, table 4), JTAG and UART
for p in ("A6", "B6"):
    same(f"J1.{p}", "U33.28", what="D+, no resistor")
for p in ("A7", "B7"):
    same(f"J1.{p}", "U33.27", what="D-, no resistor")
for cc in ("A5", "B5"):
    between(net(f"J1.{cc}"), "GND", "5.1k", "CC")
check(net("J1.A5") != net("J1.B5"), "the two CC pins are joined")
check({net(f"D801.{p}") for p in (1, 2, 4, 5)} == {"CC1", "CC2", "USB_DP", "USB_DN"}, "ESD part")
for a, b in ((1, 10), (2, 9), (4, 7), (5, 6)):
    same(f"D801.{a}", f"D801.{b}")
for p in ("A4", "A9", "B4", "B9"):
    on(f"J1.{p}", "VBUS")
for p, name in ((21, "3V3"), (6, "3V3"), (20, "GND"), (29, "GND"), (24, "TDO"), (22, "UART_TX")):
    on(f"U33.{p}", name, "CH347F")
for p, name in ((23, "TCK"), (26, "TMS"), (25, "TDI"), (19, "UART_RX")):
    between(net(f"U33.{p}"), name, "330", "CH347F's output, weaker than an adapter at J4")
for p in (10, 18):
    check(net(f"U33.{p}") is None, f"CH347F pin {p} (read at reset) is not open")
check({net("Y3.1"), net("Y3.2")} == {net("U33.1"), net("U33.2")} and parts["Y3"]["value"].startswith("8MHz"), "CH347F's crystal")
for p in (1, 2):
    between(net(f"U33.{p}"), "GND", "22p C0G", "CH347F's crystal")
on("Q802.3", net("U33.3")), on("Q802.2", "GND"), same("Q802.1", "Q801.3"), on("Q801.2", "GND")
between(net("Q801.3"), "3V3", "100k", "reset"), between("VBUS", net("Q801.1"), "10k", "reset"), between(net("Q801.1"), "GND", "100k", "reset")
for name, rail in (("TCK", "GND"), ("TMS", "3V3"), ("TDI", "3V3"), ("TDO", "3V3")):
    between(name, rail, "4.7k", "JTAG pull")
for p, name in enumerate((None, "GND", "TCK", "TMS", "TDI", "TDO", "UART_TX", "UART_RX", None, None, "GND", "GND"), 1):
    if name:
        on(f"J4.{p}", name, "pin row")
between(net("J4.1"), "3V3", "100", "pin row"), between(net("J4.9"), "DBG0", "33", "pin row"), between(net("J4.10"), "DBG1", "33", "pin row")

# ---------------------------------------------------------------- flash
for p, name in ((1, "CSSPIN"), (2, "MISO"), (5, "MOSI"), (6, "FLASH_CLK"), (8, "3V3"), (4, "GND")):
    on(f"U21.{p}", name, "flash")

# ---------------------------------------------------------------- supply: one source, eFuse, rails
on("JP1.1", "VBUS"), on("JP1.2", "VIN"), same("JP1.3", "Q901.2"), same("J3.1", "Q901.3"), on("J3.2", "GND"), between(net("Q901.1"), "GND", "100k", "Q901")
check({r for r, _ in nets["VBUS"]} == {"J1", "JP1", "R803"}, f"on VBUS: {sorted({r for r, _ in nets['VBUS']})}")
on("U31.5", "VIN"), on("U31.6", "5V_SW"), on("U31.8", "GND"), between("VIN", net("U31.1"), "470k", "eFuse EN")
for p in (3, 4, 10):
    check(net(f"U31.{p}") is None, f"eFuse pin {p} is not open")
span((1.183, 1.223), one_r("VIN", net("U31.2"), "OVLO"), one_r(net("U31.2"), "GND", "OVLO"), 0.001, "eFuse cuts at", (5.4, 5.6))
limit = 3334 / ohms(one_r(net("U31.9"), "GND", "ILM"))
near(limit, 1.34, "eFuse limit, A")
slew = 2000e-12 / farads(one_r(net("U31.7"), "GND", "dVdT", "C"))                        # V/ms
near(slew, 0.606, "eFuse slew, V/ms")
for a, b in (("5V_SW", "5V"), ("2V2_REG", "2V2"), (net("U3.1"), "VMIC"), ("3V3_REG", "3V3"), ("1V1_REG", "1V1")):
    r = between(a, b, "0", "link for a meter")
    check(r and parts[r]["footprint"].endswith("0805_2012Metric"), f"link {r} is not 0805")
divider = lambda vref, out, fb: vref * (1 + ohms(one_r(out, fb, "divider")) / ohms(one_r(fb, "GND", "divider")))
for p in (1, 4):
    on(f"U32.{p}", "5V")
v22 = divider(0.6, "2V2_REG", net("U32.6"))
near(v22, 2.28, "2V2")
for p in (6, 7, 9, 10):
    on(f"U3.{p}", "VMIC_IN")
near(divider(0.8, net("U3.1"), net("U3.3")), 1.8, "VMIC")
near(divider(0.55, "1V1", net("U28.2")), 1.1, "1V1")
on("U28.6", "2V2"), on("U26.1", "5V"), on("U27.1", "3V3"), between("3V3", net("U28.4"), "10k", "core waits for 3.3 V"), between(net("U28.4"), "GND", "2.2u 16V X5R", "core waits")
for rail in ("VIN", "5V", "2V2", "VMIC", "1V8_LOG", "3V3", "2V5", "1V1", "1V0", *(f"MCLK{i}" for i in range(1, 9)), "CLKB0", "CLKB1", "PDM0", "PDM7", "PDM8", "PDM15"):
    check(any(r.startswith("TP") and net(f"{r}.2") == "GND" for r, _ in nets.get(rail, [])), f"no test point with ground on {rail}")

# loads, A: typical, peak (`power.md` 2: the array's own numbers, for this board an upper bound; CH347F: its data sheet)
load = {"mics": (0.072, 0.082), "banks": (0.01, 0.01), "core": (0.25, 0.40), "2V5": (0.07, 0.15), "phy, flash": (0.22, 0.32), "ch347": (0.038, 0.050), "LEDs": (0.004, 0.004)}
total = lambda i, *names: sum(load[n][i] for n in names)
rows = []
for i in (0, 1):
    vmic, core, v25 = total(i, "mics", "banks"), total(i, "core"), total(i, "2V5")
    v33 = v25 + total(i, "phy, flash", "ch347", "LEDs")
    buck = vmic + core
    v5 = v33 + buck * v22 / 5 / 0.85
    rows.append(dict(VMIC=vmic, **{"1V1": core, "2V5": v25, "3V3": v33, "2V2": buck, "5V": v5}))
MAX = {"VMIC": 0.5, "1V1": 0.5, "2V5": 1.0, "3V3": 1.0, "2V2": 2.0, "5V": 0.85 * limit}       # A; the eFuse's limit is good to 15 %
for rail, most in MAX.items():
    check(rows[1][rail] < most, f"{rail}: {rows[1][rail]:.2f} A peak, {most:.2f} allowed")
check(1.15 * limit < 1.55, "the eFuse's limit is above what a 1.5 A port gives")
bulk = sum(farads(r) for r, _ in two_pin("5V", "GND", kinds="C"))
check(sum(farads(r) for r, _ in two_pin("VIN", "GND", kinds="C")) <= 10e-6, "more than 10 uF straight on VBUS")

exec(part("# ---------------------------------------------------------------- parts: order number", "# the module's pads are where"))
for e in errors:
    print("FAIL", e)
print("  ".join(f"{r} {rows[0][r]:.2f}/{rows[1][r]:.2f} of {MAX[r]:.2f} A" for r in MAX), f" inrush into {bulk * 1e6:.0f} uF: {bulk * slew * 1e6:.0f} mA")
print(f"{count} checks, {len(errors)} failed; {len(parts)} parts in the schematic, {bought} to fit")
sys.exit(1 if errors else 0)
