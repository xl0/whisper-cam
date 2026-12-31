#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare pins.py with the boards as drawn: the pads of the saved .kicad_pcb and the nets on them.

    check_board.py [array|tile ...]     exit code 1 on any difference; run.py boards does the same

- every ball that pins.py uses is on the net of that signal, and every net that ends at a ball for
  signals is used by pins.py, or listed in UNUSED;
- the rail on each bank's supply balls is the voltage of pins.py;
- the microphones: following the copper from port pdm_d[i] and the level at SELECT to a sound port
  gives the position that the host has for that channel (docs/array-*.csv).
"""
import argparse
import contextlib
import io
import re
import sys
from pathlib import Path

import numpy as np

import pins

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "host"))
import sim  # noqa: E402

MICS = {"array": 208, "tile": 32}
NETS = {"rgmii_txc": "TXC", "rgmii_tx_ctl": "TXCTL", "rgmii_rxc": "RXC", "rgmii_rx_ctl": "RXCTL",
        "phy_rst_n": "PHYRSTB", "phy_mdc": "MDC", "phy_mdio": "MDIO", "clk_osc": "CLK24",
        "ulpi_rst_n": "ULPI_RESETB", "rgmii_txd": "TXD", "rgmii_rxd": "RXD", "pdm_d": "PDM",
        "pdm_clk": "FCLK", "ulpi_d": "ULPI_D"}           # others: the port's name in capitals
# at balls for signals, but not the gateware's: configuration, and on the array spare lines
CONFIG = {"CSSPIN", "SN", "MOSI", "MISO", "MCLK", "PROGRAMN", "INITN", "DONE", "CFG1", "TCK", "TMS", "TDI", "TDO"}
UNUSED = {"tile": CONFIG, "array": CONFIG | {"DBG0", "DBG1", "UART_TX", "UART_RX", "CAR_ON"}}


def footprints(board):
    """{reference: (x, y, {pad: (net, pin's function)})}"""
    text = (ROOT / f"hardware/{board}/{board}.kicad_pcb").read_text()
    out = {}
    for f in re.findall(r"^\t\(footprint .*?^\t\)", text, re.S | re.M):
        ref = re.search(r'\(property "Reference" "([^"]*)"', f)[1]
        at = re.search(r"\(translate ([-\d.]+) ([-\d.]+)\)", f)
        pads = {}
        for p in re.findall(r"^\t\t\(pad .*?^\t\t\)", f, re.S | re.M):
            find = lambda key: (re.search(rf'\({key} "([^"]*)"\)', p) or ["", ""])[1]
            pads[re.match(r'\s*\(pad "([^"]*)"', p)[1]] = find("net").rsplit("/", 1)[-1], find("pinfunction")
        out[ref] = float(at[1]), float(at[2]), pads
    return out


def differences(board):
    """What differs, as a list of sentences."""
    parts, wrong = footprints(board), []
    fpga = parts["U20"][2]
    assert len(fpga) == 256, f"{board}: U20 has {len(fpga)} pads"
    with contextlib.redirect_stdout(io.StringIO()):
        ports, _ = pins.array(208) if board == "array" else pins.tile(32)
    bank = pins.check(board, ports)

    used = set()
    for port, (ball, *_) in ports.items():
        name, index = re.fullmatch(r"(\w+?)(?:\[(\d+)\])?", port).groups()
        want = NETS.get(name, name.upper()) + (index or "")
        used.add(ball)
        if fpga[ball][0] != want:
            wrong.append(f"{port} is on {ball}, which the board has on {fpga[ball][0] or 'nothing'}, not {want}")
    supplies = 0
    for ball, (net, function) in fpga.items():
        if m := re.match(r"VCCIO(\d)_", function):
            supplies += 1
            volts = float(".".join(re.match(r"(\d)V(\d)", net).groups()))
            if volts != pins.SUPPLY[board][int(m[1])]:
                wrong.append(f"bank {m[1]} gets {net} at {ball}, pins.py has {pins.SUPPLY[board][int(m[1])]} V")
        elif ball in bank or net in CONFIG:
            if ball not in used and net and not net.startswith("unconnected-") and net not in UNUSED[board]:
                wrong.append(f"{net} at {ball} is not in pins.py")
    if supplies != 13:
        wrong.append(f"{supplies} supply balls of banks, not 13")

    # the board is drawn from the parts' side, which is how the camera's user sees it: +x right, y down
    n = MICS[board]
    drawn = np.full((n, 2), np.nan)
    for ref, (x, y, pads) in parts.items():
        if re.fullmatch(r"MK\d+", ref):
            line = int(re.fullmatch(r"PDM(\d+)", pads["1"][0])[1])
            drawn[2 * line + (pads["2"][0] == "GND")] = x, -y
    host = sim.positions(sim.layout(n), n) * 1e3
    off = drawn - host
    if not np.abs(off - np.median(off, axis=0)).max() < 0.02:            # nan: a channel without a microphone
        wrong.append("microphones are not where the host has their channels: "
                     f"{np.flatnonzero(~(np.abs(off - np.median(off, axis=0)).max(axis=1) < 0.02))[:10]}")
    return wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("boards", nargs="*", default=["array", "tile"])
    found = 0
    for board in ap.parse_args().boards:
        wrong = differences(board)
        found += len(wrong)
        print(f"{board}: " + ("\n  ".join(["", *wrong]) if wrong else "pins, banks and microphones as drawn"))
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
