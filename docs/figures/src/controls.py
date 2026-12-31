# SPDX-License-Identifier: CERN-OHL-S-2.0
"""controls.svg: from the hand to the computer (docs/boards/controls.md)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 440, "From the hand to the computer", "Proposed, nothing drawn yet. To the computer all of it is one USB keyboard.")
f.frame(230, 92, 470, 316, "Key board, round the screen", fill=PANEL)
f.box(246, 130, 190, R["3V3"], "15 keys", ["silicone, no click"]), f.box(246, 212, 190, R["3V3"], "2 knobs", ["with push, no steps"]), f.box(246, 334, 190, R["5V"], "Lights", ["one behind each key"])
f.box(530, 130, 154, R["3V3"], "Controller", ["STM32F072"], h=196)
for y, text in ((158, "15 wires"), (240, "6 wires")):
    f.signal([(436, y), (530, y)]), f.text(483, y - 8, text, "middle")
f.frame(20, 92, 180, 316, "Grip board", fill=PANEL)
for y, name, sub in ((130, "Trigger", ["two stages"]), (212, "Stick", ["analog"]), (294, "Select", ["thumb key"])):
    f.box(32, y, 156, R["3V3"], name, sub)
f.signal([(200, 300), (530, 300)]), f.text(246, 292, "6 wires, with 3.3 V and ground")
f.signal([(607, 326), (607, 362), (436, 362)]), f.text(483, 353, "dimmed", "middle")
f.frame(840, 92, 240, 316, "Carrier", fill=PANEL)
f.box(856, 130, 208, R["5V"], "USB hub", ["plug J7"]), f.box(856, 252, 208, R["VM"], "Computer module"), f.signal([(960, 187), (960, 252)], both=True)
f.signal([(684, 158), (856, 158)], both=True), f.text(770, 149, "USB", "middle"), f.text(770, 177, "keys, light", "middle", color=GREY)
f.box(856, 334, 208, R["3V3"], "Power controller", ["has the power key"])
f.save("controls")
