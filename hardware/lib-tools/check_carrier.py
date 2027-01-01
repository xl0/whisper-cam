#!/usr/bin/env python3
# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Checks the carrier's schematic against its specification: `docs/boards/carrier.md`, `docs/boards/power.md` 3 and 5,
`docs/boards/array-link.md`, `docs/radxa-cm5-pins.csv`, `docs/radxa-cm5-footprint.csv`. The expectations are written here
from the documents, not taken from the script that drew the schematic. In hardware/carrier:

    kc export netlist -o OUT && python3 ../lib-tools/check_carrier.py OUT/carrier.net"""
import csv
import re
import sys
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
DOCS, PROJECT = HW.parent / "docs", HW / "carrier"
KICAD = [Path("/usr/share/kicad"), Path("/usr/share/kicad-nightly")]
errors, count = [], 0


def check(ok, what):
    global count
    count += 1
    if not ok:
        errors.append(what)


# ---------------------------------------------------------------- the netlist
def sexp(text):
    stack = [[]]
    for token in re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', text):
        if token == "(":
            stack.append([])
        elif token == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(token[1:-1].replace('\\"', '"') if token.startswith('"') else token)
    return stack[0][0]


def all_(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def one(node, name, default=""):
    found = all_(node, name)
    return found[0][1] if found and len(found[0]) > 1 else default


tree = sexp(Path(sys.argv[1]).read_text())
libpins = {}
for p in all_(all_(tree, "libparts")[0], "libpart"):
    libpins[one(p, "lib"), one(p, "part")] = {one(q, "num") for q in all_(all_(p, "pins")[0], "pin")} if all_(p, "pins") else set()
parts = {}
for c in all_(all_(tree, "components")[0], "comp"):
    properties = {one(p, "name"): one(p, "value") for p in all_(c, "property")}
    source = all_(c, "libsource")[0]
    parts[one(c, "ref")] = dict(value=one(c, "value"), footprint=one(c, "footprint"), lcsc=properties.get("LCSC", ""),
                                dnp="dnp" in properties, bom="exclude_from_bom" not in properties,
                                pins=libpins[one(source, "lib"), one(source, "part")])
net_of, nets = {}, {}
for n in all_(all_(tree, "nets")[0], "net"):
    # a net's name without the sheet it is named on: "/Converters/ENM" is ENM
    name = one(n, "name")
    if not name.startswith(("Net-(", "unconnected-")):
        name = name.rsplit("/", 1)[-1]
    check(name not in nets, f"two nets are called {name}: {one(n, 'name')}")
    nets[name] = [(one(q, "ref"), one(q, "pin")) for q in all_(n, "node")]
    for node in nets[name]:
        net_of[node] = name


def net(node):
    """'U1.3' -> its net's name, None if it is open."""
    ref, pin = node.rsplit(".", 1)
    name = net_of.get((ref, pin))
    return None if name is None or name.startswith("unconnected-") else name


def two_pin(a, b=None, kinds="RCLF"):
    """Parts between nets a and b (b None: anything): [(ref, the other net)]."""
    out = []
    for ref, pin in nets.get(a, []):
        if re.match(rf"(?:{'|'.join(kinds)}|JP)\d", ref) and len(parts[ref]["pins"]) == 2:
            other = net(f"{ref}.{'2' if pin == '1' else '1'}")
            if b is None or other == b:
                out.append((ref, other))
    return out


def between(a, b, value, what, fitted=True, n=1):
    found = [r for r, _ in two_pin(a, b) if parts[r]["value"] == value]
    check(len(found) == n, f"{what}: want {n} x '{value}' between {a} and {b}, found {[(r, parts[r]['value']) for r, _ in two_pin(a, b)]}")
    for r in found:
        check(parts[r]["dnp"] != fitted, f"{what}: {r} should be {'fitted' if fitted else 'DNP'}")
    return found[0] if found else None


def same(node, *others, what=""):
    a = net(node)
    for other in others:
        check(a is not None and a == net(other), f"{what} {node} ({a}) and {other} ({net(other)}) are not one net")


def on(node, name, what=""):
    check(net(node) == name, f"{what} {node} is on {net(node)}, not {name}")


def series(a, value, b, what, fitted=True):
    """Pin a and pin b, with one part of `value` between them."""
    check(net(a) is not None and net(b) is not None and net(a) != net(b), f"{what}: {a} {net(a)}, {b} {net(b)}")
    if net(a) and net(b):
        between(net(a), net(b), value, what, fitted)


def ohms(ref):
    m = re.match(r"([\d.]+)([kM]?)", parts[ref]["value"])
    return float(m[1]) * {"": 1, "k": 1e3, "M": 1e6}[m[2]]


def farads(ref):
    m = re.match(r"([\d.]+)([pnu])", parts[ref]["value"])
    return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m[2]]


def one_r(a, b, what, kind="R"):
    found = [r for r, _ in two_pin(a, b, kinds=kind) if not parts[r]["dnp"]]
    check(len(found) == 1, f"{what}: {len(found)} x {kind} between {a} and {b}: {found}")
    return found[0] if found else None


def span(vref, top, bottom, tol, what, window):
    low = vref[0] * (1 + ohms(top) * (1 - tol) / ohms(bottom) / (1 + tol))
    high = vref[1] * (1 + ohms(top) * (1 + tol) / ohms(bottom) / (1 - tol))
    check(window[0] - 0.05 <= low and high <= window[1] + 0.05, f"{what}: {low:.3f}-{high:.3f} V, specified {window[0]}-{window[1]} V (given to 0.1 V)")


def near(got, want, what, rel=0.011):
    check(abs(got - want) <= rel * want, f"{what}: {got:.4g}, specified {want:.4g}")


def caps(a, b, values, what):
    found = sorted(parts[r]["value"] for r, _ in two_pin(a, b, kinds="C") if not parts[r]["dnp"])
    check(found == sorted(values), f"{what}: capacitors {found}, specified {sorted(values)}")


# ---------------------------------------------------------------- the module's pins
MODULE = {"U13-A": "XA1", "U13-B": "XB1", "J1": "XJ1"}
pins = list(csv.DictReader(open(DOCS / "radxa-cm5-pins.csv")))
check(len(pins) == 300, "pin table: not 300 pins")
XA = lambda n: f"XA1.{n}"
XB = lambda n: f"XB1.{n}"
XJ = lambda n: f"XJ1.{n}"
# every pin the specification uses; all others, but supplies and ground, stay open
USED = {XA(n) for n in (3, 4, 5, 6, 9, 10, 11, 12, 21, 28, 30, 31, 51, 55, 57, 61, 62, 63, 67, 69, 73, 75, 78, 92, 93, 99, 100)}
USED |= {XA(56)}                                                # time marks from the FPGA
USED |= {XA(n) for n in (24, 35, 36, 38)}                       # radio off; the camera head's I2C and switch
USED |= {XB(n) for n in (115, 117, 121, 123, 127, 129, 133, 135, 139, 141)}    # the camera head's MIPI lanes
USED |= {XB(n) for n in (102, 103, 105, 106, 109, 110, 112, 116, 118, 122, 124, 151, 153, 170, 172, 176, 178, 182, 184, 188, 190, 199, 200)}
USED |= {XJ(n) for n in (18, 24, 26, 40, 45, 47, 63, 65, 69, 71, 74, 89)}
for row in pins:
    node, signal = f"{MODULE[row['connector']]}.{row['pin']}", row["radxa_cm5_signal"]
    supply = {"GND": "GND", "VCC_SYSIN": "VM", "VCC_3V3_S3": "3V3_HOST", "VCC_1V8_S0": "1V8_HOST"}.get(signal)
    if supply:
        on(node, supply, f"module {signal}:")
    elif node in USED:
        check(net(node) is not None, f"module {node} {signal} is open")
    else:
        check(net(node) is None, f"module {node} {signal} should be open, is on {net(node)}")
for group, size in (([XA(n) for n in (77, 79, 81, 83, 85, 87)], 6), ([XA(84), XA(86), XJ(92)], 3), ([XA(88), XA(90)], 2)):
    check(len(group) == size, "supply pins")

# HDMI, Ethernet, PCIe, USB, JTAG, ... pin to pin
for xb, j in zip((170, 172, 176, 178, 182, 184, 188, 190), (1, 3, 4, 6, 7, 9, 10, 12)):
    series(XB(xb), "0", f"J3.{j}", "HDMI")
for xb, j in ((151, 13), (153, 19), (199, 16), (200, 15)):
    same(XB(xb), f"J3.{j}", what="HDMI")
for pin in ("2", "5", "8", "11", "17", "SH"):
    on(f"J3.{pin}", "GND", "HDMI shield")
series(XB(106), "0", "TP8.1", "HDMI 5 V from 5V")
# Ethernet: module - transformer - flat cable, pin by pin. A winding's end at TD pin t is MX pin 25 - t (dot to dot: 2-23, 5-20, ...)
# The array's connector is turned: pin n of the array (docs/boards/array-link.md) arrives at J8 pin 41 - n (type A cable, U-turn).
J = lambda n: f"J8.{41 - n}"
channels = []
for mdi, (xa_p, xa_n, a_p, a_n) in enumerate(((12, 10, 12, 11), (4, 6, 9, 8), (11, 9, 6, 5), (3, 5, 3, 2))):
    ends = []
    for xa, a, pol in ((xa_p, a_p, "+"), (xa_n, a_n, "-")):
        td = [int(pin) for ref, pin in nets.get(net(XA(xa)), []) if ref == "T1001"]
        check(len(td) == 1 and td[0] <= 12, f"MDI{mdi}{pol}: module pin {xa} goes to T1001 pins {td}")
        if len(td) == 1:
            ends.append(td[0])
            same(f"T1001.{25 - td[0]}", J(a), what=f"MDI{mdi}{pol} cable side")
            check(len(nets[net(XA(xa))]) == 2 and len(nets[net(J(a))]) == 2, f"MDI{mdi}{pol}: something else on the wire")
    if len(ends) == 2:
        k = (ends[0] - 1) // 3                          # channel: TD pins 3k+1 (tap), 3k+2, 3k+3
        check({ends[0], ends[1]} == {3 * k + 2, 3 * k + 3}, f"MDI{mdi}: TD pins {ends} are not one winding")
        channels.append(k)
check(sorted(channels) == [0, 1, 2, 3], f"transformer channels used: {channels}")
same("T1001.1", "T1001.4", "T1001.7", "T1001.10", what="module side's centre taps")
caps(net("T1001.1"), "GND", ["100n 16V"], "module side's centre taps")
taps = [f"T1001.{pin}" for pin in (24, 21, 18, 15)]
check(len({net(t) for t in taps}) == 4, "cable side's centre taps are apart")
for t in taps:
    caps(net(t), "GND", ["100n 16V"], f"cable side's centre tap {t}")
check((parts["T1001"]["value"], parts["T1001"]["lcsc"]) == ("G2406S", "C507595"), "transformer")
check(parts["J8"]["lcsc"] == "C262674", "flat cable connector")
for xb, m2 in ((122, 35), (124, 37)):
    series(XB(xb), "100n 16V", f"J901.{m2}", "PCIe transmit")
for xb, m2 in ((116, 41), (118, 43), (110, 47), (112, 49), (109, 52), (102, 53)):
    same(XB(xb), f"J901.{m2}", what="PCIe")
between("3V3W", net(XB(102)), "10k", "CLKREQ pull-up")
between(net(XB(109)), "GND", "10k", "PERST pull-down")
for m2 in (54, 56):
    between(net(f"J901.{m2}"), "3V3W", "10k", "W_DISABLE pull-up")
for m2 in (2, 4, 72, 74):
    on(f"J901.{m2}", "3V3W", "M.2")
series(XA(24), "1k", "J901.56", "radio off")
caps("3V3W", "GND", ["22u 25V"] * 3 + ["10u 10V"] * 2 + ["100n 16V"] * 3 + ["1u 25V"], "3V3W: converter, both ends of the socket, the camera head's switch")
caps("3V3_HOST", "GND", ["1u 25V", "10u 10V"], "3V3_HOST: clock chip, card switch")
for conn in ("J4.1", "J6.1", "J7.1", "J9.1"):
    caps(net(conn), "GND", ["10u 10V"], f"behind the PTC of {conn}")
for m2 in (1, 7, 18, 33, 39, 45, 51, 57, 63, 69, 75):
    on(f"J901.{m2}", "GND", "M.2")
# the camera head, carrier.md 4: J13 numbered as on a Raspberry Pi 5. Lanes N, P; ground between; 17 switches the head's regulators
for xb, j in {115: 2, 117: 3, 121: 5, 123: 6, 127: 8, 129: 9, 133: 11, 135: 12, 139: 14, 141: 15}.items():
    same(XB(xb), f"J13.{j}", what="camera lane")
    check(len(nets[net(f"J13.{j}")]) == 2, f"camera lane J13.{j}: something else on the wire")
    row = next(r for r in pins if r["connector"] == "U13-B" and r["pin"] == str(xb))["radxa_cm5_signal"]
    want = {2: "D0N", 3: "D0P", 5: "D1N", 6: "D1P", 8: "CLKN", 9: "CLKP", 11: "D2N", 12: "D2P", 14: "D3N", 15: "D3P"}[j]
    check(row == f"MIPI_DPHY0_RX_{want}", f"J13.{j} should carry {want}, XB {xb} is {row}")
for j in (1, 4, 7, 10, 13, 16, 19, "MP"):
    on(f"J13.{j}", "GND", "camera head")
check(net("J13.18") is None, "J13.18 stays open")
on("J13.22", "CAM_3V3", "camera head")
between("CAM_3V3", net("J13.17"), "10k", "the head's regulators on")
same("U1101.6", "U1101.5", "J13.22", what="camera switch, output and discharge")
on("U1101.1", "3V3W"), on("U1101.2", "GND")
same(XA(38), "U1101.3", what="camera switch")
between(net(XA(38)), "GND", "100k", "camera off while the module sleeps")
caps("CAM_3V3", "GND", ["10u 10V", "100n 16V"], "at the camera head's plug")
on("U1102.1", "GND"), on("U1102.2", "1V8_HOST")
same("U1102.7", "U1102.8", what="PCA9306 VREF2 and EN")
between("CAM_3V3", net("U1102.8"), "200k 1%", "PCA9306 EN: apart while the head is off")
caps(net("U1102.8"), "GND", ["100n 16V"], "PCA9306 VREF2")
caps("1V8_HOST", "GND", ["100n 16V"], "PCA9306 VREF1")
for xa, low, high, j in ((35, 3, 6, 20), (36, 4, 5, 21)):
    same(XA(xa), f"U1102.{low}", what="camera I2C, 1.8 V")
    same(f"U1102.{high}", f"J13.{j}", what="camera I2C, 3.3 V")
    between("1V8_HOST", net(XA(xa)), "4.7k", "camera I2C pull-up, 1.8 V")
    between("CAM_3V3", net(f"J13.{j}"), "4.7k", "camera I2C pull-up, 3.3 V")
for ref, lcsc in (("J13", "C2889325"), ("U1101", "C2149796"), ("U1102", "C33196")):
    check(parts[ref]["lcsc"] == lcsc, f"{ref}: {parts[ref]['lcsc']}, specified {lcsc}")
same(XB(103), "J2.7", what="USB flash D-")
same(XB(105), "J2.8", what="USB flash D+")
same(XJ(65), "J6.2", what="camera D-")
same(XJ(63), "J6.3", what="camera D+")
same(XJ(45), "U801.11", what="hub upstream D+")
same(XJ(47), "U801.10", what="hub upstream D-")
between(net(XB(105)), net(XJ(45)), "0", "Pi CM5 link D+", fitted=False)
between(net(XB(103)), net(XJ(47)), "0", "Pi CM5 link D-", fitted=False)
for hub_m, hub_p, m, p, what in ((7, 8, "J4.3", "J4.4", "touch"), (5, 6, "J7.2", "J7.3", "keys"), (3, 4, "J901.5", "J901.3", "Bluetooth"),
                                 (1, 2, "J9.2", "J9.3", "spare")):
    same(f"U801.{hub_m}", m, what=what)
    same(f"U801.{hub_p}", p, what=what)
on("J4.5", "GND"), on("J4.6", "GND"), on("J6.4", "GND"), on("J7.4", "GND"), on("J9.4", "GND")
for conn, value in (("J4.1", "1.5A PTC"), ("J4.2", "1.5A PTC"), ("J6.1", "0.75A PTC"), ("J7.1", "0.5A PTC"), ("J9.1", "0.5A PTC"), ("J3.18", "0.5A PTC")):
    between("5V", net(conn), value, f"5 V of {conn}")
check(len({net(n) for n in ("J4.1", "J6.1", "J7.1", "J9.1", "J3.18")}) == 5, "a PTC each")
for xa, j8 in ((28, 30), (100, 31), (21, 32)):
    same(XA(xa), J(j8), what="JTAG")
series(XA(30), "47", J(27), "TCK")
series(XA(31), "47", J(29), "TMS")
between(net(XA(21)), "3V3_HOST", "10k", "nJTAG_EN pull-up, unfitted: the array has 100k", fitted=False)
for j8 in (27, 29):
    between(net(J(j8)), "GND", "22p C0G", "JTAG capacitor place", fitted=False)
# docs/boards/array-link.md, the pin table: by the array's numbers
supplies = {"GND": (1, 4, 7, 10, 13, 14, 15, 16, 25, 26, 28, 33, 37, 40), "5V": (17, 18, 23, 24), "2V2": (19, 20, 21, 22)}
for name, pins_ in supplies.items():
    for k in pins_:
        on(J(k), name, "array connector")
on("J8.MP", "GND", "array connector")
signals = {2, 3, 5, 6, 8, 9, 11, 12, 27, 29, 30, 31, 32, 34, 35, 36, 38, 39}
check(signals | {k for v in supplies.values() for k in v} == set(range(1, 41)), "not all 40 pins are looked at")
between("3V3_MCU", net(J(36)), "100", "J8 3V3_MCU")
series(XA(56), "33", J(38), "DBG0")
# DBG1 (array pin 39) ends on its test pad: XA 58 has no way out of the module's connector
for j8 in (38, 39):
    check(any(r.startswith("TP") for r, _ in nets.get(net(J(j8)), [])), f"no pad on DBG at {J(j8)}")
series(XJ(40), "1k", "U601.9", "UART to PA3")
series("U601.8", "1k", XJ(89), "UART from PA2")
on("J12.1", "GND")
same(XA(55), "J12.2", what="console TX")
same(XA(51), "J12.3", what="console RX")
same(XJ(69), "U902.5", what="I2C6 SDA")
same(XJ(71), "U902.6", what="I2C6 SCL")
for xa, card in ((57, 5), (61, 2), (62, 3), (63, 7), (67, 8), (69, 1)):
    same(XA(xa), f"J902.{card}", what="SD")
    esd = [r for r, p in nets[net(XA(xa))] if parts[r]["value"].startswith("TPD4E05")]
    check(len(set(esd)) == 1, f"SD line XA {xa}: no ESD array")
    check(not two_pin(net(XA(xa)), kinds="R"), f"SD line XA {xa} has a resistor (no pull-ups)")
for d in ("D901", "D902"):
    for a, b in ((1, 10), (2, 9), (4, 7), (5, 6)):
        check(net(f"{d}.{a}") == net(f"{d}.{b}"), f"{d} pins {a}, {b} run through")
    on(f"{d}.3", "GND"), on(f"{d}.8", "GND")
same(XA(75), "U901.3", what="SD_PWR_ON")
between(net(XA(75)), "3V3_HOST", "100k", "SD_PWR_ON pull-up")
on("U901.1", "3V3_HOST"), on("U901.2", "GND")
same("U901.6", "J902.4", "U901.5", what="SD supply")
on("J902.6", "GND"), on("J902.SH", "GND")
same(XJ(74), "J902.9", what="card detect")
between(net(XJ(74)), net(XA(73)), "100k", "card detect to VCCIO_FLASH")
between(net(XA(78)), "3V3_HOST", "0", "GPIO_VREF", fitted=False)
same(XA(92), "JP601.3", what="reset / Pi power key")
same(XA(99), "JP601.1", what="power key")
same("Q601.3", "JP601.2", what="power key drain")
check(net(XA(99)) != net(XA(92)), "XA 99 and 92 joined")
same(XA(93), "SW701.1", what="maskrom key")
on("SW701.2", "GND")
for node in (XA(92), XJ(26), XJ(18), XA(88), XA(84)):
    check(any(r.startswith("TP") for r, _ in nets.get(net(node), [])), f"no test pad on {node}")

# ---------------------------------------------------------------- levels: nothing of 3.3 V or more on a 1.8 V pin
RAILS = {"3V3_HOST", "3V3_MCU", "3V3W", "CAM_3V3", "5V", "VM", "BUS", "SD_VDD", "VRTC"}


def reach(start):
    """Nets reached over fitted resistors and links, ground apart."""
    seen, todo = {start}, [start]
    while todo:
        for ref, other in two_pin(todo.pop(), kinds=["R", "F", "L"]):
            if not parts[ref]["dnp"] and other not in seen and other not in (None, "GND"):
                seen.add(other)
                todo.append(other)
    return seen


# 1.8 V pins that have a net, and what else may sit on it: an input, a switch to ground, the module's own 1.8 V
MAY = {XJ(24): {"U501.10"}, XJ(74): {"J902.9", XA(73)}, XA(93): {"SW701.1"}, XJ(26): set(), XA(73): {XJ(74), "J902.9"}, XA(38): {"U1101.3"}}
HEAD = {"U1102.2", "U1102.3", "U1102.4", "C1104.1"} | {XA(n) for n in (35, 36, 88, 90)}          # 1.8 V out and, by its pull-ups, the camera head's I2C
MAY |= {XA(n): HEAD for n in (35, 36, 88, 90)}
for row in pins:
    node = f"{MODULE[row['connector']]}.{row['pin']}"
    if not row["voltage"].startswith("1.8") or net(node) is None:
        continue
    if node in {XA(n) for n in (57, 61, 62, 63, 67, 69)}:
        continue                                    # the SD bank, checked above: card, ESD array, nothing else
    check(node in MAY, f"1.8 V pin {node} {row['radxa_cm5_signal']} has a net: {net(node)}")
    reached = reach(net(node))
    check(not reached & RAILS, f"1.8 V pin {node} is pulled to {reached & RAILS}")
    others = {f"{r}.{p}" for n in reached for r, p in nets[n] if not r.startswith(("R", "TP")) and f"{r}.{p}" != node}
    check(others <= MAY.get(node, set()), f"1.8 V pin {node}: also {others - MAY.get(node, set())}")


# ---------------------------------------------------------------- values: thresholds, limits, outputs (power.md 3)
RISE, FALL = (1.183, 1.223), (1.076, 1.116)
for u, supply, k, on_w, off_w, amps in (("U11", "BATA", "A", (6.3, 6.75), (5.7, 6.15), 5.0), ("U12", "BATB", "B", (6.3, 6.75), (5.7, 6.15), 5.0),
                                        ("U13", "VBUS", "U", (7.7, 8.2), (7.0, 7.5), 3.0)):
    on(f"{u}.5", supply, "eFuse IN"), on(f"{u}.6", "BUS", "eFuse OUT"), on(f"{u}.8", "GND")
    en, ilm, dvdt = net(f"{u}.1"), net(f"{u}.9"), net(f"{u}.7")
    top, bottom = one_r(supply, en, f"{u} EN top"), one_r(en, "GND", f"{u} EN bottom")
    span(RISE, top, bottom, 0.01, f"{u} on", on_w)
    span(FALL, top, bottom, 0.01, f"{u} off", off_w)
    r = one_r(ilm, "GND", f"{u} ILM")
    near(3334 / ohms(r), amps, f"{u} current limit, A")
    r = one_r(ilm, f"IM{k}", f"{u} ILM to the MCU")
    near(ohms(r), 100e3, f"{u} 100k at ILM")
    caps(f"IM{k}", "GND", ["10n 50V"], f"{u} current at the MCU")
    caps(dvdt, "GND", ["2.2n 50V"], f"{u} dVdT, 0.9 V/ms")
    caps(supply, "GND", ["1u 50V", "100n 50V"] + (["4.7u 35V", "1u 50V"] if supply == "AON" else []) + (["4.7u 35V"] if supply == "VBUS" else []), f"{u} IN")
    r = one_r(en, f"OFF_{k}", f"{u} 33k to the MCU")
    near(ohms(r), 33e3, f"{u} 33k")
    check(any(x.startswith("TP") for x, _ in nets[net(f"{u}.4")]) and any(x.startswith("TP") for x, _ in nets[net(f"{u}.3")]), f"{u} FLT, AUXOFF pads")
    if supply == "VBUS":
        ov = net(f"{u}.2")
        top, bottom = one_r("VBUS", ov, "USB OVLO top"), one_r(ov, "GND", "USB OVLO bottom")
        span(RISE, top, bottom, 0.01, "USB OVLO off", (10.5, 11.3))
        back = FALL[0] * (1 + ohms(top) * 0.99 / ohms(bottom) / 1.01)
        check(back >= 9.57, f"USB OVLO back at {back:.2f} V, specified 9.6 or more")
        caps(net(f"{u}.10"), "GND", ["22n 50V"], "USB ITIMER")
    else:
        on(f"{u}.2", "GND", "battery OVLO")
        check(net(f"{u}.10") is None, f"{u} ITIMER open")
caps("BUS", "GND", ["220u 16V polymer"] * 2 + ["10u 50V", "10u 50V", "100n 50V", "100n 50V"] * 3, "bus")

# the three buck cells
for u, vout, fb_top, volts, en_from in (("U301", "CONVM", 41.2e3, 4.10, "U601.25"), ("U401", "CONV5", 52.3e3, 4.98, "U601.28"),
                                        ("U501", "3V3W", 31.6e3, 3.33, None)):
    for p in (4, 5, 6):
        on(f"{u}.{p}", "BUS", f"{u} input")
    for p in (2, 3, 15):
        on(f"{u}.{p}", "GND", f"{u} ground")
    rt, fb, en, comp, ss, boot, ph = (net(f"{u}.{p}") for p in (1, 7, 10, 8, 9, 13, 11))
    check(net(f"{u}.12") == ph, f"{u} PH pins")
    top, bottom = one_r(vout, fb, f"{u} FB top"), one_r(fb, "GND", f"{u} FB bottom")
    near(ohms(top), fb_top, f"{u} FB top")
    near(0.8 * (1 + ohms(top) / ohms(bottom)), volts, f"{u} output, V", 0.003)
    near(ohms(one_r(rt, "GND", f"{u} RT")), 51.1e3, f"{u} RT")
    near(ohms(one_r(en, "GND", f"{u} EN pull-down")), 100e3, f"{u} EN pull-down")
    r = one_r(comp, None, f"{u} COMP resistor")
    near(ohms(r), 5.1e3, f"{u} COMP R")
    caps(net(f"{r}.2" if net(f"{r}.1") == comp else f"{r}.1"), "GND", ["10n 50V"], f"{u} COMP C")
    caps(comp, "GND", ["47p C0G"], f"{u} COMP 47p")
    caps(ss, "GND", ["22n 50V"], f"{u} SS")
    caps(boot, ph, ["100n 50V"], f"{u} BOOT")
    coil = one_r(ph, vout, f"{u} coil", "L")
    check(coil and parts[coil]["value"].startswith("2.2u"), f"{u} coil 2.2 uH")
    check(sum(1 for r, _ in two_pin(vout, "GND", kinds="C") if parts[r]["value"] == "22u 25V") == 3, f"{u} 3 x 22u out")
    check(any(x.startswith("TP") for x, _ in nets[net(f"{u}.14")]), f"{u} PWRGD pad")
    gate = {"U301": 3, "U401": 6, "U501": 8}[u]
    on(f"U203.{gate}", rt, f"{u} clock gate")
    if en_from:
        same(f"{u}.10", en_from, what=f"{u} EN from the MCU")
    # a blank STM32G031 runs ST's loader, which drives PA2, PA9/PA11 and PA10/PA12 (pins 8, 18, 19)
    check(not {("U601", p) for p in ("8", "18", "19")} & set(nets[en]), f"{u} EN on a pin the boot loader drives")
series(XJ(24), "1k", "U501.10", "3V3W EN")
for a, oe in ((2, 1), (5, 4), (9, 10)):
    same(f"U203.{a}", "U601.23", what="clock in")
    same(f"U203.{oe}", "U601.2", what="gate enable")
near(ohms(one_r(net("U601.2"), "3V3_MCU", "gate enable pull-up")), 100e3, "gate enable pull-up")
on("U203.14", "3V3_MCU"), on("U203.7", "GND")

# VM at 5 V: both solder links
fb = net("U301.7")
r = [x for x, _ in two_pin(net("JP201.2") if net("JP201.1") == fb else net("JP201.1"), "GND", kinds="R")]
check(fb in (net("JP201.1"), net("JP201.2")) and len(r) == 1, "JP201 puts a resistor beside FB's 10k")
if r:
    bottom = one_r(fb, "GND", "VM FB bottom")
    near(0.8 * (1 + 41.2e3 * (ohms(r[0]) + ohms(bottom)) / (ohms(r[0]) * ohms(bottom))), 5.0, "VM with JP201 closed, V", 0.003)

# rail eFuses
for u, inp, out, on_w, ncap in (("U201", "CONVM", "VM", (4.65, 4.83), 2), ("U202", "CONV5", "5V", (5.40, 5.60), 1)):
    on(f"{u}.5", inp, "rail eFuse IN"), on(f"{u}.6", out, "rail eFuse OUT"), on(f"{u}.8", "GND")
    en, ov, ilm = net(f"{u}.1"), net(f"{u}.2"), net(f"{u}.9")
    near(ohms(one_r(inp, en, f"{u} EN")), 470e3, f"{u} 470k")
    top, bottom = one_r(inp, ov, f"{u} OVLO top"), one_r(ov, "GND", f"{u} OVLO bottom")
    check("0.1%" in parts[top]["value"] and "0.1%" in parts[bottom]["value"], f"{u} OVLO divider 0.1 %")
    span(RISE, top, bottom, 0.001, f"{u} cut-off", on_w)
    near(3334 / ohms(one_r(ilm, "GND", f"{u} ILM")), 4.45, f"{u} current limit, A")
    near(ohms([r for r, o in two_pin(ilm, kinds="R") if o != "GND"][0]), 100e3, f"{u} 100k")
    caps(net(f"{u}.7"), "GND", ["3.3n 50V"], f"{u} dVdT")
    check(net(f"{u}.10") is None, f"{u} ITIMER open")
    check(sum(1 for r, _ in two_pin(inp, "GND", kinds="C") if parts[r]["value"] == "100n 50V") == 1, f"{u} 0.1u in")
    check(sum(1 for r, _ in two_pin(out, "GND", kinds="C") if parts[r]["value"].startswith("330u 6.3V")) == ncap, f"{u} {ncap} x 330u out")
    same(f"{u}.3", "U601.1", what="AUXOFF to PC14")
    check(any(x.startswith("TP") for x, _ in nets[net(f"{u}.4")]), f"{u} FLT pad")
ov = net("U201.2")
jp = [x for x in ("JP202",) if ov in (net(f"{x}.1"), net(f"{x}.2"))]
check(bool(jp), "JP202 on VM's OVLO")
if jp:
    other = net("JP202.2") if net("JP202.1") == ov else net("JP202.1")
    extra = one_r(other, "GND", "JP202 resistor")
    top, bottom = one_r("CONVM", ov, "VM OVLO top"), one_r(ov, "GND", "VM OVLO bottom")
    both = ohms(extra) * ohms(bottom) / (ohms(extra) + ohms(bottom))
    low, high = RISE[0] * (1 + ohms(top) * 0.999 / (both * 1.001)), RISE[1] * (1 + ohms(top) * 1.001 / (both * 0.999))
    check(5.36 <= low and high <= 5.65, f"VM cut-off with JP202: {low:.2f}-{high:.2f} V, specified 5.39-5.62")

# the "2.2 V" rail, always on: set to 2.32 V for the drop to the array
on("U204.4", "5V"), on("U204.1", "5V"), on("U204.2", "GND"), on("U204.5", "GND", "unused power-good, on the way of the input loop")
fb = net("U204.6")
near(0.6 * (1 + ohms(one_r("2V2", fb, "2V2 FB top")) / ohms(one_r(fb, "GND", "2V2 FB bottom"))), 2.32, "2V2", 0.005)
coil = one_r(net("U204.3"), "2V2", "2V2 coil", "L")
check(coil and parts[coil]["value"].startswith("1u"), "2V2 coil 1 uH")
caps("2V2", "GND", ["22u 25V"] * 3 + ["100n 16V"], "2V2, the last two at J8")
caps("5V", "GND", ["330u 6.3V 15mR", "10u 10V", "1u 25V", "22u 25V", "100n 16V"], "5V: C263, U204, U801, the last two at J8")
on("U101.1", "GND"), on("U101.3", "3V3_MCU")
aon = net("U101.2")
for d, supply in (("D101.1", "BATA"), ("D101.2", "BATB"), ("D102.1", "VBUS")):
    on(d, supply, "always-on diode")
on("D101.3", aon), on("D102.3", aon)

# ---------------------------------------------------------------- the MCU's pins (power.md 5)
U = lambda pin: f"U601.{pin}"
on(U(3), "3V3_MCU"), on(U(4), "GND")
caps("3V3_MCU", "GND", ["4.7u 10V", "100n 16V", "10u 10V", "100n 16V"], "3V3_MCU")      # MCU, then regulator and gates
series(U(6), "1k", "J10.1", "button")
caps(net(U(6)), "GND", ["100n 16V"], "button capacitor")
check(any(r == "D601" for r, _ in nets[net("J10.1")]), "ESD diode at the button's plug")
for pin, supply in ((10, "BATA"), (11, "BATB"), (12, "VBUS")):
    n = net(U(pin))
    near(ohms(one_r(supply, n, "voltage top")), 1e6, "voltage top")
    near(ohms(one_r(n, "GND", "voltage bottom")), 330e3, "voltage bottom")
    caps(n, "GND", ["10n 50V"], "voltage capacitor")
for pin, k, u in ((7, "A", "U11"), (14, "B", "U12"), (15, "U", "U13")):
    on(U(pin), f"IM{k}", "current")
for pin, u in ((17, "U11"), (16, "U12"), (22, "U13")):
    series(U(pin), "33k", f"{u}.1", "eFuse off")
near(ohms(one_r("3V3_HOST", net(U(13)), "HOST_ON top")), 100e3, "HOST_ON 100k")
near(ohms(one_r(net(U(13)), "GND", "HOST_ON bottom")), 1e6, "HOST_ON 1M")
same(U(24), "Q601.1", what="power key gate")
near(ohms(one_r(net(U(24)), "GND", "gate pull-down")), 100e3, "gate pull-down")
on("Q601.2", "GND")
for pin, j8, j2 in ((26, 34, 9), (27, 35, 10)):
    same(U(pin), J(j8), what="I2C1")
    series(U(pin), "0", f"J2.{j2}", "HUSB238 link")
    near(ohms(one_r(net(U(pin)), "3V3_MCU", "I2C pull-up")), 4.7e3, "I2C pull-up")
series(U(18), "1k", "J10.3", "red LED")
series(U(19), "330", "J10.4", "green LED")
on("J10.2", "GND"), on("J10.5", "GND")
same(U(20), "J11.2", what="SWDIO")
same(U(21), "J11.4", what="SWCLK")
same(U(5), "J11.10", what="NRST")
on("J11.1", "3V3_MCU"), on("J11.3", "GND"), on("J11.5", "GND"), on("J11.9", "GND")
caps(net(U(5)), "GND", ["100n 16V"], "NRST")
for k, name in enumerate("BATA BATA GND GND GND GND BATB BATB".split(), 1):
    on(f"J1.{k}", name, "J1")
for k, name in enumerate("VBUS VBUS VBUS GND GND GND".split(), 1):
    on(f"J2.{k}", name, "J2")

# clock chip
on("U902.4", "GND")
same("U902.1", "Y901.1") if net("U902.1") == net("Y901.1") else same("U902.1", "Y901.2", what="crystal")
caps(net("U902.1"), "GND", ["12p C0G"], "OSCI")
check(not two_pin(net("U902.2"), "GND"), "nothing on OSCO")
same("D903.3", "U902.8", what="clock supply")
on("D903.1", "3V3_HOST")
series("D903.2", "1k", "BT901.1", "coin cell")
on("BT901.2", "GND")
for n in ("U902.7", "J901.50"):
    check(net(n) is None, f"{n}: the 32 kHz option is dropped, the pin stays open")

# test points of carrier.md 8
for name in "BATA BATB VBUS BUS CONVM CONV5 VM 5V 2V2 3V3_MCU".split():
    check(any(r.startswith("TP") and parts[r]["bom"] for r, _ in nets[name]), f"no clip on {name}")
check(sum(1 for r, _ in nets["GND"] if r.startswith("TP")) == 3, "three ground clips")
for name in "ENA ENB ENM EN5 ENU IMA IMB IMU RAIL_FLT 3V3_HOST 1V8_HOST 3V3W SCL SDA HOST_ON NRST UART_TX_MCU UART_RX_MCU".split():
    check(any(r.startswith("TP") for r, _ in nets.get(name, [])), f"no pad on {name}")

# ---------------------------------------------------------------- PTCs warm, pads for bring-up, hub crystal
HOLD_60C = {"C135341": 1.06, "C269105": 0.53, "C269104": 0.33}          # A, from the makers' derating tables
for ref, lcsc, need in (("F801", "C269104", 0), ("F802", "C135341", 1.0), ("F803", "C269105", 0.45), ("F804", "C269104", 0), ("F805", "C269104", 0)):
    check(parts[ref]["lcsc"] == lcsc and HOLD_60C[lcsc] >= need, f"{ref}: {parts[ref]['lcsc']}, holds {HOLD_60C.get(parts[ref]['lcsc'])} A at 60 C, want {need}")
for name in ("SD_VDD", "HDMI_5V", "5V_J4", "5V_J6", "nJTAG_EN", "CAM_3V3"):
    check(any(r.startswith("TP") for r, _ in nets.get(name, [])), f"no pad on {name}")
check((parts["Y801"]["value"], parts["Y801"]["lcsc"]) == ("12MHz 12pF", "C133337"), "hub crystal: 12 MHz, 12 pF")

# ---------------------------------------------------------------- parts: order number, footprint, pads, 3D model
footprints = {}


def footprint(name):
    if name not in footprints:
        lib, fp = name.split(":")
        places = [PROJECT / "wcam.pretty"] if lib == "wcam" else [k / "footprints" / f"{lib}.pretty" for k in KICAD]
        tree = next((sexp((d / f"{fp}.kicad_mod").read_text()) for d in places if (d / f"{fp}.kicad_mod").exists()), None)
        if tree and tree[0] == "kicad_footprint_lib":           # as KiCad 11 saves a project's library
            tree = all_(tree, "footprint")[0]
        footprints[name] = tree
    return footprints[name]


bought = 0
for ref, p in sorted(parts.items()):
    fp = footprint(p["footprint"]) if p["footprint"] else None
    check(fp is not None, f"{ref}: no footprint '{p['footprint']}'")
    if p["bom"]:
        bought += not p["dnp"]
        check(re.fullmatch(r"C\d+", p["lcsc"]), f"{ref} {p['value']}: no LCSC number")
    if fp is None:
        continue
    pads = {pad[1] for pad in all_(fp, "pad")}
    check(p["pins"] <= pads, f"{ref}: pins without a pad in {p['footprint']}: {sorted(p['pins'] - pads)}")
    if p["bom"]:
        models = [m[1] for m in all_(fp, "model")]
        check(bool(models), f"{ref}: {p['footprint']} has no 3D model")
        for m in models:
            m = m.replace("${KIPRJMOD}", str(PROJECT))
            m = re.sub(r"\$\{KICAD\d+_3DMODEL_DIR\}", "/usr/share/kicad/3dmodels", m)
            check(Path(m).exists(), f"{ref}: 3D model missing: {m}")

# the module's pads are where the table has them
rows = list(csv.reader(open(DOCS / "radxa-cm5-footprint.csv")))[1:]
for ref, name in (("XA", "DF40C-100DS_XA"), ("XB", "DF40C-100DS_XB"), ("XJ", "DF40C-100DS_XJ")):
    mine = [r for r in rows if r[0] == ref]
    xs, ys = [float(r[3]) for r in mine], [float(r[4]) for r in mine]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    fp = footprint(f"wcam:{name}")
    have = {pad[1]: tuple(float(v) for v in all_(pad, "at")[0][1:3]) + tuple(float(v) for v in all_(pad, "size")[0][1:3]) for pad in all_(fp, "pad")}
    bad = [r[2] for r in mine if r[2] not in have or max(abs(a - b) for a, b in zip(have[r[2]], (float(r[3]) - cx, float(r[4]) - cy, float(r[5]), float(r[6])))) > 0.002]
    check(len(have) == 100 and not bad, f"{name}: pads differ from the table: {bad[:5]}")
holes = sorted(tuple(float(v) for v in all_(pad, "at")[0][1:3]) for pad in all_(footprint("wcam:CM5_Module_Outline_Holes"), "pad"))
check(holes == sorted((float(r[3]), float(r[4])) for r in rows if r[0].startswith("H")), "module's holes")

for e in errors:
    print("FAIL", e)
print(f"{count} checks, {len(errors)} failed; {len(parts)} parts in the schematic, {bought} to fit")
sys.exit(1 if errors else 0)
