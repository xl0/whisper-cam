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
import socket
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


def word(s):
    return "".join("%%%02X" % c if c <= 32 or c in b"%+" else chr(c) for c in s.encode()).encode("latin1") or b"%00"


def unword(b):
    return re.sub(rb"%([0-9A-F]{2})", lambda m: bytes([int(m[1], 16)]) if m[1] != b"00" else b"", b).decode()


class Client:
    """The protocol itself, for what wcamctl cannot send or show."""

    def __init__(self, path, *subscribe):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(str(path))
        self.sock.settimeout(0.05)
        self.data = b""
        if subscribe:
            self.send("sub", *subscribe)

    def send(self, *words, blob=b""):
        line = b" ".join(word(str(w)) for w in words) + (b" +%d" % len(blob) if blob else b"")
        self.sock.sendall(line + b"\n" + blob)

    def read(self, seconds):
        """What arrives in this time: [(words, payload)]."""
        got, end = [], time.time() + seconds
        while True:
            try:
                self.data += self.sock.recv(1 << 20)
            except socket.timeout:
                pass
            while b"\n" in self.data:
                line, rest = self.data.split(b"\n", 1)
                words = line.split(b" ")
                size = int(words.pop()[1:]) if words[-1].startswith(b"+") else 0
                if len(rest) < size:
                    break
                got.append(([unword(w) for w in words], rest[:size]))
                self.data = rest[size:]
            if time.time() > end:
                return got


def of(messages, verb):
    return [m for m in messages if m[0][0] == verb]


def later(rig):
    """The service's part of report pictures, the phrase file and playing clips."""
    work, data = rig.work, rig.work / "data" / "captures"
    phrases, played = rig.work / "data" / "phrases.txt", work / "played.pcm"
    rig.stop()
    rig.env.update(SDL_AUDIODRIVER="disk", SDL_DISKAUDIOFILE=str(played))    # "sound" into a file
    phrases.write_text("# mine\n\n  gas leak \nventil \u00fc\n")
    rig.start()
    c = Client(rig.sock)
    first = c.read(0.5)
    check([m[0] for m in of(first, "phrases")] == [["phrases", "gas leak", "ventil \u00fc"]], f"phrases {of(first, 'phrases')}")

    def phrase_state():
        got = c.read(1.0)
        words = [w for w in of(got, "state")[-1][0] if w.startswith("phrases=")]
        lists = of(got, "phrases")
        return words[0][8:], (lists[-1][0][1:] if lists else None)

    for text, why in (("x" * 41 + "\n", "line 1 is over 40 characters"), ("ok\n" * 33, "over 32 phrases"),
                      ("# nothing\n", "no phrase in it"), ("a\n" + "# pad\n" * 800, "over 4096 bytes"),
                      (b"fine\n\xff\xfe\n", "line 2 is not UTF-8")):
        phrases.write_bytes(text if isinstance(text, bytes) else text.encode())
        state, got = phrase_state()
        check(state == why and got == [], f"phrase file: {why!r}, got {state!r} {got}")
    phrases.write_text("\u00e9" * 40 + "\n")          # 40 characters, 80 bytes: allowed
    state, got = phrase_state()
    check(state == "" and got == ["\u00e9" * 40], f"forty characters: {state!r}")
    phrases.chmod(0)
    state, got = phrase_state()
    check(state == "cannot be read" or os.geteuid() == 0, f"unreadable: {state!r}")
    phrases.unlink()
    phrases.mkdir()
    state, _ = phrase_state()
    check(state == "not a file", f"a directory: {state!r}")
    phrases.rmdir()
    state, got = phrase_state()
    check(state == "" and got == [], f"no file, no complaint: {state!r} {got}")

    # --- the report picture, drawn by a client
    report = data / "0001" / "report.jpg"
    c.send("show", "0001")
    check([m[1] for m in of(c.read(0.5), "previewstill")] == [b""], "none drawn yet")
    c.send("annotate", "0001", "an older note", blob=b"stale")
    c.read(0.3)
    check(not report.exists(), "a picture of an older note is refused")
    drawn = b"\xff\xd8" + os.urandom(300000) + b"\xff\xd9"       # larger than one read of the socket
    c.send("annotate", "0001", "leak at flange", blob=drawn)
    c.read(0.5)
    check(report.exists() and report.read_bytes() == drawn, "the report picture is stored")
    c.send("show", "0001")
    c.send("export", "0001")
    got = c.read(0.5)
    check([m[1] for m in of(got, "previewstill")] == [drawn], "and shown")
    check((work / "usb" / "0001" / "report.jpg").read_bytes() == drawn, "and exported")
    c.send("note", "0001", "leak at flange")
    check(not of(c.read(0.3), "changed") and report.exists(), "the same note changes nothing")
    c.send("note", "0001", "other")
    got = c.read(0.5)
    check([m[0] for m in of(got, "changed")] == [["changed", "0001"]] and not report.exists(), "a new note: draw again")

    # --- a clip with what is listened to
    c.send("audio", 1)
    c.read(0.5)
    c.send("rec", 1)
    c.read(2.5)
    c.send("rec", 0)
    saved = of(c.read(0.5), "saved")
    c.send("audio", 0)
    clip = data / saved[0][0][1]
    name = clip.name
    log = [l.split() for l in (clip / "log").read_text().split("\n") if l]
    sound = [l for l in log if l[0] == "audio"]
    seconds = float(pairs(clip / "meta")["seconds"])
    size = (clip / "audio.pcm").stat().st_size
    check(sound and abs(size / 96000 - seconds) < 0.6, f"sound in the clip: {size / 96000:.2f} s of {seconds}")
    pcm = np.fromfile(clip / "audio.pcm", np.int16)
    check(np.abs(pcm).max() > 100, "and it is not silence")
    check(all(len(l) == 5 and float(l[4]) >= 0 for l in log if l[0] == "map"), "maps are logged with their threshold")

    # --- played
    c.read(0.5)
    before = played.stat().st_size
    check(np.abs(np.fromfile(played, np.int16)[before // 2 - 4000:]).max() == 0, "quiet before playing")
    c.send("show", name)
    got = c.read(0.5)
    check([m[0][1:] for m in of(got, "playing")][-1][1:] == ["0", of(got, "playing")[-1][0][3], "0"], "opened, standing")
    length = float(of(got, "playing")[-1][0][3])
    check(abs(length - seconds) < 0.4 and of(got, "preview") and of(got, "previewmap"), f"first picture and map, {length} s")
    c.send("play", name, 0, 1)
    got = c.read(1.2)
    at = [float(m[0][2]) for m in of(got, "playing")]
    check(len(at) >= 8 and at == sorted(at) and 0.8 < at[-1] < 1.5, f"the position runs: {at}")
    pictures = {m[1] for m in of(got, "preview")}
    check(len(pictures) >= 7 and len(of(got, "previewmap")) >= 7, f"{len(pictures)} pictures in 1.2 s of 10/s")
    heard = np.fromfile(played, np.int16)[before // 2:]
    check(heard.size and np.abs(heard).max() > 20, "the clip's sound is played")
    c.send("play", name, at[-1], 0)
    got = c.read(0.4)
    check(of(got, "playing")[-1][0][4] == "0" and not of(c.read(0.5), "playing"), "paused: it stands")
    c.send("play", name, 1.5, 0)
    got = c.read(0.5)
    frames = [l for l in log if l[0] == "frame" and float(l[1]) <= 1.5]
    video = (clip / "video.mjpeg").read_bytes()
    want = video[int(frames[-1][2]):][:int(frames[-1][3])]
    check([m[1] for m in of(got, "preview")] == [want], "a step shows the frame of that time")
    c.send("play", name, length - 0.3, 1)
    got = c.read(1.0)
    last = of(got, "playing")[-1][0]
    check(last[4] == "0" and abs(float(last[2]) - length) < 0.01, f"stops at its end: {last}")
    c.send("play", "0001", 0, 1)
    check(not of(c.read(0.3), "playing"), "a picture is not played")
    c.send("play", name, 0, 1)
    c.read(0.3)
    c.send("delete", name)
    c.read(0.3)
    check(not of(c.read(0.5), "playing") and not clip.exists(), "deleted while playing")

    # --- a clip cut off in mid write still plays
    c.send("audio", 1)
    c.send("rec", 1)
    c.read(2.2)
    rig.stop(signal.SIGKILL)
    cut = max(data.iterdir(), key=lambda d: int(d.name))
    os.truncate(cut / "audio.pcm", (cut / "audio.pcm").stat().st_size // 2)
    with open(cut / "log", "a") as f:
        f.write("frame 99.0 0 10\nframe 1.0 99999999 5")
    rig.start()
    c = Client(rig.sock)
    c.send("play", cut.name, 0, 1)
    got = c.read(1.0)
    check(of(got, "preview") and 1 < float(of(got, "playing")[-1][0][3]) < 100 and rig.daemon.poll() is None,
          f"the cut clip plays: {of(got, 'playing')[-1:]}")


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
            later(rig)
        finally:
            rig.stop()
    print(f"{checks} checks, {failed} failed")
    sys.exit(failed != 0)


if __name__ == "__main__":
    main()
