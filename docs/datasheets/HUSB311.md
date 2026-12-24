# HUSB311: USB Type-C port controller (TCPC, PD 3.0), QFN-14L 2.5x2.5

Source: `HUSB311.pdf`, Hynetek datasheet Rev. 2.6 (03/2023), 28 p, LCSC copy (C7471922):
https://datasheet.lcsc.com/datasheet/pdf/3fef2b12e5da8e911cbd49ffc618208b.pdf
sha256 674e72b6453502d7233242a24934ec82796cdf2195fd1957d9bfbf3f80edd8ca.

Teardown mark "311 BLA" matches: top marking "311" + config code (Figure 9); ordering code BLA = QFN-14L,
default role sink, I2C address 0x4E (ordering guide, p. 26). Other variants use 0x3E.

## Pins (Table 2, Figure 3)

| Pin | Name | Function |
|---|---|---|
| 1, 14 | CC2 | |
| 2 | VBUS | sense |
| 3, 4 | VDD | 3.0-5.5 V |
| 5 | INT_N | open drain |
| 6, 7 | SCL, SDA | |
| 8 | NC | float or GND |
| 9 | GND | |
| 10, 11 | CC1 | |
| 12, 13 | VCONN | |

## Limits

- Abs max: VBUS 30 V, CC 24 V, others 6 V; ESD 2 kV HBM, 500 V CDM (Table 5).
- VCONN 0-600 mA (Table 3); switch 1 Ω, OC 650 mA (Table 4). θJA 106 °C/W.
- I2C to 1 MHz, 1.5-3.6 V bus (Table 4). VBUS measurement 4-22 V (Table 4).

## Easy to get wrong

- Port controller only: PD policy runs in host or MCU software (TCPM). It cannot negotiate alone, so a dead
  battery gives just the default 5 V (Rd presented unpowered) until that software runs.
- Linux: mainline DT binding `richtek,rt1711h.yaml` lists `hynetek,husb311` falling back to
  `richtek,rt1711h`, calling it a pin and register compatible rebrand; driver `tcpci_rt1711h.c`.
  VID 0x2E99, PID 0x0311.

## Supply (2026-12-24)

- HUSB311BLA, LCSC C7471922: 4594 in stock, $0.64 / $0.38 (1 / 100). Lifecycle: LCSC "normal"; maker's not
  checked. Easy to buy, English datasheet: reusable.

## Not checked

- Register map, VCONN/FRS behaviour, layout.
