# SPDX-License-Identifier: CERN-OHL-S-2.0
"""flat-cable.svg: the 40 ways of the flat cable; the table is in docs/boards/array-link.md 2 and is read from there."""
import re
from pathlib import Path

from fig import BG, FG, GREY, RAIL, Fig

R = RAIL
table = (Path(__file__).resolve().parents[2] / "boards/array-link.md").read_text()
table, ways = table[table.index("| Pin | Signal | Pin | Signal |"):].split("\n\n")[0], {}
for pins, names in re.findall(r"\| ([\d, -]+) \| ([^|]+) (?=\|)", table):
    numbers = [n for part in pins.split(",") for a, _, b in [part.strip().partition("-")] for n in range(int(a), int(b or a) + 1)]
    names = re.sub(r"\(.*", "", names).replace("`", "").strip()
    signs = [names.split()[0] + s for s in "-+"] if names.endswith("-, +") else [n.strip() for n in names.split(",")]
    ways |= {n: signs[i if len(signs) > 1 else 0] for i, n in enumerate(numbers)}
assert sorted(ways) == list(range(1, 41)), ways
f = Fig(1100, 330, "The flat cable, way by way", "Counted at the microphone board; the carrier's plug counts from the other end. Dark ways: ground. Amperes: at the peak, with 208 microphones.")
X, W = 30, 26
color = lambda n: {"GND": "#4a505b", "5V": R["5V"], "2V2": R["2V2"], "3V3_MCU": R["3V3"]}.get(n, FG if n.startswith("MDI") else GREY)
for n in range(1, 41):
    x = X + W * (n - 1)
    f.raw(f'<rect x="{x + 1}" y="140" width="{W - 2}" height="110" rx="3" fill="{color(ways[n])}" fill-opacity="0.75" stroke="none"/>')
    f.text(x + W / 2, 270, str(n), "middle", 13, color=GREY)
    if ways[n] != "GND":
        f.text(x + W / 2 + 5, 240, ways[n], size=14, color=BG if ways[n] not in ("3V3_MCU",) else FG, rotate=-90)
at = lambda a, b: (X + W * (a - 1) + 2, X + W * b - 2)
for a, b, up, words in ((2, 12, True, ["gigabit Ethernet, 4 pairs"]), (17, 18, True, ["5 V"]), (19, 22, True, ["2.3 V,", "0.92 A"]), (23, 24, True, ["5 V,", "0.47 A"]), (27, 32, True, ["JTAG, programs the FPGA"]),
                        (34, 36, False, ["temperature"]), (38, 39, False, ["spare"])):
    x0, x1 = at(a, b)
    y, t = (132, 124) if up else (280, 288)
    f.guide([(x0, y), (x0, t), (x1, t), (x1, y)], FG, 1.5, op=0.9)
    f.texts((x0 + x1) / 2, t - 8 - 18 * (len(words) - 1) if up else t + 18, words, "middle", step=18)
f.save("flat-cable")
