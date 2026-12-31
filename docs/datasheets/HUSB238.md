# HUSB238: standalone USB PD sink, DFN-10L 3x3

Our pick for the USB-C port, in place of the HUSB311: it negotiates with no software, so it works
with the device switched off or flat.

Source: `HUSB238.pdf`, Hynetek datasheet Rev. 2.5 (04/2023), **Chinese**, 17 p, LCSC copy (C7471904):
https://datasheet.lcsc.com/datasheet/pdf/72674abb911931466c12eb9f8308fbe2.pdf
sha256 7fbef8cb3b31e5372d69c5a0724644a1c322d0612140b39108cd3e8594854c65.

## Pins

| Pin | Name | Function |
|---|---|---|
| 1 | VIN | from VBUS, 1 uF |
| 2, 3 | D+, D- | BC1.2 / Apple detection |
| 4, 5 | CC1, CC2 | |
| 6, 7 | SDA, SCL | I2C, address 0x08 |
| 8 | VSET | resistor: requested voltage |
| 9 | ISET | resistor: requested current |
| 10 | GATE | open drain, optional PMOS switch; else float |
| 11 | GND | |

## Settings (100 uA sources into the resistor)

- VSET: 0 = 5 V, 6.04k = 9, 10k = 12, **14k = 15**, 17.8k = 18, open = 20 V.
- ISET: 0 = 1.25 A, **4.53k = 1.5**, 7.5k = 1.75, 10.5k = 2, 13.7k = 2.25, 16.5k = 2.5,
  19.6k = 2.75, 22.6k = 3, open = 3.25 A.
- It takes the highest source PDO with voltage <= VSET **and current >= ISET**.
- VIN and GATE -0.3 to 30 V; other listed pins 6 V.

- **Ours: VSET 14k (15 V), ISET 10.5k (2 A).** A source without 15 V at 2 A (under 30 W) ends at
  9 V or less, which the mux ignores (`../boards/power.md` 3).

## Easy to get wrong

- A large ISET skips small chargers and can fall to 5 V.
- The BQ25798 has its own D+/D- detection: connect the pair to one of the two only.
- With a charger behind it: the charger's input limit does not follow the contract: a resistor sets
  a safe floor, the MCU raises it after reading the contract over I2C.
- VIN abs max 30 V.
- Variants differ in mismatch behaviour and OTP; we mean `_002DD` (try next PDO).

## Limits leaned on (PDF page)

VIN abs max 30 V; the highest offer with voltage <= VSET and current >= ISET is taken (p.10).

## Supply (2026-12-24)

- HUSB238_002DD, LCSC C7471904: 17411 in stock, $0.59 (1), $0.29 at the last price break.

## Not checked

- Register map, application circuit values, layout.
