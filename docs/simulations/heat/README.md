# How hot do the regulators, converters and eFuses get?

**Answer: at peak load in 50 °C air every part stays 20 K or more below its limit, each heated by itself. The 3.3 V regulator, once the closest with 97 to 122 °C, is now a part in a larger package: 79 to 94.**

![Temperatures](highlight.png)

## Why it matters

The camera is a closed case in the hand, without a fan: a fan would be heard. All heat has to leave through the boards and the shell. A chip that gets too hot switches itself off in the middle of a measurement, and years near its limit age it.

## The model

![Loss, thermal resistance, air](circuit.svg)

One sum per part. The loss follows from current and voltage, the thermal resistance from the data sheet. That second number is the weak one: it belongs to the maker's test board, not to ours. So each part gets a range:

| | Loss | Thermal resistance |
|---|---|---|
| Cool end | typical | maker's own board, or 0.65 of the standard one |
| Hot end | highest of the data sheet, hot | standard (JEDEC) board |

## Results

| Part | Peak current | Loss, W | Junction at 50 °C air | Limit |
|---|---|---|---|---|
| 2.2 V converter, U32 (array alone, 208 microphones) | 0.92 A | 0.23-0.37 | 70-99 °C | 125 °C |
| 3.3 V regulator, U26 (array, small board) | 0.49 A | 0.81 | **79-94** | 125 |
| 1.1 V regulator, U28 | 0.40 A | 0.46 | 74-87 | 125 |
| Battery eFuse, U11, one battery feeding all (carrier) | 4.0 A | 0.45-0.72 | 69-104 | 125 |
| 2.3 V converter, U204 (carrier) | 0.92 A | 0.24-0.38 | 70-100 | 125 |
| 4.1 V converter, U301 (carrier) | 3.0 A | 0.69-0.85 | 68-84 | 150 |
| 5 V converter, U401 (carrier) | 2.5 A | 0.57-0.70 | 65-78 | 150 |

## What it means for the boards

- **U26 is an LD39100** in 3 x 3 mm, with a pad and 6 vias to the ground planes under it. It took the place of a TLV75733P (97 to 122 °C). A SOT-223 would be no cooler: 63 to 110 K/W by the data sheets, against 55. It turns a
  third of its 5 V into heat. At typical load (0.29 A) it stays at 67-76 °C.
- From a USB port at 5.25 V it burns more: the hot end would reach 101 °C in 50 °C air.
- **On the small board the others heat it more than it heats itself.** All parts together turn nearly 4 W into heat at the peak. A sum with the board's real size and copper gives U26 79 to 86 °C alone, and 102 to 118 °C with all others at their peak, in still air of 50 °C. On a bench at 25 °C that is 77 to 93.
- The eFuse of a battery is warm only while one battery feeds everything; two share the current, and each eFuse then has a quarter of the loss.

## Assumptions

50 °C around the boards in the case, an estimate. Losses of the large converters from their switches (36 and 19 milliohm), edges of 20 to 30 ns [estimated] and 914 kHz; of the small ones from an efficiency of 85 to 90 % [estimated]. For parts
without a value for the maker's own board, the ratio 0.65 that TI gives for the TLV757P.
The sum with the real board takes all its copper as one sheet, 60 to 80 % of it there, cooled on both sides by 7 to 10 W per m² and K.

## Not covered

How the parts heat each other on the array and the carrier, and how hot the air in the case really gets: that needs the case. The FPGA, the network chip and the computer module, whose cooling is a matter of the case and its frame.

First check on hardware: a thermal camera or a thermocouple on U26 after ten minutes of streaming over the network, at room temperature. More than 60 K above the air is more than calculated here.

## Run it again

`uv run --group docs python docs/simulations/heat/heat.py`: prints all parts and draws the picture. A second.
