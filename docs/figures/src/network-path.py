# SPDX-License-Identifier: CERN-OHL-S-2.0
"""network-path.svg: one of the four pairs from chip to chip, with the parts of small board and carrier (docs/boards/array-link.md 3, array.md 5)."""
from fig import GREY, RAIL
from sym import Sch, cap, gnd, ic, netlabel, res, windings

R = RAIL
f = Sch(1100, 580, "The network's way from chip to chip", "One of four pairs. A transformer stands at each end, and none more is on the way: jack and flat cable share one, and only one is plugged.")
f.frame(20, 92, 566, 440, "Small board; array alike"), f.frame(716, 92, 366, 440, "Carrier"), f.text(651, 160, "flat cable", "middle", weight="bold")
ic(f, "U23", 36, 150, 104, 150, ["network", "chip"], [("r", 30, "+", 1), ("r", 120, "−", 2)], R["3V3"])
windings(f, "T1", 246, 225, 90, (12, 10, 11, 13, 15, 14))
f.text(246, 160, "transformer T1", "middle")
f.wire((158, 180), (220, 180)), f.wire((158, 270), (220, 270))
f.wire((220, 225), (190, 225), (190, 340)), cap(f, "C542", (190, 340), (190, 420), "100 nF", "l"), gnd(f, 190, 420)
ic(f, "J5", 480, 150, 90, 150, ["plug J5"], [("l", 30, "", 12), ("l", 120, "", 11)], R["5V"])
f.wire((272, 180), (430, 180), (462, 180)), f.wire((272, 270), (400, 270), (462, 270)), f.join(430, 180), f.join(400, 270)
ic(f, "J2", 480, 350, 90, 130, ["jack J2"], [("l", 30, "", 1), ("l", 100, "", 2)], GREY)
f.wire((430, 180), (430, 380), (462, 380)), f.wire((400, 270), (400, 450), (462, 450))
f.wire((272, 225), (310, 225), (310, 300)), res(f, "R711", (310, 300), (310, 370), "75 Ω"), cap(f, "C544", (310, 370), (310, 440), ["1 nF,", "2 kV"], "l"), netlabel(f, 310, 440, "CHASSIS", "r", text="shield")
ic(f, "carrier/J8", 732, 150, 80, 150, ["plug J8"], [("r", 30, "", 29), ("r", 120, "", 30)], R["5V"])
for y in (180, 270):
    f.line([(570, y), (732, y)], arrow=False)
windings(f, "carrier/T1001", 900, 225, 90, (13, 15, 14, 12, 10, 11))
f.text(900, 330, "T1001", "middle")
f.wire((830, 180), (874, 180)), f.wire((830, 270), (874, 270)), f.wire((926, 180), (982, 180)), f.wire((926, 270), (982, 270))
f.wire((874, 225), (850, 225), (850, 350)), cap(f, "carrier/C1004", (850, 350), (850, 420), "100 nF", "l"), gnd(f, 850, 420)
f.wire((926, 225), (952, 225), (952, 350)), cap(f, "carrier/C1003", (952, 350), (952, 420), "100 nF"), gnd(f, 952, 420)
ic(f, "carrier/XA1", 1000, 150, 68, 150, ["module"], [("l", 30, "", 12), ("l", 120, "", 10)], R["VM"])
f.text(30, 560, "The four pairs have their middles joined at 100 nF on the side of each chip; on the board's side of the cable each has its own 75 Ω.", color=GREY)
f.save("network-path", [
    "=CHASSIS C544.2", "=GND C542.2 carrier/C1003.2 carrier/C1004.2", "C542.1 T1.10", "C544.1 R711.2", "J2.1 J5.12 T1.13", "J2.2 J5.11 T1.14", "R711.1 T1.15",
    "T1.11 U23.2", "T1.12 U23.1", "carrier/C1003.1 carrier/T1001.10", "carrier/C1004.1 carrier/T1001.15", "carrier/J8.29 carrier/T1001.13",
    "carrier/J8.30 carrier/T1001.14", "carrier/T1001.11 carrier/XA1.10", "carrier/T1001.12 carrier/XA1.12",], "tile")
