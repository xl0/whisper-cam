# SPDX-License-Identifier: CERN-OHL-S-2.0
"""microphone-pair.svg: two microphones on one data line, with the parts of the small board (docs/boards/small-board.md, "Circuit: microphones")."""
from fig import FG, GREY, RAIL, light
from sym import Sch, cap, gate, gnd, ic, ind, netlabel, rail, res

R = RAIL
f = Sch(1100, 700, "One pair of microphones on one line", "The clock goes out through a buffer; both microphones answer on the same wire, in turn.")
ic(f, "U20", 40, 150, 124, 200, ["FPGA"], [("r", 50, "clock", "A10"), ("r", 160, "data", "A14")], R["1V1"], title_y=255)
res(f, "R17", (182, 200), (256, 200), "33 Ω")
gate(f, "U1", 300, 200, "buffer", pins="138")
f.wire((256, 200), (266, 200)), f.wire((334, 200), (350, 200))
ind(f, "R9", (350, 200), (440, 200), "47 nH")
for ref, y, order in (("MK1", 130, (70, 110)), ("MK2", 330, (70, 30))):
    ic(f, ref, 560, y, 150, 130, ["", ""], [("l", order[0], "clock", 4), ("l", order[1], "data", 1), ("r", 30, "supply", 5), ("r", 80, "SELECT", 2), ("b", 75, "", 3)], R["1V8"])
    gnd(f, 635, y + 148), f.text(572, y + (112 if ref == "MK2" else 30), ref, weight="bold")
f.wire((440, 200), (480, 200), (542, 200)), f.join(480, 200), f.wire((480, 200), (480, 400), (542, 400)), f.join(480, 400)
f.wire((480, 400), (480, 450)), netlabel(f, 480, 450, "MCLK1", "l", text="to two more microphones")
f.wire((542, 240), (516, 240), (516, 310), (516, 360), (542, 360)), f.join(516, 310), f.wire((516, 310), (182, 310))
# supply
rail(f, 1010, 160, "VMIC", text="1.8 V"), res(f, "R1", (1010, 160), (930, 160), "0 Ω"), f.wire((930, 160), (900, 160), (820, 160), (760, 160), (728, 160), rail="1V8")
f.wire((900, 160), (900, 360), (820, 360), (728, 360), rail="1V8"), f.join(900, 160, "1V8")
f.wire((728, 210), (760, 210), (760, 160), rail="1V8"), f.join(760, 160, "1V8")
f.wire((728, 410), (760, 410)), gnd(f, 760, 410)
for ref, y in (("C1", 160), ("C2", 360)):
    f.join(820, y, "1V8"), cap(f, ref, (820, y), (820, y + 80), "100 nF"), gnd(f, 820, y + 80)
f.texts(930, 200, ["0 Ω: lift it, and", "these four are off."], color=GREY), f.texts(930, 380, ["The capacitors are", "of class 1 (C0G):", "others would sing."], color=GREY)
f.texts(248, 236, ["The coil slows the edge,", "so that nothing rings."], color=GREY)
# time
f.text(40, 520, "On the wires", weight="bold")
X, half = (lambda ns: 150 + 1.45 * ns), 104.2
pts, hi = [(X(-20), 588)], False
for k in range(6):
    pts += [(X(k * half), 588 if not hi else 552), (X(k * half), 552 if not hi else 588)]
    hi = not hi
f.stroke(pts + [(X(600), pts[-1][1])], FG, 2)
f.text(40, 576, "clock"), f.text(40, 640, "data")
for k in range(5):
    a, b, who = X(k * half + 35), X((k + 1) * half + 5), ("MK1", "MK2")[k % 2]
    c = R["1V8"] if k % 2 == 0 else R["2V2"]
    f.raw(f'<path d="M{a},{634} L{a + 7},{618} L{b - 7},{618} L{b},{634} L{b - 7},{650} L{a + 7},{650} Z" fill="{c}" fill-opacity="0.35" stroke="{c}" stroke-width="2"/>')
    f.text((a + b) / 2, 639, who, "middle")
    f.guide([(X((k + 1) * half), 594), (X((k + 1) * half), 656)], FG, 2, "3 3", 1)
f.text(40, 684, "Dashed: where the FPGA reads. A bit is surely there only 100 to 109 ns after the edge that called for it; a half period is 104 ns.", color=GREY)
f.save("microphone-pair", [
    "=GND C1.2 C2.2 MK1.3 MK2.2 MK2.3", "=MCLK1 MK1.4 MK2.4 R9.2", "=VMIC R1.1", "C1.1 C2.1 MK1.2 MK1.5 MK2.5 R1.2", "MK1.1 MK2.1 U20.A14", "R17.1 U20.A10",
    "R17.2 U1.1", "R9.1 U1.3",], "tile")
