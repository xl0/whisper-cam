# Power microcontroller

STM32G031G8U6. What it does: [`docs/power.md`](../../docs/power.md) 5. MIT.

| File | What |
|---|---|
| `power.c`, `power.h` | the behaviour, portable C: inputs and time in, outputs out |
| `stm32g031.c`, `.ld` | pins, ADC, UART, I2C, watchdog, flash, Stop. **Never run** |
| `test.c`, `test.sh` | `power.c` against a model of the circuit: stories, then random runs (~1 min) |
| `live.c` | the same in real time on a pty, for `wcamd --mcu`; `app/test_e2e.py` runs the two together |
| `build.sh`, `check_image.py` | ARM image and static checks |

```
./test.sh [random runs]
./build.sh --ld PATH [--out DIR]      # ld.lld or rust-lld; needs clang and llvm's tools
```

Programming (SWD): `power.bin` at 0x08000000, and clear option bit `IWDG_STOP` (RM0444 3.4) so that
the watchdog holds still in Stop. With the bit left set the firmware never enters Stop.

On the bench: replies and status need 3.3 V on the host-on line (header pin 1); commands are heard
only while the unit is on (in Stop the UART is off); without a dock, `TH` needs 10 k to the pack
input, or USB power and `ntc off`.

## Serial protocol

USART2 on PA2/PA3 to the host's UART6: 115200 8N1, text lines ending in LF or CR LF.
Neither side waits for the other. The microcontroller drives PA2 only while the host's 3.3 V is there.

Every line from the microcontroller is `$<text>*XX`, XX the XOR of the bytes of `<text>` in hex.
A line whose sum is wrong is dropped.

Status, `S k=v ...`: on a change of state, then every second (every 0.2 s while halting); `off` is
said once. Nothing comes from a unit in Stop.

| Key | Meaning |
|---|---|
| `state` | `off` `check` `on` `halt` `refused` `fault` |
| `why` | of `halt`, `refused`, `fault`, `off`: `button` `low` `hot` `ntc` `weak` `rail` `source` |
| `left` | `halt` only: seconds until the rails are cut |
| `src` | `pack` or `usb` |
| `mv`, `batt` | pack voltage (mV, calibrated) and charge (%) |
| `ma` | current from the mux (INA226); absent if 0 or not answering |
| `min` | minutes left; needs `cap` and a current |
| `mohm` | source resistance, from load steps |
| `temp` | pack thermistor, C |
| `array` | TMP102 on the array board, 0.1 C |
| `warn` | comma list: `low` `hot` `weak` |

Keys may be absent or new: take what is known, skip the rest.
**`state=halt` is the request to shut down.** It is repeated until the rails go; there is no reply.
The microcontroller watches the host's 3.3 V.

Commands to the microcontroller, sum optional (they can be typed), answered
`$R <what> ok|no <value now>*XX`; a line it cannot read is ignored.

| Command | Effect |
|---|---|
| `cal <mV>` | the multimeter's reading of the pack input; only while on, within 10 %; value: factor x 65536 |
| `cap <mAh>` | the pack's capacity, 500-20000, or 0: unknown |
| `ntc off` / `ntc on` | a dock without thermistor wire: no temperature rules |

The settings are kept in the last flash page.

## Behaviour beyond `power.md` 5

Choices made here where it says nothing; change them there and here together.

- Press: 0.3 s. The start looks for 0.3 s with `SHDN` released: pack 16.3 V or more behind its eFuse
  and, unless `ntc off`, a good thermistor below 60 C; or VBUS 13.5 V (kept until below 13 V).
  Refused: red blinks for 3 s.
- A held button: the press that started the unit never halts it; held 6 s in all, it stops it.
- After anything that stops the unit, only a new press starts it, 1 s later at the earliest.
- Host's 3.3 V: gone 5 s while on, the rails go off (it shut itself down); gone 0.5 s while halting.
  Power key: one pulse per start. A host that never comes up: the unit stays on.
- Halt with the host not up: off at once. With it up: rails cut after 30 s at the latest.
- Latched (`fault`): eFuse output below 12 V for 5 ms without USB; or the rail signal low for 2 ms or
  not good 200 ms after the start, which also disconnects USB. Red for a minute, again after a tap.
  A press starts again. It outlives a reset (RAM), with its reason, not a loss of supply.
- A reset while running leaves everything off.
- Pack rules (low, hot, weak, thermistor lost for 10 s) act only without USB.
- Thermistor: `R = 2.2k x (Vidle / Vloaded - 1)`, both read at `TH`. The pack's voltage is not in
  it, so the dividers' tolerances drop out; pin leakage does not.
- Weak: source resistance from load steps of 0.3 A or more, smoothed. Warns above 0.5 ohm; halts
  above 1 ohm once three steps were seen.
- Charge: a table for five Li-ion cells, read with the voltage; on the pack and with the INA226, the
  load times that resistance (0.2 ohm until measured) is added back first.

## Untested

- All of `stm32g031.c`: clocks, pin modes, ADC, I2C timing, flash writes, the NMI of an unreadable
  flash word, Stop and wake, the sensors' shutdown, the watchdog. `check_image.py` sees only the
  vectors, sizes, stack, the first stores and that the NMI handler looks at `FLASH_ECCR`.
- ADC pin leakage on the high-impedance dividers, noise, the gauge's resistance estimate and charge
  table against real cells.
- INA226 at 0x40 and TMP102 at 0x48 are assumed.
- Brown-out: the option bytes' BOR level is left at its default.
