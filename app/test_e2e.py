#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""End to end, without a screen: a simulated scene with two leaks goes through wcamd, wcamctl presses
keys, and the state, the files and the picture are checked. Needs a Vulkan device and numpy,
matplotlib.

    python3 app/test_e2e.py BUILD_DIR [--keep DIR] [--device NAME]
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import base64
import io
import os
import re
import shutil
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

    def start(self, *more):
        fake = self.work / "exporter"
        if not fake.exists():
            fake.write_text(EXPORTER)
            fake.chmod(0o755)
            (self.work / "how").write_text("ok")
        args = [self.build / "wcamd", "--socket", self.sock, "--data", self.work / "data", "--export", self.work / "usb",
                "--exporter", fake,
                "--file", self.work / "scene.wcr", "--mics", str(MICS), "--threads", THREADS, "--history", "3",
                "--camera", "sim", "--sim", *more]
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

    def keys_while(self, sending, *steps):
        """keys(), with `sending` repeated meanwhile."""
        with ThreadPoolExecutor(1) as pool:
            done = pool.submit(self.keys, *steps)
            while not done.done():
                sending()
                time.sleep(0.2)
            return done.result()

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


    def until(self, ok, seconds=20):
        """Read until ok(the messages so far), for a machine that is busy; returns them."""
        got, end = [], time.time() + seconds
        while not ok(got) and time.time() < end:
            got += self.read(0.1)
        return got


def place(usb, capture):
    """Where a capture goes on an empty drive (app/service/store.h)."""
    meta = pairs(capture / "meta")
    return usb / (meta["when"].replace(" ", "_").replace(":", "") + "_" + capture.name)


def contents(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def of(messages, verb):
    return [m for m in messages if m[0][0] == verb]


class Mcu:
    """A pty playing the power microcontroller (firmware/power/README.md)."""

    def __init__(self):
        self.master, slave = os.openpty()
        self.path = os.ttyname(slave)
        os.close(slave)

    def raw(self, data):
        os.write(self.master, data)

    def line(self, text, sum=None):
        x = 0
        for byte in text.encode():
            x ^= byte
        self.raw(b"$%s*%02X\r\n" % (text.encode(), x if sum is None else sum))


def power(rig):
    """Battery, warnings and halt: from the serial line to the state, the files and the command."""
    work, data = rig.work, rig.work / "data" / "captures"
    mcu, halted = Mcu(), work / "halted"
    # the command looks at what is on the disk when it runs
    command = f"cat {data}/0001/meta >> {halted}; echo SHUT >> {halted}"
    rig.start("--mcu", mcu.path, "--on-halt", command, "--no-audio")
    c = Client(rig.sock)

    def state(want, sending):
        """Repeat the line until the state has these words (None: has no such key; ...: any value)."""
        def now(got):
            states = of(got, "state")
            return dict(w.split("=", 1) for w in states[-1][0][1:]) if states else None

        got, end = [], time.time() + 20
        while time.time() < end:
            sending()
            got = c.read(0.15)
            s = now(got)
            if s is not None and all(k in s if v is ... else s.get(k) == v for k, v in want.items()):
                return got
        check(False, f"state {want}, got {now(got)}")
        return got

    state({"batt": None, "halt": None}, lambda: None)
    on = ("S state=on src=a,b pmax=25000 batt=62 min=99 a_mv=7600 a_ma=700 a_pct=62 a_mah=120 "
          "b_mv=7600 b_ma=700 b_pct=62 b_mah=120 array=312 later=1")
    state({"batt": "62", "batt_min": "99", "usb": None, "halt": None}, lambda: mcu.line(on))

    # noise, a wrong sum, a line cut off, a flood without an end: none of it is believed or harmful
    def noise():
        mcu.raw(os.urandom(300).replace(b"$", b"?") + b"x" * 2000 + b"\n$S state=on bat")
        mcu.line("S state=on batt=1", sum=0x55)
        mcu.raw(b"$S state=halt why=low left=3*00\r\n\x00\xff")
        mcu.line("R cap ok 4000")

    for _ in range(5):
        noise()
    got = c.read(0.5)
    check(all("batt=62" in m[0] and not any(w.startswith("halt") for w in m[0]) for m in of(got, "state")[-2:]),
          f"noise is dropped: {of(got, 'state')[-1:]}")
    state({"batt": "61"}, lambda: (mcu.raw(b"\x00garbage"), mcu.line("S state=on src=a batt=61")))
    screen = rig.keys_while(lambda: mcu.line("S state=on batt=61 min=98"), "until:BATT 61", "show")
    check("status BATT 61 % 98 min" in screen, "the screen:\n" + screen)
    state({"batt": "61", "usb": "1", "power_warn": "a-empty,usb-weak"},
          lambda: mcu.line("S state=on src=usb pmax=14400 usb=2000 batt=61 warn=a-empty,usb-weak"))
    time.sleep(3.5)
    state({"batt": None, "usb": None}, lambda: None)          # silent: not vouched for any more
    check(not halted.exists(), "nothing shut down yet")

    c.send("capture", 0)
    c.until(lambda got: of(got, "saved"))
    c.send("note", "0001", "before the end")
    c.send("rec", 1)
    c.read(1.5)
    clip = data / "0002"
    check("seconds" not in pairs(clip / "meta"), "a clip being recorded")
    got = state({"halt": "low", "halt_left": "28"}, lambda: mcu.line("S state=halt why=low left=28 src=a batt=2"))
    got += c.read(0.5)
    check("seconds" in pairs(clip / "meta"), "halt finishes the clip")
    for _ in range(10):
        mcu.line("S state=halt why=low left=27 src=a batt=2")
        c.send("rec", 1)
        got += c.read(0.1)
    check("SHUTTING DOWN" in [m[0][2] for m in of(got, "msg")] and len(list(data.iterdir())) == 2,
          "no new clip while halting")
    text = halted.read_text() if halted.exists() else ""
    check(text.count("SHUT") == 1 and "before%20the%20end" in text,
          f"the command ran once, after the files were written: {text!r}")
    check(rig.daemon.poll() is None, "the service itself stays")
    rig.stop()

    # without a command: only said
    rig.start("--mcu", mcu.path, "--no-audio")
    c = Client(rig.sock)
    state({"halt": "button"}, lambda: mcu.line("S state=halt why=button left=30"))
    c.read(0.5)
    check("no --on-halt command" in (work / "wcamd.log").read_text() and rig.daemon.poll() is None,
          "by default nothing is shut down")
    os.close(mcu.master)                                      # the other side goes: the service goes on
    time.sleep(3.5)
    state({"batt": None, "halt": None}, lambda: None)
    rig.stop()

    # the firmware itself at the other end, from the button to the rails
    firmware, down = ROOT / "firmware" / "power", work / "down"
    subprocess.run(["cc", "-std=c11", "-O1", firmware / "live.c", firmware / "power.c", "-lm", "-lutil", "-o", work / "live"],
                   check=True)
    live = subprocess.Popen([work / "live", down], stdout=subprocess.PIPE, text=True)
    rig.start("--mcu", live.stdout.readline().strip(), "--on-halt", f"touch {down}", "--no-audio")
    c = Client(rig.sock)
    got = state({"batt_min": ..., "halt": None}, lambda: None)
    said = dict(w.split("=", 1) for w in of(got, "state")[-1][0][1:])
    check(60 <= int(said.get("batt", 0)) <= 80 and said.get("batt_min", "").isdigit(), f"the firmware's battery: {said}")
    live.send_signal(signal.SIGUSR1)
    state({"halt": "button"}, lambda: None)
    try:
        check(live.wait(15) == 0, "power is cut after the host is down")
    except subprocess.TimeoutExpired:
        live.kill()
        check(False, "power is cut in the end")
    rig.stop()


def later(rig):
    """The service's part of report pictures, the phrase file, playing and exporting clips."""
    work, data = rig.work, rig.work / "data" / "captures"
    phrases, played = rig.work / "data" / "phrases.txt", work / "played.pcm"
    rig.env.update(SDL_AUDIODRIVER="disk", SDL_DISKAUDIOFILE=str(played))    # "sound" into a file
    phrases.parent.mkdir(exist_ok=True)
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
    c.send("capture", 0)
    c.send("note", "0001", "leak at flange")
    c.read(1.0)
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
    # the drive already holds captures of the same number, and of the very same name: another camera's,
    # one of before captures had a "uid", and a folder of the owner's
    usb, ours = work / "usb", place(work / "usb", data / "0001")
    theirs = [usb / "0001", ours, usb / f"{ours.name}_2", usb / "2020-01-01_000000_0001"]
    for folder, meta in zip(theirs, ("kind picture\nuid 0123\n", "kind picture\nuid 0123\n", None, "kind clip\n")):
        folder.mkdir()
        (folder / "picture.jpg").write_bytes(os.urandom(1000))
        if meta:
            (folder / "meta").write_text(meta)
    before = [contents(f) for f in theirs]
    check(len(pairs(data / "0001" / "meta")["uid"]) == 16, "a capture has its own mark")
    mine = usb / f"{ours.name}_3"
    c.send("show", "0001")
    c.send("export", "0001")
    got = c.read(0.5)
    check(f"EXPORTED {mine.name}" in [m[0][2] for m in of(got, "msg")], f"told where it went: {of(got, 'msg')}")
    check(re.fullmatch(r"\d{4}-\d\d-\d\d_\d{6}_0001", ours.name) is not None, f"named by time and number: {ours.name}")
    check([m[1] for m in of(got, "previewstill")] == [drawn], "and shown")
    check((mine / "report.jpg").exists() and (mine / "report.jpg").read_bytes() == drawn, "and exported")
    c.send("note", "0001", "leak at flange")
    check(not of(c.read(0.3), "changed") and report.exists(), "the same note changes nothing")
    c.send("export", "0001")
    c.read(0.5)
    check([contents(f) for f in theirs] == before, "nothing of the others' is changed or gone")
    check(sorted(p.name for p in usb.iterdir()) == sorted([f.name for f in theirs] + [mine.name]),
          f"the same capture replaces its own folder: {[p.name for p in usb.iterdir()]}")
    # a capture of before there was a "uid" cannot be told from others without one: it replaces nothing
    meta = data / "0001" / "meta"
    kept = meta.read_text()
    meta.write_text("".join(line for line in kept.splitlines(True) if not line.startswith("uid ")))
    c.send("export", "0001")
    c.read(0.5)
    meta.write_text(kept)
    check([contents(f) for f in theirs] == before and (usb / f"{ours.name}_4" / "picture.jpg").exists(),
          f"without a mark, nothing is replaced: {[p.name for p in usb.iterdir()]}")
    c.send("note", "0001", "other")
    got = c.read(0.5)
    check([m[0] for m in of(got, "changed")] == [["changed", "0001"]] and not report.exists(), "a new note: draw again")

    # --- a clip with what is listened to
    c.send("audio", 1)
    c.read(0.5)
    c.send("rec", 1)
    c.read(1.5)
    c.send("set", "range", "14")
    c.read(1.0)
    c.send("export", "%04d" % max(int(d.name) for d in data.iterdir()))
    check("STILL RECORDING" in [m[0][2] for m in of(c.read(0.3), "msg")], "a clip being recorded")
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
    heard = [l for l in log if l[0] == "sources"]
    check(len(heard) == sum(l[0] == "map" for l in log) and any(len(l) > 3 for l in heard), "and the sources with each")
    check([l[2:] for l in log if l[0] == "set"] == [["range", "14"]], "a setting changed while recording is logged")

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
    check(len(pictures) >= 7 and len(of(got, "previewmap")) >= 4, f"{len(pictures)} pictures in 1.2 s of 10/s")
    marked = [m[0][3:] for m in of(got, "previewsources") if m[0][1] == name]
    logged = [l[3:] for l in log if l[0] == "sources"]
    check(len(marked) >= 4 and all(w in logged for w in marked) and any(marked), "its sources come with it")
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
    want = [l[2:] for l in log if l[0] == "sources" and float(l[1]) <= 1.5][-1]
    check([m[0][2:] for m in of(got, "previewsources")] == [want], "and the sources of that time")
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

    # --- a clip of before the sources were logged
    old = (cut / "log").read_text().split("\n")
    (cut / "log").write_text("".join(l + "\n" for l in old if l and not l.startswith(("sources", "set"))))
    c.send("play", "", 0, 0)
    c.read(0.5)                                  # what was on its way
    c.send("play", cut.name, 0, 1)
    got = c.until(lambda got: of(got, "previewmap"))
    check(of(got, "preview") and of(got, "previewmap") and not of(got, "previewsources"), "an old clip plays")

    # a second clip is wanted: a copy of the cut one
    second = data / "0090"
    shutil.copytree(cut, second)
    exports(rig, c, [cut, second])


# What stands for wcam-ui --export-clip (Qt is not on every machine; app/qt/test runs the real one).
# The file `how` beside it says how it goes.
EXPORTER = """#!/usr/bin/env python3
import os, shutil, sys, time
from pathlib import Path
here = Path(__file__).parent
how, (_, clip, to) = (here / "how").read_text(), sys.argv[1:]
(here / "pid").write_text(str(os.getpid()))
meta = dict(l.split(" ", 1) for l in (Path(clip) / "meta").read_text().splitlines())
name = meta["when"].replace("%20", "_").replace(":", "") + "_" + Path(clip).name
out, tmp = Path(to) / name, Path(to) / f"{name}.{meta['uid']}.tmp"
shutil.rmtree(tmp, ignore_errors=True)
shutil.copytree(clip, tmp)
(tmp / "clip.avi.part").write_text("half")
print("progress 40", flush=True)
if how == "slow":
    time.sleep(60)
if how == "full":
    print("error DRIVE FULL")
    sys.exit(1)
if how == "crash":
    os.kill(os.getpid(), 9)
(tmp / "clip.avi.part").rename(tmp / "clip.avi")
shutil.rmtree(out, ignore_errors=True)
tmp.rename(out)
print("exported", name)
"""


def alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
    except FileNotFoundError:
        return False


def exports(rig, c, data):
    """wcamd's part of exporting a clip: the process it runs, its progress and its failures."""
    name, other, out = data[0].name, data[1].name, rig.work / "usb"
    how, pid = rig.work / "how", lambda: int((rig.work / "pid").read_text())
    mine, its = place(out, data[0]), place(out, data[1])

    def left(folder):
        return list(out.glob(folder.name + "*"))

    def messages(got):
        return [m[0][2] for m in of(got, "msg")]

    def running(got):
        states = of(got, "state")
        return [w[7:] for w in states[-1][0] if w.startswith("export=")][0] if states else None

    def half_way(of_which):
        return c.until(lambda got: running(got) == f"{of_which}:40")

    def export(of_which):
        """Export it and wait for what becomes of it."""
        c.send("export", of_which)
        return c.until(lambda got: any(m.startswith("EXPORT") for m in messages(got)))

    how.write_text("slow")
    c.send("export", name)
    got = half_way(name)
    check(running(got) == f"{name}:40" and alive(pid()), f"progress is told: {running(got)!r}")
    check([p.suffix for p in left(mine)] == [".tmp"], f"nothing that looks whole yet: {left(mine)}")
    c.send("export", other)
    check("AN EXPORT IS RUNNING" in messages(c.read(0.5)), "one at a time")
    c.send("export_stop")
    got = c.read(0.8)
    check("EXPORT STOPPED" in messages(got) and running(got) == "" and not alive(pid()), "stopped")
    check(not left(mine), "and nothing left of it")
    for mode, said in (("full", "EXPORT FAILED: DRIVE FULL"), ("crash", f"EXPORT FAILED: {name}")):
        how.write_text(mode)
        got = export(name)
        check(said in messages(got) and not left(mine), f"{mode}: {messages(got)}")
    how.write_text("ok")
    check(f"EXPORTED {mine.name}" in messages(export(name)) and (mine / "clip.avi").exists(), "exported")
    how.write_text("slow")
    c.send("export", name)
    half_way(name)
    check((mine / "clip.avi").exists(), "the export before stays until the new one is whole")
    c.send("delete", name)
    c.read(0.8)
    check(not alive(pid()) and not data[0].exists() and left(mine) == [mine], "deleted while exported")
    for end, sig in (("killed", signal.SIGKILL), ("stopped", signal.SIGTERM)):
        c.send("export", other)
        half_way(other)
        child = pid()
        rig.stop(sig)
        time.sleep(0.3)
        check(not alive(child), f"the service {end}: the exporter dies with it")
        check(not its.exists(), "and nothing looks whole")
        rig.start()
        c = Client(rig.sock)
    check(not left(its), "a clean stop leaves nothing")
    how.write_text("ok")
    check(f"EXPORTED {its.name}" in messages(export(other)) and left(its) == [its],
          "and again, over what was left")
    return c


def link(rig):
    """Why there is no sound: wcamd on the network, its port's sysfs folder made of plain files."""
    port = rig.work / "port"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("", 0))
        number = s.getsockname()[1]
    args = [rig.build / "wcamd", "--socket", rig.sock, "--data", rig.work / "data", "--port", str(number),
            "--mics", str(MICS), "--threads", "1", "--camera", "sim", "--no-audio", "--link", port]
    if rig.device:
        args += ["--device", rig.device]
    def start():
        rig.daemon = subprocess.Popen(args, env=rig.env, stdout=open(rig.work / "wcamd.log", "a"), stderr=subprocess.STDOUT)
        for _ in range(300):
            if rig.sock.exists() and rig.daemon.poll() is None:
                return Client(rig.sock)
            time.sleep(0.1)
        raise SystemExit("wcamd did not start:\n" + (rig.work / "wcamd.log").read_text())

    c = start()

    def says(want, sending=None):
        def reason(got):
            states = of(got, "state")
            return dict(w.split("=", 1) for w in states[-1][0][1:]).get("link") if states else None

        got, end = [], time.time() + 20
        while (reason(got) != want or len(of(got, "state")) < 3) and time.time() < end:
            if sending:
                sending()
            got += c.read(0.1)
            if reason(got) != want:
                got = []
        check(reason(got) == want, f"the port: {want!r}, got {reason(got)!r}")

    says("missing")
    port.mkdir()
    says("off")                              # no carrier file to read: as sysfs refuses while it is down
    (port / "carrier").write_text("0\n")
    says("down")
    check("alert NO SOUND: NO LINK TO ARRAY, CHECK CABLE [warning]" in rig.keys("until:CHECK CABLE", "show"),
          "and the screen says so")
    (port / "carrier").write_text("1\n")
    (port / "speed").write_text("100\n")
    says("slow:100")
    (port / "speed").write_text("1000\n")
    says("silent")
    (port / "speed").write_text("-1\n")      # not known: no fault in that
    says("silent")

    # packets arrive: the port and the array are not to blame
    packets = (rig.work / "scene.wcr").read_bytes()
    size = len(packets) // 24000             # 0.5 s of packets of 5 samples
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    at = [0]

    def send(cut=0):
        for _ in range(200):
            out.sendto(packets[at[0]:at[0] + size - cut], ("127.0.0.1", number))
            at[0] = (at[0] + size) % len(packets)
            time.sleep(0.0002)

    says("", send)
    # packets the engine rejects: no map, but still not the port's or a silent array's fault. For 2 s:
    # "silent" is said 1 s after the last good one
    states, end = [], time.time() + 20
    while time.time() < end and not (len(states) >= 20 and all("nomap=1" in s and "link=" in s for s in states[-20:])):
        send(cut=2)
        states += [m[0] for m in of(c.read(0.05), "state")]
    check(time.time() < end, f"packets of another kind: {states[-1:]}")
    out.close()
    says("silent")                           # and they stop again
    rig.stop()

    # a recording is played: the port is not looked at
    args[args.index("--port"):args.index("--port") + 2] = ["--file", rig.work / "scene.wcr"]
    (port / "carrier").write_text("0\n")
    c = start()
    got = c.until(lambda got: any("nomap=0" in m[0] for m in of(got, "state")))
    check(all("link=" in m[0] for m in of(got, "state")) and of(got, "state"), "a recording: nothing about a port")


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
    check(len(re.findall(r"^marker .* ~1\.[3-7] m", both, re.M)) == 2, "both about 1.5 m away:\n" + both)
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
    exported = place(work / "usb", clip)
    rig.keys("B1", "until:CAPTURE 3 OF 3", "R1", f"until:EXPORTED {exported.name}", "R4", "until:DELETE 0003?", "R3",
             "until:CAPTURE 2 OF 2", "B3")
    check((exported / "video.mjpeg").read_bytes() == video, "exported")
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
        # services side by side, each with its own data
        others = [work / "protocol", work / "link", work / "power"]
        for other in others:
            (other / "usb").mkdir(parents=True, exist_ok=True)
            (other / "scene.wcr").unlink(missing_ok=True)
            os.link(work / "scene.wcr", other / "scene.wcr")
        rigs = [Rig(args.build.resolve(), w, args.device) for w in (work, *others)]
        try:
            with ThreadPoolExecutor(3) as pool:
                for done in [pool.submit(job, rig) for job, rig in zip((run, later, link, power), rigs)]:
                    done.result()
        finally:
            for rig in rigs:
                rig.stop()
    print(f"{checks} checks, {failed} failed")
    sys.exit(failed != 0)


if __name__ == "__main__":
    main()
