#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthesise, place and route, and report use and clock speed for several placement seeds.

    build.py [--board array|tile|i5] [--mics 208 128 64] [--seeds 1 2 3 4] [--jobs 4] [--device 25k]
             [--speed 6|7|8]

The array board (caBGA256, speed 7; 208, 128, 96 or 64 mics), the small board (tile: caBGA256, speed 7,
32 mics; the cheaper chip is speed 6) or the Colorlight i5 (caBGA381, speed 6, 32 mics; --phy picks its
PHY). Output goes to ../build/<board>-<mics>-<device>/, with -s<speed> if that is given: netlist, logs,
nextpnr reports, bitstreams.
"""
import argparse
import concurrent.futures
import functools
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

GW = Path(__file__).resolve().parent.parent
TOOLS = GW.parent / ".local/tools"
SUITE = TOOLS / "oss-cad-suite"
# the tools' wrappers write caches under $HOME otherwise
ENV = dict(os.environ, XDG_CONFIG_HOME=str(TOOLS / "xdg/config"), XDG_DATA_HOME=str(TOOLS / "xdg/data"))
CELLS = ("TRELLIS_COMB", "TRELLIS_FF", "TRELLIS_RAMW", "DP16KD", "MULT18X18D", "TRELLIS_IO",
         "IOLOGIC", "SIOLOGIC", "EHXPLLL", "DCCA")


def run(log, *cmd):
    with open(log, "w") as f:
        return subprocess.run([str(c) for c in cmd], cwd=GW, env=ENV, stdout=f,
                              stderr=subprocess.STDOUT).returncode


# top module, package, speed grade, default microphone counts
BOARDS = {"array": ("top", "CABGA256", "7", [208, 128, 64]), "tile": ("top_tile", "CABGA256", "7", [32]),
          "i5": ("top_i5", "CABGA381", "6", [32])}


def synth(board, phy, mics, out):
    top = BOARDS[board][0]
    sources = " ".join(f"rtl/{p.name}" for p in sorted((GW / "rtl").glob("*.v")))
    script = (f"read_verilog {sources}; chparam -set N_MICS {mics} {top}; "
              f"synth_ecp5 -top {top} -json {out / 'top.json'}; stat")
    if run(out / "synth.log", SUITE / "bin/yosys", "-p", script):
        sys.exit(f"synthesis failed, see {out / 'synth.log'}")
    lpf = subprocess.run([sys.executable, GW / "scripts/pins.py", str(mics), "--board", board,
                          "--phy", str(phy)], check=True, capture_output=True, text=True).stdout
    (out / "top.lpf").write_text(lpf)


def place(board, out, device, speed, seed):
    report = out / f"seed{seed}.json"
    log = out / f"seed{seed}.log"
    package = BOARDS[board][1]
    code = run(log, SUITE / "bin/nextpnr-ecp5", f"--{device}", "--package", package,
               "--speed", speed, "--json", out / "top.json", "--lpf", out / "top.lpf", "--seed", seed,
               "--report", report, "--textcfg", out / f"seed{seed}.config",
               "--timing-allow-fail", *(["--sdf", out / f"seed{seed}.sdf"] if board == "tile" else []))
    if code or not report.exists():
        sys.exit(f"place and route failed, see {log}")
    run(out / f"seed{seed}.pack.log", SUITE / "bin/ecppack", "--compress",
        out / f"seed{seed}.config", out / f"seed{seed}.bit")
    return json.loads(report.read_text())


# ECP5 datasheet FPGA-DS-02012, table 3.22, by speed grade: from a clock pin through a register in the I/O
# cell to a pin, and the hold time of such a register, ns. Both have the clock's way in, which nextpnr leaves out.
CLOCK_TO_PIN = {"8": 5.4, "7": 6.1, "6": 6.8}
HOLD = {"8": 2.7, "7": 3.0, "6": 3.3}


def ulpi_margins(sdf, speed):
    """Worst set-up at the USB3320 and in the FPGA, and hold in the FPGA, ns to spare. USB3320C, DS00001792E,
    table 4-3: needs 5.0 of set-up, gives its outputs 1.0 to 3.5 after its clock. The ways through the fabric
    are those nextpnr wrote (longest of min:typ:max): its own report leaves out all behind a DELAYG."""
    text = sdf.read_text().replace("\\", "")
    onward = {}                                    # pin: [(pin, ns)], wires and look-up tables
    for a, b, ps in re.findall(r"\(INTERCONNECT (\S+) (\S+) \(\d+:\d+:(\d+)\)", text):
        onward.setdefault(a, []).append((b, int(ps) / 1000))
    clocked = {}                                   # output of a register: ns after its clock
    for kind, cell, body in re.findall(r'\(CELLTYPE "(\w+)"\)\s*\(INSTANCE (\S+)\)(.*?)\n  \(CELL', text, re.S):
        for a, b, ps in re.findall(r"\(IOPATH (\w+) (\w+) \(\d+:\d+:(\d+)\)", body):
            if kind == "TRELLIS_COMB":
                onward.setdefault(f"{cell}/{a}", []).append((f"{cell}/{b}", int(ps) / 1000))
            elif kind == "TRELLIS_FF" and a == "CLK":
                clocked[f"{cell}/{b}"] = int(ps) / 1000

    @functools.cache
    def longest(pin, end):
        """ns from pin to the farthest pin that matches end, through wires and tables."""
        ways = [ns + longest(to, end) for to, ns in onward.get(pin, [])]
        return max(ways, default=0 if re.fullmatch(end, pin) else -math.inf)

    period, route = 1000 / 60, 0.4                 # 0.4: some 13 mm of track there and back, and the 33 ohm
    # DIR and NXT to registers, whose set-up is 0.27; the clock to the drivers' enable
    into = 0.27 + max(longest(f"ulpi_{name}$tr_io$IOL/INDD", r".*/(DI|M|CE|TXDATA0)") for name in ("dir", "nxt"))
    out = max(ns + longest(pin, r"u_ulpi\.bits\[\d\]\.io/T") for pin, ns in clocked.items())
    assert min(into, out) > 0, "a way of the ULPI pins was not found"
    delay = 127 * 0.025                            # RX_DELAY of ulpi.v
    return {"set-up at the USB3320": period - route - CLOCK_TO_PIN[speed] - out - 5.0,
            "set-up in the FPGA": period - route - 3.5 - delay - into,
            "hold in the FPGA": 1.0 + delay - HOLD[speed]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--board", default="array", choices=BOARDS)
    ap.add_argument("--phy", type=int, default=0, choices=[0, 1])
    ap.add_argument("--mics", type=int, nargs="+")
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--device", default="25k", choices=["25k", "45k"])
    ap.add_argument("--speed", choices=["6", "7", "8"], help="speed grade, if not the board's")
    args = ap.parse_args()

    args.mics = args.mics or BOARDS[args.board][3]
    outs = {m: GW / "build" / (f"{args.board}-{m}-{args.device}" + (f"-s{args.speed}" if args.speed else ""))
            for m in args.mics}
    speed = args.speed or BOARDS[args.board][2]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for m, out in outs.items():
            out.mkdir(parents=True, exist_ok=True)
        list(pool.map(lambda m: synth(args.board, args.phy, m, outs[m]), outs))
        jobs = {(m, s): pool.submit(place, args.board, outs[m], args.device, speed, s)
                for m in args.mics for s in args.seeds}
        reports = {k: f.result() for k, f in jobs.items()}

    for m in args.mics:
        use = reports[m, args.seeds[0]]["utilization"]
        # data, the clocks (13 buffers on the array board, else one per 8 lines), 11 for RGMII, and
        # 11 for ULPI: 8 data, STP, and the delays of DIR and NXT
        cells = m // 2 + (13 if args.board == "array" else (m // 2 + 7) // 8) + 11 + 11 * (args.board == "tile")
        got = sum(use[c]["used"] for c in ("IOLOGIC", "SIOLOGIC") if c in use)
        assert got == cells, f"{got} registers in I/O cells, expected {cells}"
        print(f"\n{args.board}, {m} microphones, LFE5U-{args.device[:-1]}F, speed {speed}")
        for cell in CELLS:
            if cell in use:
                u, a = use[cell]["used"], use[cell]["available"]
                print(f"  {cell:14s} {u:6d} / {a:6d}  {100 * u / a:5.1f} %")
        print("  maximum clock, MHz (needed)")
        clocks = {}
        for s in args.seeds:
            for net, f in reports[m, s]["fmax"].items():
                clocks.setdefault((net, f["constraint"]), []).append(f["achieved"])
        for (net, need), got in clocks.items():
            verdict = "ok" if min(got) >= need else "FAILS"
            print(f"  {net:32s} ({need:6.1f}) " + " ".join(f"{g:6.1f}" for g in got) + f"  {verdict}")
        good = [s for s in args.seeds if all(f["achieved"] >= f["constraint"] for f in reports[m, s]["fmax"].values())]
        print("  seeds that meet all clocks: " + (" ".join(map(str, good)) or "none"))
        if args.board == "tile":
            margins = [ulpi_margins(outs[m] / f"seed{s}.sdf", speed) for s in args.seeds]
            print("  ULPI, ns to spare")
            for what in margins[0]:
                got = [x[what] for x in margins]
                print(f"  {what:41s} " + " ".join(f"{g:6.1f}" for g in got) + f"  {'ok' if min(got) >= 0 else 'FAILS'}")


if __name__ == "__main__":
    main()
