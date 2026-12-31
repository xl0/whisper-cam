#!/usr/bin/env python3
# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Checks what lets the array run alone at a PC: transformer and jack, the port "Program", the supply with its switches, and both builds, against
`docs/boards/array.md`, the data sheets and the small board, whose circuits these are. Microphones, clocks, balls: `check_array.py`. In hardware/array:

    kc export netlist -o OUT --variant default && python3 ../lib-tools/check_array_net.py OUT/array.net [TILE.net]

With the small board's netlist the parts that both have by the same circuit are compared by value and order number too.
The netlist's reader and the helpers are those of `check_carrier.py`, run from its source, as in `check_tile.py`."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
carrier = (HERE / "check_carrier.py").read_text()
part = lambda first, last: carrier[carrier.index(first):carrier.index(last)]
exec(part("import csv", "# ---------------------------------------------------------------- the module's pins").replace('HW / "carrier"', 'HW / "array"'))
errors[:] = [e for e in errors if not re.match(r"two nets are called (MCLK|VM)\d", str(e))]                  # the 13 uses of buffer.kicad_sch

# ---------------------------------------------------------------- PHY - transformer - flat cable's plug - jack
PAIRS = ("0_P", "0_N", "1_P", "1_N", "2_P", "2_N", "3_P", "3_N")
for name, phy, td, plug, jack in zip(PAIRS, (1, 2, 4, 5, 6, 7, 9, 10), (12, 11, 9, 8, 6, 5, 3, 2), (12, 11, 9, 8, 6, 5, 3, 2), (1, 2, 3, 6, 4, 5, 7, 8)):
    on(f"U23.{phy}", f"MDI{name}", "PHY"), on(f"T1.{td}", f"MDI{name}", "transformer")
    for node in (f"T1.{25 - td}", f"J1.{plug}", f"J2.{jack}"):
        on(node, f"LINE{name}", "cable side")
    check(len(nets[f"MDI{name}"]) == 2 and len(nets[f"LINE{name}"]) == 3, f"pair {name}: something else on it")
same("T1.1", "T1.4", "T1.7", "T1.10", what="PHY side's taps"), caps(net("T1.1"), "GND", ["100n 16V X7R"], "PHY side's taps")
common = net("C544.1")
for pin in (24, 21, 18, 15):
    between(net(f"T1.{pin}"), common, "75 1%", "cable side's tap")
check(len(nets[common]) == 5, "the four 75 ohm and their capacitor, nothing else")
caps(common, "CHASSIS", ["1n 2kV X7R"], "common of the 75 ohm")
on("J2.SH", "CHASSIS"), between("CHASSIS", "GND", "1n 2kV X7R", "shield"), between("CHASSIS", "GND", "1M", "shield")
series("J2.10", "1k", "U23.34", "green LED, active high as CFG_LDO1 is low"), on("J2.9", "GND")
on("J2.11", "CFG_LDO0", "yellow LED, active low as CFG_LDO0 is high"), between(net("J2.12"), "3V3", "1k", "yellow LED")

# ---------------------------------------------------------------- the carrier's side: nothing of the board's own rails on it
for pins_, name in (((17, 18, 23, 24), "5V_CAR"), ((19, 20, 21, 22), "2V2_CAR"), ((36,), "3V3_MCU")):
    for p in pins_:
        on(f"J1.{p}", name, "flat cable")
for a, y, oe, ina, outa in (("2", "3", "1", "H_TCK", "TCK"), ("5", "6", "4", "H_TMS", "TMS"), ("9", "8", "10", "H_TDI", "TDI"), ("12", "11", "13", "TDO", None)):
    on(f"U22.{a}", ina), on(f"U22.{oe}", "JTAG_OE")
    if outa:
        on(f"U22.{y}", outa)
series("U22.11", "330", "J1.31", "TDO to the carrier"), on("U22.14", "3V3"), on("U22.7", "GND")
on("Q771.1", "5V_CAR"), on("Q771.2", "nJTAG_EN"), on("Q771.3", "JTAG_OE"), between("JTAG_OE", "3V3", "100k", "'125 off")
between("H_TCK", "GND", "100k", "host side"), between("H_TMS", "3V3_MCU", "100k", "host side"), between("H_TDI", "3V3_MCU", "100k", "host side")
ALLOWED = {"3V3_MCU": {"J1", "U30", "C558", "R772", "R773"}, "nJTAG_EN": {"J1", "Q771"}, "SCL": {"J1", "U30"}, "SDA": {"J1", "U30"}, "H_TDO": {"J1", "R770"},
           "2V2_CAR": {"J1", "C556", "C564", "C565", "C566", "C567", "C912", "U39", "R909", "R914"},
           "5V_CAR": {"J1", "C555", "C560", "C561", "C562", "C563", "C911", "U38", "U39", "Q771", "Q902", "R911", "R915", "R906"}}
for name, refs in ALLOWED.items():
    check({r for r, _ in nets[name] if not r.startswith("#")} == refs, f"on {name}: {sorted({r for r, _ in nets[name]})}")

# ---------------------------------------------------------------- port "Program" and the CH347F, alive on its VBUS only
same("J3.A6", "J3.B6", "U33.28", what="D+, no resistor"), same("J3.A7", "J3.B7", "U33.27", what="D-, no resistor")
on("J3.A5", "CC1"), on("J3.B5", "CC2"), between("CC1", "GND", "5.1k", "CC"), between("CC2", "GND", "5.1k", "CC")
check({net(f"D801.{p}") for p in (1, 2, 4, 5)} == {"CC1", "CC2", net("U33.28"), net("U33.27")}, "ESD part")
for a, b in ((1, 10), (2, 9), (4, 7), (5, 6)):
    same(f"D801.{a}", f"D801.{b}")
for p in ("A4", "A9", "B4", "B9"):
    on(f"J3.{p}", "VBUS_P")
direct = sum(farads(r) for r, _ in two_pin("VBUS_P", "GND", kinds="C"))
check(1e-6 <= direct < 10e-6, f"{direct * 1e6:.1f} uF straight on VBUS_P")
for p, name in ((21, "3V3_CH"), (6, "3V3_CH"), (20, "GND"), (29, "GND")):
    on(f"U33.{p}", name, "CH347F")
on("U35.2", "VBUS_P"), on("U35.3", "3V3_CH"), on("U35.1", "GND")
check({r for r, _ in nets["3V3_CH"] if r[0] == "U"} == {"U33", "U35"}, "something else on 3V3_CH")
for p in (3, 10, 18):
    check(net(f"U33.{p}") is None, f"CH347F pin {p} (reset, pull-up inside; read at reset) is not open")
check({net("Y3.1"), net("Y3.2")} == {net("U33.1"), net("U33.2")} and parts["Y3"]["value"].startswith("8MHz"), "CH347F's crystal")
for p in (1, 2):
    between(net(f"U33.{p}"), "GND", "22p C0G", "CH347F's crystal")
for p, name in {23: "TCK", 26: "TMS", 25: "TDI", 24: "TDO", 19: "UART_RX", 22: "UART_TX"}.items():       # CH347F's pin: the FPGA's net, An to Bn
    b = next((int(q) for r, q in nets[name] if r == "U34"), None)
    check(b in range(11, 19), f"{name} is not at the switch")
    if name in ("TDO", "UART_TX"):
        same(f"U33.{p}", f"U34.{20 - b}", what=name)
    else:
        series(f"U33.{p}", "330", f"U34.{20 - b}", f"{name}: weaker than U22")
on("U34.20", "3V3"), on("U34.10", "GND"), same("U34.19", "Q801.3"), on("Q801.2", "GND"), between(net("Q801.3"), "3V3", "100k", "switch open")
between("VBUS_P", net("Q801.1"), "10k", "switch"), between(net("Q801.1"), "GND", "100k", "switch")
for ball, name in {"R12": "UART_TX", "T13": "UART_RX", "M16": "CAR_ON"}.items():                         # bank 3; UART as on the small board
    on(f"U20.{ball}", name)

# ---------------------------------------------------------------- supply
check({r for r, _ in nets["VBUS_P"] if r[0] != "#"} == {"J3", "R803", "U35", "C806", "C901", "C902", "R901", "R902", "U31"}, "on VBUS_P")
check({r for r, _ in nets["5V_SW"] if r[0] != "#"} == {"U31", "U38", "C910", "C914", "TP18"}, "on 5V_SW")
on("U31.5", "VBUS_P"), on("U31.6", "5V_SW"), on("U31.8", "GND"), between("VBUS_P", net("U31.1"), "470k", "eFuse EN")
check(parts["U31"]["value"] == "TPS259470ARPWR", "U31 is not the kind that blocks backwards")
for p in (3, 4, 10):
    check(net(f"U31.{p}") is None, f"eFuse pin {p} is not open")
span((1.183, 1.223), one_r("VBUS_P", net("U31.2"), "OVLO"), one_r(net("U31.2"), "GND", "OVLO"), 0.001, "eFuse cuts at", (5.4, 5.6))
limit = 3334 / ohms(one_r(net("U31.9"), "GND", "ILM"))
near(limit, 1.34, "eFuse limit, A")
slew = 2000e-12 / farads(one_r(net("U31.7"), "GND", "dVdT", "C"))                                       # V/ms
for u, own, out in (("U38", "5V_SW", "5V"), ("U39", "2V2_REG", "2V2")):                                  # TPS2116, priority to VIN1, the carrier
    for p, name in ((3, out + "_CAR"), (6, own), (2, out), (7, out), (1, "GND"), (4, "CAR_PR"), (5, "5V_CAR")):
        on(f"{u}.{p}", name, "switch")
carrier_on = [vref * (1 + ohms(one_r("5V_CAR", "CAR_PR", "divider")) / ohms(one_r("CAR_PR", "GND", "divider"))) for vref in (0.92, 1.08)]
check(3.8 < carrier_on[0] and carrier_on[1] < 4.75, f"the carrier is taken from {carrier_on[0]:.2f}-{carrier_on[1]:.2f} V")
on("U38.8", "CAR_ON"), between("CAR_ON", "3V3", "10k", "open drain"), check(net("U39.8") is None, "U39.8 is not open")
between("5V_CAR", "GND", "1k", "empties the carrier's capacitors"), on("U26.6", "5V"), on("U26.1", "5V"), on("U26.4", "3V3_REG"), on("U26.7", "GND")
on("Q902.1", "5V_CAR"), on("Q902.2", "GND"), on("Q902.3", "EN_2V2"), on("U32.1", "EN_2V2"), between("EN_2V2", "5V", "100k", "own converter")
on("U32.4", "5V"), same("U32.3", "L1.1"), on("L1.2", "2V2_REG")
v22 = 0.6 * (1 + ohms(one_r("2V2_REG", net("U32.6"), "divider")) / ohms(one_r(net("U32.6"), "GND", "divider")))
near(v22, 2.28, "2V2")
links = {"R906": ("5V_CAR", "5V"), "R909": ("2V2_CAR", "2V2"), "R914": ("2V2_CAR", "2V2")}
for r, ends in links.items():
    check({net(f"{r}.1"), net(f"{r}.2")} == set(ends) and parts[r]["value"] == "0", f"link {r}")

# the coils at the clock buffers' outputs; which nets they join: `check_array.py` (here the 13 sheets' MCLK nets share their names)
for n in range(1, 53):
    check((parts[f"R{n}"]["value"], parts[f"R{n}"]["lcsc"]) == ("47nH", "C27151"), f"R{n}: not 47 nH, C27151")

# ---------------------------------------------------------------- the two builds: default = at a PC, `camera` = in the camera
fitted = {"default": set(), "camera": set()}
for c in all_(all_(sexp(Path(sys.argv[1]).read_text()), "components")[0], "comp"):
    ref, dnp = one(c, "ref"), any(one(p, "name") == "dnp" for p in all_(c, "property"))
    own = {one(v, "name"): {one(p, "name"): one(p, "value") for p in all_(v, "property")} for vs in all_(c, "variants") for v in all_(vs, "variant")}
    camera = own.get("camera", {}).get("dnp")
    if not dnp:
        fitted["default"].add(ref)
    if (camera == "0" if camera is not None else not dnp):
        fitted["camera"].add(ref)
check(not fitted["default"] & set(links), "a link beside its switch: USB would feed the carrier")
check(set(links) <= fitted["camera"], "a link is missing in the camera build")
gone = fitted["default"] - fitted["camera"]
NEW = {"J2", "J3", "L1", "D801", "U31", "U32", "U33", "U34", "U35", "U38", "U39", "Q801", "Q902", "Y3", "R735", "R736", "R901", "R902", "R903", "R905", "R907", "R908",
       "R910", "R911", "R912", "R915", *(f"R80{i}" for i in range(1, 10)), *(f"C80{i}" for i in range(1, 9)),
       *(f"C{n}" for n in (901, 902, 903, 904, 905, 906, 907, 908, 909, 910, 911, 912, 914, 917, 918))}
check(gone == NEW, f"left out in the camera: {sorted(gone ^ NEW)} differ")

# loads, A: typical, peak (`docs/boards/array.md` 6)
rails = {"2V2": (0.70, 0.92), "3V3": (0.29, 0.47)}
total = [rails["3V3"][i] + rails["2V2"][i] * v22 / 5 / 0.87 for i in (0, 1)]
check(total[1] < 0.85 * limit, f"{total[1]:.2f} A at USB, the eFuse may cut at {0.85 * limit:.2f}")
check(1.15 * limit < 1.55, "the eFuse's limit is above what a 1.5 A port gives")
bulk = sum(farads(r) for r, _ in two_pin("5V", "GND", kinds="C"))
if len(sys.argv) > 2:                                                                                    # value and order number as on the small board
    small = {one(c, "ref"): (one(c, "value"), {one(p, "name"): one(p, "value") for p in all_(c, "property")}.get("LCSC"))
             for c in all_(all_(sexp(Path(sys.argv[2]).read_text()), "components")[0], "comp")}
    for ref in sorted(NEW - {"J3", "C911", "C912"} | {"T1", "R711", "R712", "R713", "R714", "R737", "C542", "C543", "C544"}):
        check((parts[ref]["value"], parts[ref]["lcsc"]) == small.get(ref), f"{ref}: {parts[ref]['value']} {parts[ref]['lcsc']}, the small board has {small.get(ref)}")
exec(part("footprints = {}\n", "# the module's pads are where"))                                          # order numbers, footprints, 3D models
for e in errors:
    print("FAIL", e)
print(f"at USB: 5V {total[0]:.2f}/{total[1]:.2f} A of {0.85 * limit:.2f}, 2V2 {v22:.2f} V; inrush into {bulk * 1e6:.0f} uF: {bulk * slew * 1e6:.0f} mA")
print(f"{count} checks, {len(errors)} failed; fitted: {len(fitted['default'])} at a PC, {len(fitted['camera'])} in the camera")
sys.exit(1 if errors else 0)
