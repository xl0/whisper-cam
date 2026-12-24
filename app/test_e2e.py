#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""End to end, without a screen: a simulated scene with two leaks goes through wcamd, wcamctl presses
keys, and the state, the files and the picture are checked. Needs a Vulkan device and numpy,
matplotlib.

    python3 app/test_e2e.py BUILD_DIR [--keep DIR] [--device NAME]
"""
import argparse
import base64
import io
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib.image
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MICS, THREADS = 128, "2"
# AZ, EL (deg), level, band: a loud leak up on the left, a weaker one of higher pitch down on the right
LEAK_A, LEAK_B = (-18, 8, -30, 22000, 28000), (15, -10, -36, 38000, 44000)

checks = failed = 0


def check(ok, what):
    global checks, failed
    checks += 1
    if not ok:
        failed += 1
        print("FAILED:", what)


def pairs(path):
    """A file of settings or metadata: "key value" lines with %XX escapes."""
    unescape = lambda s: re.sub("%([0-9A-F]{2})", lambda m: chr(int(m[1], 16)) if m[1] != "00" else "", s)
    return dict((unescape(k), unescape(v)) for k, v in (line.split(" ") for line in path.read_text().splitlines()))


def direction(leak):
    return np.sin(np.radians(leak[0])), np.sin(np.radians(leak[1]))


def pixel(ux, uy):
    """ui.cpp's project()."""
    f = 490 / np.tan(np.radians(105 / 2))
    uz = np.sqrt(1 - ux * ux - uy * uy)
    return 150 + 490 + f * ux / uz, 44 + 275.5 - f * uy / uz


class Rig:
    def __init__(self, build, work, device):
        self.build, self.work, self.device = build, work, device
        self.sock = work / "sock"
        self.env = dict(os.environ, OMP_NUM_THREADS=THREADS, SDL_AUDIODRIVER="dummy")
        self.daemon = None

    def start(self):
        args = [self.build / "wcamd", "--socket", self.sock, "--data", self.work / "data", "--export", self.work / "usb",
                "--file", self.work / "scene.wcr", "--mics", str(MICS), "--threads", THREADS, "--history", "3",
                "--camera", "sim", "--sim"]
        if self.device:
            args += ["--device", self.device]
        self.daemon = subprocess.Popen(args, env=self.env, stdout=open(self.work / "wcamd.log", "a"), stderr=subprocess.STDOUT)
        for _ in range(300):
            if self.sock.exists() and self.daemon.poll() is None:
                return
            time.sleep(0.1)
        raise SystemExit("wcamd did not start:\n" + (self.work / "wcamd.log").read_text())

    def stop(self, how=signal.SIGTERM):
        if self.daemon and self.daemon.poll() is None:
            self.daemon.send_signal(how)
            self.daemon.wait(10)
        if how == signal.SIGKILL:
            self.sock.unlink()

    def keys(self, *steps):
        """Run wcamctl over these steps; returns what `show` printed."""
        r = subprocess.run([self.build / "wcamctl", "--socket", self.sock, *steps], capture_output=True, text=True,
                           timeout=60, env=self.env)
        if r.returncode:
            print(r.stdout, r.stderr, (self.work / "wcamd.log").read_text(), sep="\n")
            raise SystemExit(f"wcamctl failed at {steps}")
        return r.stdout


def images(svg):
    """The pictures inside a screenshot: {type: bytes}."""
    found = {}
    for e in ET.parse(svg).iter("{http://www.w3.org/2000/svg}image"):
        kind, data = e.get("{http://www.w3.org/1999/xlink}href").split(";base64,")
        found[kind.split("/")[1]] = base64.b64decode(data)
    return found


def texts(svg):
    return [e.text or "" for e in ET.parse(svg).iter("{http://www.w3.org/2000/svg}text")]


def run(rig):
    work, data = rig.work, rig.work / "data" / "captures"
    rig.start()

    # --- find the second leak, select it, narrow the band onto it
    both = rig.keys("until:marker 2", "wait:1", "show")
    check("marker 1 selected" in both and both.count("\nmarker ") == 2, "two sources, the louder selected:\n" + both)
    narrow = rig.keys("TR", "until:marker 2 selected", "wait:0.6", f"shot:{work}/selected.svg", "TD", "wait:0.8", "TD", "TD", "wait:1.5", "show",
                      f"shot:{work}/narrow.svg")
    lo, hi = map(int, re.search(r"BAND (\d+)-(\d+) kHz", narrow).groups())
    check(36 <= lo <= 41 and 41 <= hi <= 46 and hi - lo <= 10, f"band narrowed onto the second leak: {lo}-{hi} kHz")
    check(narrow.count("\nmarker ") == 1 and "selected" in narrow, "only the second source is left in the band:\n" + narrow)
    check("selected source" in texts(work / "selected.svg"), "a source that is not the loudest has its beam's spectrum")
    check("all sound" in texts(work / "narrow.svg"), "alone in the band it is the loudest: no beam is run")

    # --- freeze, capture, note
    frozen = rig.keys("T1", "until:status FROZEN", "wait:0.5", f"shot:{work}/frozen1.svg", "wait:0.5",
                      f"shot:{work}/frozen.svg", "show")
    check("key L1 FREEZE = FROZEN *" in frozen, "the freeze key is lit")
    check(images(work / "frozen1.svg")["jpeg"] == images(work / "frozen.svg")["jpeg"], "the picture stands still")
    saved = rig.keys("L2", "until:SAVED 0001", "L3", "TP", "TD", "TP", "show", "L3", "wait:0.3")
    check("entry leak at flange_" in saved, "note from two phrases:\n" + saved)
    shot = data / "0001"
    meta = pairs(shot / "meta")
    check(meta["kind"] == "picture" and meta["frozen"] == "1" and meta["note"] == "leak at flange", f"meta {meta}")
    check(36000 <= float(meta["band_lo"]) <= 40000 and 42000 <= float(meta["band_hi"]) <= 46000, "band in the capture")
    sources = [s.split(",") for s in meta["sources"].split()]
    ub = direction(LEAK_B)
    check(len(sources) == 1 and sources[0][0] == meta["selected"]
          and np.hypot(float(sources[0][1]) - ub[0], float(sources[0][2]) - ub[1]) < 0.04,
          f"the captured source is the second leak: {meta['sources']}")
    nx, ny = int(meta["nx"]), int(meta["ny"])
    maps = np.fromfile(shot / "map.bin", np.float32).reshape(2, ny, nx)
    j, i = np.unravel_index(np.argmax(maps[1]), (ny, nx))
    peak = ((i / (nx - 1) * 2 - 1) * float(meta["span_x"]), (j / (ny - 1) * 2 - 1) * float(meta["span_y"]))
    check(np.hypot(peak[0] - ub[0], peak[1] - ub[1]) < 0.04, f"the stored map peaks at the second leak: {peak}")
    check((shot / "picture.jpg").read_bytes() == images(work / "frozen.svg")["jpeg"], "the stored picture is the frozen one")

    # --- the picture on the screen: the map's colour lies where the leak is
    png = matplotlib.image.imread(io.BytesIO(images(work / "frozen.svg")["png"]), format="png")
    alpha = png[:, :, 3]
    check(alpha.max() > 0.3, "the screenshot has a map over the picture")
    y, x = np.nonzero(alpha > 0.3)
    at = (150 + 4 * np.average(x + 0.5, weights=alpha[y, x]), 44 + 4 * np.average(y + 0.5, weights=alpha[y, x]))
    want = pixel(*ub)
    check(np.hypot(at[0] - want[0], at[1] - want[1]) < 30, f"map centred at {at}, the leak is at {want}")

    # --- review, then live again
    review = rig.keys("B1", "until:CAPTURE 1 OF 1", "wait:0.3", "show", f"shot:{work}/gallery.svg", "B3", "T1",
                      "until:status LIVE", "wait:0.5", "show")
    check("row> 0001  picture" in review and "leak at flange" in review, "the gallery lists it:\n" + review)
    check(set(images(work / "gallery.svg")) == {"jpeg", "png"}, "the gallery shows picture and map")
    last = review.split("page LIVE")[-1]
    check("status LIVE" in last and "status FROZEN" not in last, "live again after the trigger")

    # --- a full pull captures with raw audio; a clip; export; delete by two keys
    rig.keys("send:set,raw,on", "wait:1", "down:T1", "down:T2", "up:T2", "up:T1", "until:SAVED 0002", "wait:2.5")
    raw = data / "0002" / "raw.wcr"
    per_second = 240000 / 5 * (26 + 5 * MICS * 2)          # packets of 5 samples: (723 - 13) // 128
    check(raw.exists() and 0.8 < raw.stat().st_size / per_second < 2, "raw audio with the second before the press")
    rec = rig.keys("L4", "wait:1.5", "show", "TR", "L4", "until:SAVED 0003")
    check(re.search(r"status REC 0:0\d", rec) is not None, "recording is shown:\n" + rec)
    clip = data / "0003"
    log = (clip / "log").read_text().split("\n")
    frames = [l.split() for l in log if l.startswith("frame")]
    check(len(frames) >= 10 and sum(l.startswith("map") for l in log) >= 10, "frames and maps in the clip")
    check(any(l.startswith("key") for l in log), "key presses are marked in the clip")
    video = (clip / "video.mjpeg").read_bytes()
    check(all(video[int(a):int(a) + 2] == b"\xff\xd8" for _, _, a, _ in frames), "the log points at the frames")
    check(float(pairs(clip / "meta")["seconds"]) > 1, "clip length")
    rig.keys("B1", "until:CAPTURE 3 OF 3", "R1", "until:EXPORTED 0003", "R4", "until:DELETE 0003?", "R3",
             "until:CAPTURE 2 OF 2", "B3")
    check((work / "usb" / "0003" / "video.mjpeg").read_bytes() == video, "exported")
    check(not clip.exists(), "deleted")

    # --- power pulled in the middle of a clip: settings and what was recorded survive
    rig.keys("send:sim,batt,9", "R5", "wait:1", "L4", "wait:2")
    rig.stop(signal.SIGKILL)
    rig.start()
    after = rig.keys("until:marker", "show")
    check("key R5 OVERLAY = MARKS" in after and re.search(r"BAND \d+-\d+ kHz", after) is not None, "settings kept:\n" + after)
    cut = data / "0004"             # 0003 was deleted: its number does not come back
    check(pairs(cut / "meta")["kind"] == "clip" and (cut / "video.mjpeg").stat().st_size > 10000, "the cut clip is there")
    check("alert BATTERY LOW [caution]" in rig.keys("send:sim,batt,9", "until:BATT 9 %", "show"), "battery caution")
    check("alert NO CAMERA [caution]" in rig.keys("send:sim,camera,0", "until:NO CAMERA", "show"), "camera caution")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--keep", type=Path, help="work there and leave the files")
    ap.add_argument("--device", help="Vulkan device for wcamd, as wcam's --device")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = (args.keep or Path(tmp)).resolve()
        work.mkdir(parents=True, exist_ok=True)
        (work / "usb").mkdir(exist_ok=True)
        leaks = [a for k in (LEAK_A, LEAK_B) for a in ("--source", "noise,%g,%g,1.5,%g,%g,%g" % k)]
        subprocess.run([sys.executable, ROOT / "host" / "sim.py", work / "scene.wcr", "--mics", str(MICS), *leaks],
                       check=True, env=dict(os.environ, OMP_NUM_THREADS=THREADS, OPENBLAS_NUM_THREADS=THREADS))
        rig = Rig(args.build.resolve(), work, args.device)
        try:
            run(rig)
        finally:
            rig.stop()
    print(f"{checks} checks, {failed} failed")
    sys.exit(failed != 0)


if __name__ == "__main__":
    main()
