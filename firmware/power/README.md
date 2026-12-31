# Power microcontroller

STM32G031G8U6. What it does: [`docs/boards/power.md`](../../docs/boards/power.md) 5 (inputs and rails: 3, 4). MIT.

| File | What |
|---|---|
| `power.c`, `power.h` | the behaviour, portable C: inputs and time in, outputs out |
| `stm32g031.c`, `.ld` | pins, clocks, converter clock, ADC, UART, I2C, watchdog, flash, Stop. **Never run** |
| `test.c`, `test.sh` | `power.c` against a model of the circuit: stories, then random runs in parts side by side (20 s on 8 cores) |
| `live.c` | the same in real time on a pty, for `wcamd --mcu`; `app/test_e2e.py` runs the two together |
| `build.sh`, `check_image.py` | ARM image and static checks |

```
./test.sh [random runs]
./build.sh --ld PATH [--out DIR]      # ld.lld or rust-lld; needs clang and llvm's tools
```

Programming (SWD): `power.bin` at 0x08000000, and clear option bit `IWDG_STOP` (RM0444 3.4) so that
the watchdog holds still in Stop. With the bit left set the firmware never enters Stop.

On the bench: replies and status need 3.3 V on the host-on line; commands are heard only while the
unit is on (in Stop the UART is off).

## Serial protocol

USART2 on PA2/PA3 to the module: 115200 8N1, text lines ending in LF or CR LF, at most 255 bytes.
Every line from the microcontroller is `$<text>*XX`, XX the XOR of the bytes of `<text>` in hex.
A line whose sum is wrong is dropped.

Status, `S k=v ...`: on a change of state, then every second (every 0.2 s while halting); `off` is
said once. Nothing comes from a unit in Stop. Keys after `left` only in `on` and `halt`.

| Key | Meaning |
|---|---|
| `state` | `off` `check` `on` `halt` `refused` `fault` |
| `why` | of `halt`, `refused`, `fault`, `off`: `button` `low` `rail` `source` |
| `left` | `halt` only: seconds until the rails are cut |
| `src` | the sources that feed (0.1 A or more): comma list of `a` `b` `usb` |
| `pmax` | what the host may draw, mW |
| `usb` | with 9 V on USB: its contract, mA (2000 if the HUSB238 cannot be read; at most 3000) |
| `batt` | charge, %: mean of the batteries not switched off |
| `min` | minutes left on batteries; needs `cap` and a current |
| `a_mv` `a_ma` `a_pct` `a_mah` | battery A, only if there: at its eFuse's IN, mV; current, mA; charge, %; drawn since it was put in (or the unit woke), mAh |
| `b_mv` `b_ma` `b_pct` `b_mah` | battery B |
| `array` | TMP102 on the array board, 0.1 C |
| `warn` | comma list: `low` `a-empty` `b-empty` (switched off until changed) `usb-weak` (USB switched off for now) |

Keys may be absent or new: take what is known, skip the rest.
**`state=halt` is the request to shut down.** It is repeated until the rails go; there is no reply.
The microcontroller watches the host's 3.3 V.

One command, sum optional (it can be typed), answered `$R cap ok|no <value now>*XX`; a line it
cannot read is ignored.

| Command | Effect |
|---|---|
| `cap <mAh>` | capacity of one battery, 500-20000, or 0: unknown; kept in the last flash page |

## Behaviour beyond `power.md` 5

Choices made here where it says nothing; change them there and here together.

Sources
- A battery is there from 5.5 V at `IN` (20 ms): below that no eFuse is on. An empty slot reading
  up to 5.5 V is no battery; one reading 5.5-6.5 V is taken for an empty one and switched off.
- A battery can carry from 6.7 V (the halt's threshold), and is fit to start on, or to take over
  from USB, from 7.0 V.
- USB counts from 8.3 V at `IN`, until below 7.6 V; not from 10.5 V.

Start and stop
- Press: 0.3 s. Inputs on, 0.1 s, judge; refused: red blinks for 3 s. Then the clock, 5 V 10 ms
  later, VM 100 ms after that.
- A held button: the press that started the unit never halts it; held 6 s in all, it stops it.
- After anything that stops the unit, only a new press starts it, 1 s later at the earliest.
- Host's 3.3 V: gone 5 s while on, the rails go off; gone 0.5 s while halting. Power key: one pulse
  per start. A host that never comes up: the unit stays on. Halt with the host not up: off at once.
- A reset while running leaves everything off.

Batteries
- Switched off (1 s below 6.5 V) only while the **other battery** can carry, never on account of USB
  alone: on USB a battery is not drained, and unplugged it must still be there for the halt.
  "Under load" is not asked: behind ideal diodes a battery below the other carries nothing.
- Switched off until it reads under 5.5 V (taken out) or over 7.8 V, or the unit goes to sleep: a
  change made while asleep cannot be seen.
- Warn (below 7.0 V for 1 s) and halt (below 6.7 V for 5 s) go by the best battery not switched
  off, and only without USB.

USB
- Over its contract 20 ms with a battery fit: off for 10 s. Given back at once if the battery then
  cannot carry, and no new trip for 10 s after that.

Faults
- Rail signal low 2 ms, judged from 0.2 s after both rails are on: if a source was good enough to
  carry, latched `fault why=rail`, red for a minute, again after a tap; it outlives a reset (RAM), not
  a loss of supply. If none was, `off why=source`, not latched.
- No battery and no USB for 5 ms while something still powers the microcontroller: `off why=source`.

Gauge
- A table for two Li-ion cells, read with the voltage at `IN` plus the current times 0.15 ohm
  (assumed). `pmax` without USB: 25 W with two batteries that can carry, else 18 W.

## Untested

- All of `stm32g031.c`: the PLL, TIM2 and the gates, pin modes, ADC and VREFINT, I2C and its
  timing, flash writes, the NMI of an unreadable flash word, Stop and wake, the TMP102's shutdown,
  the watchdog. `check_image.py` sees only the vectors, sizes, stack and that the NMI handler looks at
  `FLASH_ECCR`.
- The HUSB238's status register: not in our datasheet (Rev 2.5); taken from Adafruit's driver.
- What an empty slot reads, ADC pin leakage and noise, the current monitors' accuracy (the USB
  limit compares with the contract as read), the charge table against real batteries.
- Brown-out: the option bytes' BOR level is left at its default.
