# Radxa Dragon Q6A: 40-pin header, J21, audio

What the carrier connects to (`../boards/carrier.md` 2).

Source: Radxa schematic v1.21,
https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf, local
`dragon-q6a-schematic-v1.21.pdf`, sha256
d6a28e654e107f3db4b308b92e701dd8dbf77798ba9b49588d4091979d476936; pin names also
https://docs.radxa.com/en/dragon/q6a/hardware-use/pin-gpio (read 2026-12-24).

## 40-pin header J20

- 1, 17: 3V3. 2, 4: 5V. 6, 9, 14, 20, 25: GND (30, 34, 39 as on the Raspberry Pi layout: check).
- 8, 10: debug UART (UART5), TXD and RXD: the console. **16 TX, 18 RX: a second UART** (UART6,
  GPIO26 and 27) (p.24).
- 19 MOSI GPIO49, 21 MISO GPIO48, 22 GPIO57, 23 SCLK GPIO50, 24 CS0 GPIO51.
- All signals 3.3 V behind auto-direction translators (UM3304 / UM3204H, 1.8 V side on the SoC):
  weak drive; external pulls must be weak.

## J21, power

3 pins: 1 ADP12V_IN, 2 GND, 3 PWR_ON_KEY. The board's own USB-C also feeds ADP12V_IN through a
PMOS. Three holes at 2.54 mm, plain outline 8.1 x 3.1 mm, 12V nearest the corner: scaled from
https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_components_placement_map_v1.21.pdf, where the
40-pin header's outline comes out right. The mating part is not published.

## Other

- WCD9385 codec with a 3.5 mm headphone jack. Ethernet: RTL8125 and a jack with magnetics.

## Not checked

- Anything on a real board; the number of free USB ports. Their switches (WS4612, 3.24 k) limit at
  about 2.1 A by the schematic's formula (p.26), which also notes 500 mA.
