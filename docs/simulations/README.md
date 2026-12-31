# Simulations

This camera listens for sounds between 2 and 100 kHz that are far weaker than speech, with up to 208 microphones on the same boards as switching converters, a fast network link and a computer.
Whatever these do in that band, a ripple, a beat between two clocks, a clock edge counted twice, looks to the microphones like sound, and so the electronics were calculated before the boards are ordered.

There are three boards: the **array** (up to 208 microphones and an FPGA), the **small board** (32 microphones, the same circuits, to test them), and the **carrier** (computer module, batteries, supplies).
How they work together: [ARCHITECTURE.md](../ARCHITECTURE.md); each board in detail: [boards](../boards/).

**Everything here is calculated. No board has been built, and nothing has been measured.** Each page says what it assumes, what it leaves out, and what to check first on hardware.

| | Question and answer |
|---|---|
| <a href="converter_stability/README.md"><img src="converter_stability/highlight.png" width="330" alt="Are the converters stable over all tolerances?"></a> | **[Are the converters stable over all tolerances?](converter_stability/README.md)**<br>Yes, on paper. The lowest phase margin over 6,000 corners is 70 degrees, and 63 if the model itself is 30 % off; 45 is the usual minimum. |
| <a href="converter_fails_short/README.md"><img src="converter_fails_short/highlight.png" width="330" alt="Does the computer module survive when a converter fails short?"></a> | **[Does the computer module survive when a converter fails short?](converter_fails_short/README.md)**<br>Yes, on paper. The converter's own output jumps to 13.3 V, but the module sees at most 4.5 V; it is made for up to 5.2 V. |
| <a href="audible_interference/README.md"><img src="audible_interference/highlight.png" width="330" alt="Which of the camera's own frequencies can the microphones hear?"></a> | **[Which of the camera's own frequencies can the microphones hear?](audible_interference/README.md)**<br>Not the three large converters, for they share one clock. The small 2.2 V converter can beat with the microphones' clock anywhere from 0 to 480 kHz, and the rhythm of the data, 8 to 80 kHz, lies in the band heard. |
| <a href="sound_port/README.md"><img src="sound_port/highlight.png" width="330" alt="What does the hole through the board do to the sound?"></a> | **[What does the hole through the board do to the sound?](sound_port/README.md)**<br>It lowers the microphone's resonance from 36 to about 30 kHz, and changes the sound between 20 and 40 kHz by up to 10 dB. A board of 1 mm with a hole of 0.8 mm keeps this within what calibration can take out. |
| <a href="supply_changeover/README.md"><img src="supply_changeover/highlight.png" width="330" alt="What happens when a supply is plugged or unplugged while the board runs?"></a> | **[What happens when a supply is plugged or unplugged while the board runs?](supply_changeover/README.md)**<br>5 V holds, and nothing flows back into any source. But when the carrier comes or goes, the FPGA loses its core supply, for 6 to 15 ms, and starts again; for 0.13 to 0.31 s if the carrier is switched off with its cable in. |
| <a href="clock_lines/README.md"><img src="clock_lines/highlight.png" width="330" alt="Does every microphone see one clean clock edge?"></a> | **[Does every microphone see one clean clock edge?](clock_lines/README.md)**<br>With a coil of 47 nH at each buffer, yes: the edge falls back by 18 mV at most, where 90 are harmless. With 0 ohm in its place, 22 of the 240 microphones on both boards could count some edges twice. |
| <a href="voltage_drop/README.md"><img src="voltage_drop/highlight.png" width="330" alt="Where do the volts go on the way through the copper?"></a> | **[Where do the volts go on the way through the copper?](voltage_drop/README.md)**<br>No path loses more than it may. The tightest are the 2.5 V path of the small board (74 of 75 mV, nearly all of it harmless), the farthest microphones of the array (105 of 120 mV), and the 2.3 V for the array on the carrier (44 of 69 mV). |
| <a href="heat/README.md"><img src="heat/highlight.png" width="330" alt="How hot do the regulators, converters and eFuses get?"></a> | **[How hot do the regulators, converters and eFuses get?](heat/README.md)**<br>At peak load in 50 °C air every part stays 20 K or more below its limit, each heated by itself. The 3.3 V regulator, once the closest with 97 to 122 °C, is now a part in a larger package: 79 to 94. |

## Run them

Python packages come from the group `docs` of `pyproject.toml`, with fixed versions: `uv run --group docs python` and the script that each page names. Each takes under a minute, but for one that says so.
`style.py` holds the look of the plots, `circuits.py` draws the circuits (tools: `docs/figures/src`), `index.py` writes this page (`--all`: every picture anew).
