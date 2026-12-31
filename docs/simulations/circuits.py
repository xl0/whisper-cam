# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The circuit figure of each report, circuit.svg in its folder, by the tools of docs/figures/src:

    python3 docs/figures/src/all.py circuits [--png DIR] [--board tile=NETLIST --board carrier=NETLIST]
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "figures/src"), str(HERE / "clock_lines")]
from fig import BG, FG, GREY, RAIL, Fig  # noqa: E402
from sym import Sch, cap, gnd, ic, ind, nmos, rail, res  # noqa: E402
from topology import ROOT, lines  # noqa: E402

R = RAIL
where = lambda folder: f"../simulations/{folder}/circuit"

# ---------------------------------------------------------------- converter_stability: the 4.1 V converter
f = Sch(1100, 500, "The 4.1 V converter and its loop", "The loop is closed by the divider ahead of the eFuse; most of the capacitance stands behind it.")
rail(f, 50, 160, "BUS", text="6–9.5 V"), f.wire((50, 160), (122, 160), rail="BUS")
ic(f, "U301", 140, 120, 160, 210, ["TPS54620", "914 kHz"], [("l", 40, "in", 4), ("r", 40, "switch", 11), ("r", 120, "sense", 7), ("b", 80, "COMP", 8)], R["BUS"])
ind(f, "L301", (318, 160), (420, 160), "2.2 µH"), f.wire((420, 160), (470, 160), (570, 160), (642, 160), rail="VM")
f.join(470, 160, "VM"), res(f, "R201", (470, 160), (470, 240), "41.2 kΩ"), f.wire((318, 240), (470, 240)), f.join(470, 240)
res(f, "R202", (470, 240), (470, 320), "10 kΩ"), gnd(f, 470, 320)
f.join(570, 160, "VM"), cap(f, "C307", (570, 160), (570, 260), "3 x 22 µF"), gnd(f, 570, 260)
ic(f, "U201", 660, 120, 150, 90, ["eFuse", "28 mΩ"], [("l", 40, "", 5), ("r", 40, "", 6)], R["VM"])
f.wire((828, 160), (870, 160), (980, 160), rail="VM"), f.join(870, 160, "VM"), cap(f, "C253", (870, 160), (870, 260), "2 x 330 µF"), gnd(f, 870, 260)
f.name("VM", 980, 160), f.text(990, 154, "to the"), f.text(990, 173, "module")
f.wire((220, 348), (220, 366), (290, 366)), f.join(220, 366), res(f, "R303", (220, 366), (220, 416), "5.1 kΩ", "l"), cap(f, "C310", (220, 416), (220, 456), "10 nF", "l"), gnd(f, 220, 456)
cap(f, "C311", (290, 366), (290, 456), "47 pF"), gnd(f, 290, 456)
f.save(where("converter_stability"), [
    "=BUS U301.4", "=GND C253.2 C307.2 C310.2 C311.2 R202.2", "=VM C253.1 U201.6", "C307.1 L301.2 R201.1 U201.5", "C310.1 R303.2", "C311.1 R303.1 U301.8",
    "L301.1 U301.11", "R201.2 R202.1 U301.7",], "carrier")

# ---------------------------------------------------------------- converter_fails_short
f = Sch(1100, 420, "When the converter's upper switch fails short", "The coil keeps pushing current after the eFuse has opened, so the converter's side rises above the source.")
rail(f, 60, 150, "BUS", text="10.6 V"), f.wire((60, 150), (180, 150), rail="BUS"), f.wire((180, 150), (180, 170))
nmos(f, "upper", 180, 208), nmos(f, "lower", 180, 304), f.nc.update(("upper.1", "lower.1"))
f.wire((180, 246), (180, 256), (180, 266)), f.join(180, 256), gnd(f, 180, 342)
f.line([(183, 160), (226, 160), (226, 251), (183, 251)], R["VM"], 6, arrow=False), f.text(246, 212, "shorted", weight="bold")
f.wire((180, 256), (330, 256)), ind(f, "L", (330, 256), (450, 256), "2.2 µH"), f.wire((450, 256), (530, 256), (642, 256), rail="VM")
f.join(530, 256, "VM"), cap(f, "Cin", (530, 256), (530, 340), "35–66 µF"), gnd(f, 530, 340), f.text(490, 226, "13.3 V", weight="bold")
ic(f, "eFuse", 660, 206, 170, 100, ["eFuse", "opens above 4.8 V,", "within 3 µs"], [("l", 50, "", 5), ("r", 50, "", 6)], R["VM"])
f.wire((848, 256), (900, 256), (1000, 256), rail="VM"), f.join(900, 256, "VM"), cap(f, "Cout", (900, 256), (900, 340), "440 µF or more"), gnd(f, 900, 340)
f.text(900, 226, "4.5 V at most", weight="bold"), f.name("VM", 1000, 256), f.text(1010, 252, "to the"), f.text(1010, 271, "module")
f.save(where("converter_fails_short"), [
    "=BUS upper.3", "=GND Cin.2 Cout.2 lower.2", "=VM Cout.1 eFuse.6", "Cin.1 L.2 eFuse.5", "L.1 lower.3 upper.2",])

# ---------------------------------------------------------------- audible_interference
f = Fig(1100, 290, "The way of the disturbance", "Two frequencies meet in anything that is not linear, the sampling microphone above all: their difference appears as a tone.")
for x, w, color, title, sub in ((30, 230, R["BUS"], "Converters, data", ["take current in a rhythm"]), (310, 210, R["2V2"], "Supplies", ["carry a ripple"]),
                                (570, 210, R["2V2"], "Regulator 1.8 V", ["lets little of it through"]), (830, 240, R["1V8"], "Microphone", ["samples 4.8 million", "times a second"])):
    f.box(x, 120, w, color, title, sub, h=80)
for a, b in ((260, 310), (520, 570), (780, 830)):
    f.power([(a, 160), (b, 160)], "2V2")
f.text(30, 252, "Example: a converter at 2.4 MHz, twice its frequency against the clock of 4.8 MHz: a tone anywhere from 0 to 480 kHz.", color=GREY)
f.save(where("audible_interference"))

# ---------------------------------------------------------------- voltage_drop
f = Sch(1100, 350, "Where the volts go", "The current goes back through the ground planes; what is lost there counts too.")
rail(f, 60, 150, "5V", text="plug"), f.wire((60, 150), (90, 150), rail="5V")
ic(f, "eFuse", 230, 110, 130, 80, ["eFuse,", "switch"], [("l", 40, "in", ""), ("r", 40, "out", "")], R["5V"]), ic(f, "Reg", 530, 110, 130, 80, ["linear", "regulator"], [("l", 40, "in", ""), ("r", 40, "out", "")], R["5V"])
ic(f, "Load", 930, 110, 140, 130, ["FPGA,", "microphones"], [("l", 40, "in", ""), ("b", 70, "", "")], R["1V8"])
res(f, "R1", (90, 150), (212, 150), "copper"), res(f, "R2", (378, 150), (512, 150), "copper"), f.wire((678, 150), (740, 150), rail="1V8"), res(f, "R3", (740, 150), (870, 150), "copper"), f.wire((870, 150), (912, 150), rail="1V8")
f.text(805, 186, "the load feels this", "middle", color=GREY)
f.wire((1000, 258), (1000, 290), (620, 290)), res(f, "R4", (620, 290), (440, 290), "copper of the ground planes"), f.wire((440, 290), (60, 290)), rail(f, 60, 290, "GROUND", text="plug, ground")
f.save(where("voltage_drop"), [
    "=5V R1.1", "=GROUND R4.2", "Load. R4.1", "Load.in R3.2", "R1.2 eFuse.in", "R2.1 eFuse.out", "R2.2 Reg.in", "R3.1 Reg.out",])

# ---------------------------------------------------------------- heat
f = Sch(1100, 330, "From loss to temperature", "Heat flows like current: watts through a resistance make kelvins.")
f.box(30, 130, 210, R["BUS"], "Loss in the chip", ["0.2 to 0.9 W, from", "current and voltage"], h=80), f.power([(240, 170), (330, 170)], "BUS", arrow=False)
f.wire((330, 170), (420, 170), color=R["BUS"], width=6), res(f, "Rth", (420, 170), (700, 170), ["package, pads, copper:", "40 to 230 K for each watt"], "t", off=22), f.wire((700, 170), (790, 170), color=R["2V2"], width=6)
f.box(790, 130, 280, R["2V2"], "Air in the case", ["50 °C, assumed"], h=80), f.dot(330, 170, r=6), f.nc.update(("Rth.1", "Rth.2"))
f.text(330, 215, "junction", "middle", weight="bold")
f.text(30, 290, "Junction = air + watts x resistance. Example: 3.3 V regulator, 0.81 W: 79 to 94 °C; its limit is 125.", color=GREY)
f.pins["Loss.1"], f.pins["Air.1"] = (330, 170), (790, 170)
f.save(where("heat"), [
    "Air.1 Rth.2", "Loss.1 Rth.1",])

# ---------------------------------------------------------------- supply_changeover, with the parts of the small board
f = Sch(1100, 640, "How the carrier takes over, and how it lets go", "Its 5 V feeds the board, turns both switches to the carrier, and stops the board's own converter.")
for ref, y, net, text in (("U31", 135, "VBUS_P", "USB Program"), ("U36", 215, "VBUS_D", "USB Data")):
    rail(f, 60, y, net, text=text), f.wire((60, y), (112, y), rail="USB"), ic(f, ref, 130, y - 27, 100, 54, ["eFuse"], [("l", 27, "", 5), ("r", 27, "", 6)], R["USB"])
f.wire((248, 135), (290, 135), (290, 215), rail="5V"), f.wire((248, 215), (290, 215), (402, 215), rail="5V"), f.join(290, 215, "5V")
ic(f, "U38", 420, 170, 140, 180, ["switch", "TPS2116"], [("l", 45, "", 6), ("l", 105, "", 3), ("l", 150, "choose", 4), ("r", 45, "", 2)], R["5V"], title_y=240)
rail(f, 60, 275, "5V_CAR", text="carrier 5 V")
f.wire((60, 275), (120, 275), (240, 275), (402, 275), rail="5V"), f.join(120, 275, "5V"), f.join(240, 275, "5V")
res(f, "R915", (120, 275), (120, 365), "1 kΩ"), gnd(f, 120, 365)
res(f, "R911", (240, 275), (240, 345), "33 kΩ"), f.wire((240, 345), (240, 365)), res(f, "R912", (240, 365), (240, 435), "10 kΩ"), gnd(f, 240, 435)
f.wire((240, 355), (360, 355), (360, 320), (402, 320)), f.join(240, 355), f.join(360, 355), f.wire((360, 355), (360, 570), (402, 570))
f.wire((578, 215), (610, 215), (650, 215), (672, 215), rail="5V"), f.join(610, 215, "5V"), f.join(650, 215, "5V")
f.wire((610, 215), (610, 135), (832, 135), rail="5V"), ic(f, "U26", 850, 105, 220, 60, ["regulator 3.3 V", "network chip, flash"], [("l", 30, "", 6)], R["5V"])
ic(f, "U32", 690, 180, 150, 140, ["converter", "to 2.3 V"], [("l", 35, "", 4), ("l", 100, "on", 1), ("r", 35, "", 3)], R["5V"])
res(f, "R910", (650, 215), (650, 280), "100 kΩ", "l"), f.wire((650, 280), (672, 280)), f.wire((650, 280), (650, 310)), f.join(650, 280)
nmos(f, "Q902", 650, 348, pins="123"), gnd(f, 650, 386)
f.wire((606, 348), (590, 348)), rail(f, 590, 348, "5V_CAR", down=True, text="carrier 5 V")
ind(f, "L1", (858, 215), (960, 215), "1 µH"), f.wire((960, 215), (1000, 215), (1000, 475), (578, 475), rail="2V2")
ic(f, "U39", 420, 440, 140, 160, ["switch", "TPS2116"], [("r", 35, "", 6), ("l", 75, "", 3), ("l", 130, "choose", 4), ("r", 100, "", 2)], R["2V2"], title_y=490)
rail(f, 60, 515, "2V2_CAR", text="carrier 2.3 V"), f.wire((60, 515), (402, 515), rail="2V2")
f.wire((578, 540), (802, 540), rail="2V2"), ic(f, "U28", 820, 505, 250, 70, ["regulator 1.1 V", "core of the FPGA"], [("l", 35, "", 6)], R["2V2"])
f.save(where("supply_changeover"), [
    "=2V2_CAR U39.3", "=5V_CAR Q902.1 R911.1 R915.1 U38.3", "=GND Q902.2 R912.2 R915.2", "=VBUS_D U36.5", "=VBUS_P U31.5", "L1.1 U32.3", "L1.2 U39.6",
    "Q902.3 R910.2 U32.1", "R910.1 U26.6 U32.4 U38.2", "R911.2 R912.1 U38.4 U39.4", "U28.6 U39.2", "U31.6 U36.6 U38.6",], "tile", ("R906", "R909"))

# ---------------------------------------------------------------- sound_port: cut, all to one scale
f = Fig(1100, 470, "Cut through the sound port", "To scale. The hole in the board and the air in it belong to the instrument.")
PX, X0, Y0 = 118, 400, 366                                      # px a millimetre; the middle of the hole; the board's front face
for x0, x1, y0, y1, color, op in ((0.4, 3, 0, 1.0, R["1V1"], 0.6), (0.75, 3, -0.5, 0, GREY, 0.35), (0.51, 0.81, 1.0, 1.08, R["BUS"], 1), (0.1625, 1.4, 1.08, 1.39, R["1V8"], 0.8), (1.3, 1.4, 1.39, 2.06, R["1V8"], 0.8)):
    for a in (X0 + PX * x0, X0 - PX * x1):
        f.raw(f'<rect x="{a:.1f}" y="{Y0 - PX * y1:.1f}" width="{PX * (x1 - x0):.1f}" height="{PX * (y1 - y0):.1f}" fill="{color}" fill-opacity="{op}" stroke="none"/>')
for half, y0, y1, color in ((1.4, 2.0, 2.06, R["1V8"]), (0.7, 1.62, 1.66, FG)):
    f.raw(f'<rect x="{X0 - PX * half:.1f}" y="{Y0 - PX * y1:.1f}" width="{2 * PX * half:.1f}" height="{PX * (y1 - y0):.1f}" fill="{color}" stroke="none"/>')
f.line([(X0, 452), (X0, Y0 - PX * 0.85)], R["BUS"], 4), f.text(X0 - 14, 448, "sound", "end", weight="bold")
for x, y, tx, words in ((1.4, 1.85, 1.85, "microphone, 1 mm high"), (0.7, 1.64, 1.6, "its membrane"), (0.17, 1.2, 1.3, "its own port, 0.325 mm wide"), (0.81, 1.04, 1.04, "ring of solder, seals the port"),
                        (3, 0.5, 0.5, "board, 1 mm; hole 0.8 mm"), (3, -0.25, -0.25, "gasket, if one is fitted")):
    f.guide([(X0 + PX * x, Y0 - PX * y), (800, Y0 - PX * tx)], FG, 1.2, op=0.8), f.text(810, Y0 - PX * tx + 5, words)
f.save(where("sound_port"))

# ---------------------------------------------------------------- clock_lines: one line as it lies on the small board
net = next(t for t in lines(ROOT / "hardware/tile/tile.kicad_pcb", "MCLK").values() if "MK24" in t["mics"])
up, at = {b: (a, mm) for a, b, mm, _ in net["edges"]}, {}
way = lambda i: 0 if i == net["source"] else up[i][1] + way(up[i][0])
points = [p for *_, path in net["edges"] for p in path]
left, right, top, bottom = min(p[0] for p in points), max(p[0] for p in points), min(p[1] for p in points), max(p[1] for p in points)
PX = min(720 / (right - left), 420 / (bottom - top))
put = lambda p: (round(190 + (720 - PX * (right - left)) / 2 + PX * (p[0] - left), 1), round(126 + PX * (p[1] - top), 1))
f = Fig(1100, round(170 + PX * (bottom - top)), "One clock line of the small board, as it lies in the copper", "Lengths from the buffer. Each branch and each microphone sends a part of the edge back.")
for a, b, _, path in net["edges"]:
    f.line([put(p) for p in path], R["2V2"], 5, arrow=False)
    at[a], at[b] = put(path[0]), put(path[-1])
x, y = at[net["source"]]
f.raw(f'<rect x="{x - 12}" y="{y - 12}" width="24" height="24" rx="4" fill="{R["BUS"]}" stroke="{BG}" stroke-width="2"/>')
f.text(x + 20, y - 6, "buffer, and the"), f.text(x + 20, y + 13, "place for the coil")
for m, i in net["mics"].items():
    x, y = at[i]
    f.raw(f'<circle cx="{x}" cy="{y}" r="11" fill="{R["1V8"]}" stroke="{BG}" stroke-width="2"/>')
    f.text(x + 18, y - 8 if m == "MK23" else y + 5, f"{m}, {net['stub'] + way(i):.0f} mm")
f.save(where("clock_lines"))
