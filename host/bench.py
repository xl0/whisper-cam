#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Time per map for the kernels and builds, with the GPU clock sampled meanwhile. numpy only.

    bench.py [--device NAME] [--maps 40] [--band LO HI]

Each line is one short run of `wcam maps`. On a shared GPU the fastest map is the one least
disturbed; the median shows what the machine gave. "of peak" (a lower bound) = fastest beam stage against
2 x shader cores x the highest clock seen (--cores, NVIDIA), one MAC counted as two FLOPs.
"""
import argparse
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading

HERE = pathlib.Path(__file__).resolve().parent


def clocks(stop, seen):
    while not stop.is_set():
        r = subprocess.run(["nvidia-smi", "--query-gpu=clocks.sm", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True)
        seen.append(int(r.stdout.split()[0]))
        stop.wait(0.1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--device", default="")
    ap.add_argument("--maps", type=int, default=20)
    ap.add_argument("--band", type=float, nargs=2, default=[2, 100])
    ap.add_argument("--cores", type=int, default=6144)
    ap.add_argument("--kernels", nargs="*", default=["direct", "two-stage"])
    ap.add_argument("--mics", type=int, nargs="*", default=[208, 128, 64])
    args = ap.parse_args()
    nvidia = shutil.which("nvidia-smi") and "llvmpipe" not in args.device
    flags = {"direct": ["--direct"], "two-stage": [], "exact": ["--exact"]}
    with tempfile.TemporaryDirectory() as tmp:
        for mics in args.mics:
            rec = f"{tmp}/{mics}.wcr"
            subprocess.run([sys.executable, HERE / "sim.py", rec, "--mics", str(mics), "--seconds", str(args.maps * 0.04),
                            "--source", "noise,30,-15,inf,-30,20000,80000"], check=True, capture_output=True)
            for kernel in args.kernels:
                for fp in ["", "--fp16"]:
                    cmd = [HERE / "build/wcam", "maps", rec, "--mics", str(mics), "--count", str(args.maps),
                           "--band", *map(str, args.band), *flags[kernel], *([fp] if fp else [])]
                    if args.device:
                        cmd += ["--device", args.device]
                    stop, seen = threading.Event(), []
                    if nvidia:
                        t = threading.Thread(target=clocks, args=(stop, seen))
                        t.start()
                    r = subprocess.run(list(map(str, cmd)), capture_output=True, text=True, timeout=600)
                    stop.set()
                    if nvidia:
                        t.join()
                    if r.returncode:
                        sys.exit(r.stderr)
                    med, best, beam, cpu = map(float, re.search(
                        r"GPU ([\d.]+) ms per map \(median; fastest ([\d.]+), of which beams ([\d.]+)\), "
                        r"CPU ([\d.]+)", r.stdout).groups())
                    need, got = map(float, re.search(r"([\d.]+) GMAC/s needed.*?(\d+) GMAC/s achieved",
                                                     r.stdout).groups())
                    line = (f"{mics:4d} mics {kernel:9s} {'FP16' if fp else 'FP32'}: GPU median {med:7.2f} "
                            f"fastest {best:7.2f} (beams {beam:7.2f}) ms, CPU {cpu:5.1f} ms, "
                            f"needs {need:5.1f} GMAC/s, reached {got:5.0f}")
                    if nvidia:
                        # against the highest clock seen in the run: a lower bound
                        clock = max(seen)
                        line += (f", clock {min(seen)}-{clock} MHz (median {statistics.median(seen):.0f}), "
                                 f"{got / (args.cores * clock * 1e-3) * 100:4.1f} % of peak")
                    print(line, flush=True)


if __name__ == "__main__":
    main()
