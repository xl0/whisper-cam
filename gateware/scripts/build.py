#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthesise, place and route, and report use and clock speed for several placement seeds.

    build.py [--board array|i5] [--mics 208 128 64] [--seeds 1 2 3 4] [--jobs 4] [--device 25k]

The array board (caBGA256, speed 7; 208, 128, 96 or 64 mics) or the Colorlight i5 (caBGA381, speed 6,
the 32-microphone tile; --phy picks its PHY). Output goes to ../build/<board>-<mics>-<device>/:
netlist, logs, nextpnr reports, bitstreams.
"""
import argparse
import concurrent.futures
import json
import os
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
BOARDS = {"array": ("top", "CABGA256", "7", [208, 128, 64]), "i5": ("top_i5", "CABGA381", "6", [32])}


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


def place(board, out, device, seed):
    report = out / f"seed{seed}.json"
    log = out / f"seed{seed}.log"
    _, package, speed, _ = BOARDS[board]
    code = run(log, SUITE / "bin/nextpnr-ecp5", f"--{device}", "--package", package,
               "--speed", speed, "--json", out / "top.json", "--lpf", out / "top.lpf", "--seed", seed,
               "--report", report, "--textcfg", out / f"seed{seed}.config",
               "--timing-allow-fail")
    if code or not report.exists():
        sys.exit(f"place and route failed, see {log}")
    run(out / f"seed{seed}.pack.log", SUITE / "bin/ecppack", "--compress",
        out / f"seed{seed}.config", out / f"seed{seed}.bit")
    return json.loads(report.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--board", default="array", choices=BOARDS)
    ap.add_argument("--phy", type=int, default=0, choices=[0, 1])
    ap.add_argument("--mics", type=int, nargs="+")
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--device", default="25k", choices=["25k", "45k"])
    args = ap.parse_args()

    args.mics = args.mics or BOARDS[args.board][3]
    outs = {m: GW / "build" / f"{args.board}-{m}-{args.device}" for m in args.mics}
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for m, out in outs.items():
            out.mkdir(parents=True, exist_ok=True)
        list(pool.map(lambda m: synth(args.board, args.phy, m, outs[m]), outs))
        jobs = {(m, s): pool.submit(place, args.board, outs[m], args.device, s)
                for m in args.mics for s in args.seeds}
        reports = {k: f.result() for k, f in jobs.items()}

    for m in args.mics:
        use = reports[m, args.seeds[0]]["utilization"]
        # data, the clocks (13 buffers on the array board, 2 on the tile), and 11 for RGMII
        cells = m // 2 + (13 if args.board == "array" else (m // 2 + 7) // 8) + 11
        got = sum(use[c]["used"] for c in ("IOLOGIC", "SIOLOGIC") if c in use)
        assert got == cells, f"{got} registers in I/O cells, expected {cells}"
        print(f"\n{args.board}, {m} microphones, LFE5U-{args.device[:-1]}F")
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


if __name__ == "__main__":
    main()
