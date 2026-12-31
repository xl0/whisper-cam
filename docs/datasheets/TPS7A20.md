# TPS7A2018: 300 mA low-noise LDO, 1.8 V, SOT23-5

The microphone rail on the array board, two of them, half the array each (`../boards/power.md` 2).

Source: `TPS7A20.pdf`, TI SBVS338H (Mar 2020, rev. Jul 2024),
https://www.ti.com/lit/ds/symlink/tps7a20.pdf
sha256 c01cf6ec61df34b6f42d989b25dd16a5aa8c0d080a528a900bdaa1a062158554.

## Pins (DBV)

1 IN, 2 GND, 3 EN, 4 NC, 5 OUT.

## What the design relies on

- 7 uVrms noise. Supply rejection at 300 mA: 92 dB at 1 kHz, 75 at 10 kHz, 60 at 100 kHz, 40 at
  1 MHz.
- Dropout at most 200 mV (1.5-2.5 V out), so 2.2 V in is enough.
- Current limit 360 mA minimum; start-up 750-1150 us; IN abs max 6.5 V; 1 uF in and out.

## Limits leaned on (PDF page)

IN abs max 6.5 V (p.5); noise, rejection and current limit (p.7).

## Supply (2026-12-24)

- TPS7A2018PDBVR, LCSC C963430: 29390 in stock, $0.25 (1).

## Not checked

- Rejection at the small headroom and load we use.
