#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The phone page, without a phone: wcamd on the scene with two leaks, wcam-web, and a headless
Chrome at the size of a phone, driven over its DevTools pipe; then a build of wcam-web with address
and undefined behaviour sanitizers under attack. Listens on 127.0.0.1 only; no network is touched
(the hotspot command is a script that writes down what it was asked). Needs what test_e2e.py needs,
Chrome, PIL and libzbar (reads the QR codes).

    python3 app/test_web.py BUILD_DIR [--keep DIR] [--device NAME]
"""
import argparse
import base64
import ctypes
import http.client
import io
import json
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import matplotlib.image
import numpy as np
from PIL import Image

import test_e2e as e2e
from test_e2e import LEAK_A, LEAK_B, ROOT, Client, Rig, check, direction, of, pixel

PORTRAIT, LANDSCAPE = (390, 844), (844, 390)
PICTURE = (150, 44, 980, 551)          # ui.h: x, y, w, h on the camera's screen
HOTSPOT = """#!/bin/sh
echo "$* ssid=$WCAM_SSID password=$WCAM_PASSWORD" >> "$(dirname "$0")/hotspot.log"
exit $(cat "$(dirname "$0")/hotspot.exit" 2>/dev/null || echo 0)
"""


def wait_for(what, seconds=10, every=0.05):
    end = time.time() + seconds
    while True:
        value = what()
        if value or time.time() > end:
            return value
        time.sleep(every)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Web:
    def __init__(self, build, work, sock, data, name="wcam-web"):
        self.port, self.log = free_port(), work / f"{name}.log"
        self.args = [build / name, "--socket", sock, "--data", data, "--listen", f"127.0.0.1:{self.port}"]
        self.process = None
        # a small quarantine of freed blocks, so that memory use says what the server holds
        self.env = dict(os.environ, ASAN_OPTIONS="quarantine_size_mb=16", UBSAN_OPTIONS="print_stacktrace=1")

    def start(self):
        self.process = subprocess.Popen(self.args, env=self.env, stdout=open(self.log, "a"), stderr=subprocess.STDOUT)

    def stop(self, how=signal.SIGTERM):
        if self.process and self.process.poll() is None:
            self.process.send_signal(how)
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def listening(self):
        try:
            socket.create_connection(("127.0.0.1", self.port), 1).close()
            return True
        except OSError:
            return False

    def get(self, path, method="GET", headers=None, source="127.0.0.1", body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10, source_address=(source, 0))
        try:
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def live(self, after=0):
        """One answer of /api/live: (seq, view, jpeg, map)."""
        status, headers, body = self.get(f"/api/live?after={after}")
        assert status == 200, status
        n = struct.unpack("<I", body[:4])[0]
        view = json.loads(body[4:4 + n])
        jpeg = body[4 + n:4 + n + view["jpeg"]]
        return int(headers["X-Seq"]), view, jpeg, body[4 + n + view["jpeg"]:]

    def raw(self, data, source="127.0.0.1", seconds=3, shut=False):
        """Send bytes as they are; what comes back until the end, and whether there was one."""
        s = socket.create_connection(("127.0.0.1", self.port), 2, source_address=(source, 0))
        got, closed = b"", False
        try:
            s.sendall(data)
            if shut:
                s.shutdown(socket.SHUT_WR)
            s.settimeout(seconds)
            while True:
                part = s.recv(65536)
                if not part:
                    closed = True
                    break
                got += part
                if got.startswith(b"HTTP/1.1 200"):
                    break
        except socket.timeout:
            pass
        except OSError:
            closed = True
        s.close()
        return got, closed


class Chrome:
    """Headless Chrome over its DevTools pipe (fds 3 and 4, messages ended by NUL): one tab."""

    def __init__(self, work):
        exe = shutil.which("google-chrome") or shutil.which("chromium")
        if not exe:
            raise SystemExit("no google-chrome or chromium")
        commands, self.to = os.pipe()
        self.answers, events = os.pipe()

        def fds():
            import fcntl
            a, b = fcntl.fcntl(commands, fcntl.F_DUPFD, 10), fcntl.fcntl(events, fcntl.F_DUPFD, 10)
            os.dup2(a, 3)
            os.dup2(b, 4)
            os.close(a)
            os.close(b)

        self.profile = work / "chrome"
        self.process = subprocess.Popen(
            [exe, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.profile}", "--no-first-run",
             "--disable-gpu", "--disable-background-networking", "--disable-component-update", "--hide-scrollbars",
             "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "about:blank"],
            preexec_fn=fds, close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
        os.close(commands)
        os.close(events)
        self.data, self.number, self.session = b"", 0, None
        target = self.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.errors = []
        self.call("Runtime.enable")

    def call(self, method, **params):
        self.number += 1
        message = {"id": self.number, "method": method, "params": params}
        if self.session and not method.startswith(("Target.", "Browser.")):
            message["sessionId"] = self.session
        os.write(self.to, json.dumps(message).encode() + b"\0")
        while True:
            while b"\0" not in self.data:
                part = os.read(self.answers, 1 << 20)
                if not part:
                    raise SystemExit("Chrome went away")
                self.data += part
            line, self.data = self.data.split(b"\0", 1)
            reply = json.loads(line)
            if reply.get("method") == "Runtime.exceptionThrown":
                self.errors.append(reply["params"]["exceptionDetails"])
            if reply.get("id") == self.number:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error']}")
                return reply["result"]

    def js(self, expression):
        r = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"{expression}: {r['exceptionDetails']}")
        return r["result"].get("value")

    def until(self, expression, seconds=10):
        return wait_for(lambda: self.js(expression), seconds)

    def open(self, url):
        self.call("Page.navigate", url=url)
        check(self.until(f"location.href == {json.dumps(url)} && typeof shown != 'undefined'"), f"{url} loads")

    def size(self, width, height):
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=2, mobile=True)
        self.call("Emulation.setTouchEmulationEnabled", enabled=True)

    def box(self, selector):
        return self.js(f"(()=>{{const r=document.querySelector({json.dumps(selector)}).getBoundingClientRect();"
                       "return [r.x,r.y,r.width,r.height]})()")

    def tap(self, selector):
        """A finger in the middle of it, after scrolling it into view."""
        self.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{block:'nearest'}})")
        x, y, w, h = self.box(selector)
        self.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x + w / 2, "y": y + h / 2}])
        self.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])

    def shot(self, path=None):
        png = base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"])
        if path:
            path.write_bytes(png)
        return matplotlib.image.imread(io.BytesIO(png), format="png")[:, :, :3] * 255

    def canvas(self, x, y):
        return np.array(self.js(f"[...document.getElementById('picture').getContext('2d').getImageData({int(x)},{int(y)},1,1).data]"))[:3]

    def close(self):
        if self.process.poll() is None:
            try:
                self.call("Browser.close")
                self.process.wait(5)
            except (RuntimeError, SystemExit, OSError, subprocess.TimeoutExpired):
                pass
        try:
            os.killpg(self.process.pid, signal.SIGKILL)       # its helpers too
        except ProcessLookupError:
            pass
        self.process.wait()


# --- reading QR codes with a decoder that is not ours ---
def zbar_read(grey):
    """What libzbar reads in a picture of grey bytes."""
    z = ctypes.CDLL("libzbar.so.0")
    for name in ("zbar_image_scanner_create", "zbar_image_create", "zbar_image_first_symbol", "zbar_symbol_get_data"):
        getattr(z, name).restype = ctypes.c_void_p
    z.zbar_image_first_symbol.argtypes = z.zbar_symbol_get_data.argtypes = [ctypes.c_void_p]
    z.zbar_symbol_get_data_length.argtypes = [ctypes.c_void_p]
    z.zbar_image_scanner_set_config.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 3
    z.zbar_image_set_format.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    z.zbar_image_set_size.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
    z.zbar_image_set_data.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_void_p]
    z.zbar_scan_image.argtypes = [ctypes.c_void_p] * 2
    scanner, image = ctypes.c_void_p(z.zbar_image_scanner_create()), ctypes.c_void_p(z.zbar_image_create())
    z.zbar_image_scanner_set_config(scanner, 0, 0, 1)
    data = np.ascontiguousarray(grey, np.uint8).tobytes()
    z.zbar_image_set_format(image, int.from_bytes(b"Y800", "little"))
    z.zbar_image_set_size(image, grey.shape[1], grey.shape[0])
    z.zbar_image_set_data(image, data, len(data), None)
    if z.zbar_scan_image(scanner, image) < 1:
        return None
    symbol = z.zbar_image_first_symbol(image)
    return ctypes.string_at(z.zbar_symbol_get_data(symbol), z.zbar_symbol_get_data_length(symbol))


DRIVER = """
#include <cstdio>
#include <iostream>
#include "qr.h"
int main() {
    for (std::string line; std::getline(std::cin, line);) {
        const ui::Qr q = ui::qr_encode(line);
        std::printf("%d ", q.size);
        for (auto d : q.dark) std::putchar('0' + d);
        std::putchar('\\n');
    }
}
"""


def qr_codes(work):
    """The encoder by itself, over every version."""
    (work / "driver.cpp").write_text(DRIVER)
    core = ROOT / "app" / "ui-core"
    subprocess.run(["c++", "-std=c++17", "-O1", "-I", core, core / "qr.cpp", work / "driver.cpp", "-o", work / "qr"], check=True)
    random.seed(1)
    printable = "".join(chr(c) for c in range(32, 127))
    texts = ["".join(random.choice(printable) for _ in range(n)) for n in [*range(1, 107), 14, 15, 26, 27, 42, 62, 84, 106]]
    texts += ["a" * 40, "0" * 106, "WIFI:T:WPA;S:x\\;y;P:\\\\\\:;;"]
    out = subprocess.run([work / "qr"], input="\n".join([*texts, "x" * 107]) + "\n", capture_output=True, text=True,
                         check=True).stdout.split("\n")[:-1]
    wrong, sizes = [], set()
    for text, line in zip(texts, out):
        size, bits = line.split(" ")
        n = int(size)
        sizes.add(n)
        m = np.array([c == "1" for c in bits]).reshape(n, n)
        picture = np.full((n + 8, n + 8), 255, np.uint8)
        picture[4:-4, 4:-4][m] = 0
        if zbar_read(picture.repeat(4, 0).repeat(4, 1)) != text.encode():
            wrong.append(len(text))
    check(not wrong and sizes == {21, 25, 29, 33, 37, 41}, f"QR codes read back, lengths that failed {wrong}, sizes {sizes}")
    check(out[-1] == "0 ", "too long for the versions: no code")


def screen_codes(svg):
    """The codes as the screen draws them, read back from a picture of those rectangles."""
    picture = np.full((800, 1280), 40, np.uint8)
    rects = e2e.ET.parse(svg).getroot().iter("{http://www.w3.org/2000/svg}rect")
    for r in rects:
        if r.get("shape-rendering") == "crispEdges":
            x, y, w, h = (int(r.get(k)) for k in ("x", "y", "width", "height"))
            picture[y:y + h, x:x + w] = 255 if r.get("fill") == "#ffffff" else 0
    return [zbar_read(picture[0:600, at:at + 490]) for at in (150, 640)]


def switch_phone(rig, on):
    rows = ["TD"] * 12
    if on:
        return rig.keys("B5", *rows, "TR", "until:PHONE ACCESS: ON", "wait:0.3", "show", f"shot:{rig.work}/codes.svg", "B3")
    return rig.keys("B5", *rows, "TL", "until:PHONE ACCESS : OFF", "B3")


def marks(chrome):
    return {m["id"]: m for m in chrome.js("shown ? shown.view.markers : []")}


def rings_at_leaks(chrome, what):
    found = list(marks(chrome).values())
    for leak in (LEAK_A, LEAK_B):
        want = np.array(pixel(*direction(leak))) - PICTURE[:2]
        d = min((np.hypot(m["x"] - want[0], m["y"] - want[1]) for m in found), default=999)
        check(d < 30, f"{what}: a ring within 30 of the leak at {want.round()}, nearest {d:.0f}")


def targets_fit(chrome, width, height, what):
    check(chrome.js("document.documentElement.scrollWidth") <= width, f"{what}: nothing wider than the phone")
    for key in ("#to-live", "#capture", "#to-captures"):
        x, y, w, h = chrome.box(key)
        check(w >= 60 and h >= 60 and x >= 0 and y >= 0 and x + w <= width + 0.5 and y + h <= height + 0.5,
              f"{what}: {key} is large and on the screen: {x:.0f} {y:.0f} {w:.0f} x {h:.0f}")
        # a key grows with its word: what goes wrong is a word that touches the key's edge
        word = chrome.js(f"(()=>{{const r=document.createRange();r.selectNodeContents(document.querySelector('{key}'));"
                         "return r.getBoundingClientRect().width})()")
        check((w - word) / 2 >= 7, f"{what}: {key} has room around its word: {word:.0f} in {w:.0f}")
    x, y, w, h = chrome.box("#picture")
    check(x >= 0 and y >= 0 and x + w <= width + 0.5 and y + h <= height + 0.5 and w >= 0.6 * width,
          f"{what}: the whole picture: {x:.0f} {y:.0f} {w:.0f} x {h:.0f}")


def phone(rig, web, chrome, shots):
    data = rig.work / "data"
    hotlog = rig.work / "hotspot.log"
    asked = lambda: hotlog.read_text().split("\n")[:-1] if hotlog.exists() else []

    # --- off until switched on at SETUP
    check(wait_for(lambda: asked()[:1] == ["off ssid= password="]), f"at start the hotspot is switched off: {asked()}")
    time.sleep(0.7)
    check(not web.listening(), "wcam-web does not listen while phone access is off")
    screen = switch_phone(rig, True)
    pairs = e2e.pairs(data / "phone")
    ssid, password = pairs["ssid"], pairs["password"]
    check(len(password) == 19 and len(set(password)) > 8 and ssid.startswith("wcam-"), f"a long password: {ssid} {password}")
    check((data / "phone").stat().st_mode & 0o077 == 0, "readable by its owner alone")
    check(asked()[-1] == f"on ssid={ssid} password={password}", f"the hotspot command: {asked()}")
    url = f"http://127.0.0.1:{web.port}/"
    check(f"code text {password}" in screen and f"code text {url}" in screen, "the screen says both:\n" + screen)
    join, page = screen_codes(rig.work / "codes.svg")
    check(join == f"WIFI:T:WPA;S:{ssid};P:{password};;".encode(), f"the first code joins: {join}")
    check(page == url.encode(), f"the second code opens the page: {page}")
    check(wait_for(web.listening), "and now it listens")

    # --- the live view on a phone
    chrome.size(*PORTRAIT)
    chrome.open(url)
    check(chrome.until("!!shown && shown.view.markers.length == 2 && !!shown.camera && !!shown.map", 15), "the page shows it")
    check(chrome.js("document.getElementById('lost').hidden"), "no complaint")
    text = chrome.js("document.body.innerText")
    check(all(w in text for w in ("LIVE", "BAND FULL", "FOCUS AUTO", "RANGE 10 dB", "levels dB (rel.)")), f"words: {text!r}")
    listed = chrome.js("[...document.querySelectorAll('#sources li')].map(e => e.innerText.replace(/\\s+/g, ' '))")
    check(len(listed) == 2 and all(" dB" in x for x in listed), f"the sources: {listed}")
    rings_at_leaks(chrome, "portrait")
    targets_fit(chrome, *PORTRAIT, "portrait")
    chrome.shot(shots / "portrait.png")

    # --- frozen: the page against the screen's own drawing, the same map and camera picture
    rig.keys("T1", "until:status FROZEN")
    rig.keys("until:marker 2", "wait:0.5", f"shot:{rig.work}/frozen.svg")
    check(chrome.until("shown && shown.view.status[0].text == 'FROZEN' && shown.view.markers.length == 2"), "frozen")
    time.sleep(0.5)
    _, view, jpeg, map_png = web.live()
    svg = e2e.ET.parse(rig.work / "frozen.svg").getroot()
    images = {}
    for im in svg.iter("{http://www.w3.org/2000/svg}image"):
        head, body = im.get("{http://www.w3.org/1999/xlink}href").split(",", 1)
        images[head.split("/")[1].split(";")[0]] = base64.b64decode(body)
    check(map_png == images["png"], "the map's colours are the screen's, byte for byte")
    check(jpeg == images["jpeg"], "and the camera picture under it")
    circles = sorted((float(c.get("cx")) - PICTURE[0], float(c.get("cy")) - PICTURE[1])
                     for c in svg.iter("{http://www.w3.org/2000/svg}circle"))
    rings = sorted((m["x"], m["y"]) for m in view["markers"])
    check(len(circles) == 2 and np.allclose(circles, rings, atol=0.01), f"rings where the screen has them: {rings} {circles}")
    # what the canvas shows: the camera's grey with the map over it, ui-core's colour where it is hot
    over = matplotlib.image.imread(io.BytesIO(map_png), format="png")
    grey = np.array(Image.open(io.BytesIO(jpeg)).convert("RGB").resize((980, 551)), float)
    solid = np.where(over[:, :, 3] > 0.6)
    check(solid[0].size > 4, "the map has a hot spot")
    best = max(zip(*solid), key=lambda p: over[p][0] - over[p][2])             # the reddest
    at = (best[1] * 4 + 2, best[0] * 4 + 2)
    want = over[best][:3] * 255 * over[best][3] + grey[at[1], at[0]] * (1 - over[best][3])
    got = chrome.canvas(*at)
    check(np.abs(got - want).max() < 30 and got[0] - got[2] > 40, f"hot spot on the canvas {got}, want {want.round()}")
    ua = np.array(pixel(*direction(LEAK_A))) - PICTURE[:2]
    check(np.hypot(at[0] - ua[0], at[1] - ua[1]) < 30, f"the hot spot {at} is at the loud leak {ua.round()}")
    plain = chrome.canvas(900, 40)
    check(np.ptp(plain) < 8, f"and no colour where there is no sound: {plain}")
    # on the glass, not only in the canvas
    x, y, w, h = chrome.box("#picture")
    shot = chrome.shot()
    spot = shot[int((y + at[1] * w / 980) * 2), int((x + at[0] * w / 980) * 2)]
    check(spot[0] - spot[2] > 40, f"the hot spot is on the screen of the phone: {spot}")
    rig.keys("T1", "until:status LIVE")

    # --- turned on its side
    chrome.size(*LANDSCAPE)
    check(chrome.until("!!shown && shown.view.markers.length == 2 && shown.view.status[0].text == 'LIVE'"), "landscape")
    time.sleep(0.4)
    targets_fit(chrome, *LANDSCAPE, "landscape")
    check(chrome.box("#sources li")[1] < LANDSCAPE[1] - 30, "landscape: the sources are in sight")
    rings_at_leaks(chrome, "landscape")
    chrome.shot(shots / "landscape.png")
    for small in ((360, 640), (320, 568)):
        chrome.size(*small)
        time.sleep(0.4)
        targets_fit(chrome, *small, f"{small[0]} wide")
        chrome.shot(shots / f"small-{small[0]}.png")
    chrome.size(*PORTRAIT)

    # --- a capture from the page, its report picture, a download
    chrome.tap("#capture")
    capture = data / "captures" / "0001"
    check(wait_for((capture / "meta").exists), "CAPTURE takes a picture")
    check(chrome.until("document.getElementById('alerts').innerText.includes('SAVED 0001')"), "and says so")
    # no screen runs here to draw the report picture: a stand-in, plain green
    report = io.BytesIO()
    Image.new("RGB", (1280, 800), (10, 200, 30)).save(report, "JPEG")
    screen = Client(rig.sock)
    screen.send("annotate", "0001", "", blob=report.getvalue())
    screen.send("note", "0002", "none such")
    check(wait_for((capture / "report.jpg").exists), "stored")
    chrome.tap("#to-captures")
    check(chrome.until("!!document.querySelector('#list img') && document.querySelector('#list img').naturalWidth == 1280"),
          "the list shows its report picture")
    chrome.shot(shots / "captures.png")
    chrome.tap("#list a")
    check(chrome.until("!!document.querySelector('#one img') && document.querySelector('#one img').naturalWidth == 1280"),
          "one capture, large")
    x, y, w, h = chrome.box("#one img")
    spot = chrome.shot(shots / "one.png")[int((y + h / 2) * 2), int((x + w / 2) * 2)]
    check(spot[1] > 150 and spot[0] < 80, f"the report picture is what is shown: {spot}")
    downloads = rig.work / "downloads"
    downloads.mkdir(exist_ok=True)
    chrome.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
    for name in ("report.jpg", "picture.jpg", "map.bin"):
        link = f'#one a[href="file/0001/{name}"]'
        chrome.tap(link)
        got = downloads / f"wcam-0001-{name}"
        check(wait_for(lambda: got.exists() and got.read_bytes() == (capture / name).read_bytes()),
              f"the downloaded {name} is the file, byte for byte")
    listed = chrome.js("[...document.querySelectorAll('#one a.get')].map(a => a.getAttribute('href'))")
    check(sorted(listed) == sorted(f"file/0001/{p.name}" for p in capture.iterdir()), f"every file is offered: {listed}")

    # --- a clip: the raw files
    screen.send("rec", 1)
    time.sleep(1.5)
    screen.send("rec", 0)
    clip = data / "captures" / "0002"
    check(wait_for(lambda: (clip / "meta").exists() and "seconds" in e2e.pairs(clip / "meta")), "a clip")
    screen.send("note", "0002", 'a "quoted" <b>note</b> \\ ü')
    chrome.js("location.hash = '#captures'")
    check(chrome.until("document.querySelector('#list').innerText.includes('a \"quoted\" <b>note</b> \\\\ ü')"),
          "a note is shown as written, newest first")
    check(chrome.js("document.querySelector('#list a').getAttribute('href')") == "#c/0002", "newest first")
    status, _, got = web.get("/file/0002/video.mjpeg")
    check(status == 200 and got == (clip / "video.mjpeg").read_bytes(), "a clip's video")
    chrome.js("location.hash = ''")
    check(chrome.until("!!shown && shown.view.markers.length == 2"), "back to live")

    # --- the camera goes and comes back
    rig.stop(signal.SIGKILL)
    check(chrome.until("!!shown && shown.view.alerts.some(a => a.text == 'NO SERVICE')"), "wcamd killed: NO SERVICE")
    check(chrome.js("shown.view.blank == 'NO PICTURE' && !shown.camera && !shown.map && !shown.view.markers.length"),
          "and nothing that would read as live")
    check(chrome.until("document.getElementById('capture').disabled"), "no capture without it")
    rig.start(*rig.more)
    check(chrome.until("!document.getElementById('lost').hidden", 15), "it is off after a restart: the page says it has nothing")
    check(wait_for(lambda: not web.listening()), "wcam-web has stopped listening")
    chrome.shot(shots / "lost.png")
    switch_phone(rig, True)
    check(chrome.until("document.getElementById('lost').hidden && !!shown && shown.view.markers.length == 2", 15),
          "switched on again: the page recovers by itself")
    web.stop(signal.SIGKILL)
    check(chrome.until("!document.getElementById('lost').hidden", 8), "wcam-web killed: the page says so")
    check(chrome.js("!document.getElementById('sources').children.length && document.getElementById('capture').disabled"),
          "and keeps nothing")
    web.start()
    check(chrome.until("document.getElementById('lost').hidden && !!shown", 15), "and finds it again")
    check(not chrome.errors, f"no errors in the page: {chrome.errors[:2]}")
    chrome.call("Page.navigate", url="about:blank")

    # --- switched off, and a command that fails
    switch_phone(rig, False)
    check(wait_for(lambda: not web.listening()) and asked()[-1] == "off ssid= password=", f"off: {asked()[-1:]}")
    (rig.work / "hotspot.exit").write_text("1")
    c = Client(rig.sock)
    c.read(0.2)
    c.send("set", "phone", "on")
    got = c.until(lambda got: any(m[0][:2] == ["set", "phone"] and m[0][2] == "off" for m in got))
    check("PHONE ACCESS FAILED" in [m[0][2] for m in of(got, "msg")] and ["set", "phone", "off"] in [m[0] for m in got],
          f"a failing command: said, and off again: {[m[0] for m in got if m[0][0] in ('set', 'msg', 'phone')]}")
    check(not web.listening(), "and nothing listens")
    (rig.work / "hotspot.exit").write_text("0")
    check(e2e.pairs(data / "phone") == pairs, "the password is kept")


class Service:
    """A stand-in for wcamd that says exactly when each camera picture was and how late the map is."""

    def __init__(self, path):
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(str(path))
        self.listener.listen(2)
        self.listener.settimeout(0.1)
        self.lag, self.sending, self.sent, self.done = 0.3, True, -1, False
        self.thread = threading.Thread(target=self.run, daemon=True)    # not to hang a failing test
        self.thread.start()

    def run(self):
        clients, n, due = [], 0, time.monotonic()
        while not self.done:
            try:
                c = self.listener.accept()[0]
                c.settimeout(1)
                c.sendall(b"hello 1\nset phone on\n")
                clients.append(c)
            except socket.timeout:
                pass
            if time.monotonic() < due:
                continue
            due += 0.1
            now = time.monotonic()
            out = b"state frozen=0 rec=-1 audio=0 disk=50000 camera=1 nomap=0 lost=0 bad=0\n"
            if self.sending:
                jpeg = io.BytesIO()
                Image.new("L", (320, 180), 12 + 12 * (n % 20)).save(jpeg, "JPEG", quality=95)
                floats = np.zeros(2 * 9 * 9, np.float32).tobytes()
                out += b"frame %.4f +%d\n" % (now, jpeg.tell()) + jpeg.getvalue()
                out += b"map %d %.4f 0 9 9 0.7 0.6 1e-9 +%d\n" % (n, now - self.lag - 0.02, len(floats)) + floats
                self.sent, n = n, n + 1
            for c in clients[:]:
                try:
                    c.sendall(out)
                except OSError:
                    clients.remove(c)
        for c in clients:
            c.close()
        self.listener.close()

    def stop(self):
        self.done = True
        self.thread.join()


def time_match(build, work, chrome):
    """The page shows with a map the camera picture of the map's own time, as the screen does."""
    service = Service(work / "fake")
    web = Web(build, work, work / "fake", work / "data", "wcam-web")
    try:
        web.start()
        check(wait_for(web.listening), "the stand-in's phone access")
        chrome.size(*PORTRAIT)
        chrome.open(f"http://127.0.0.1:{web.port}/")
        for lag, behind in ((0.3, 3), (0.0, 0)):
            service.lag, service.sending = lag, True
            time.sleep(3)
            service.sending = False
            time.sleep(0.6)
            grey = int(chrome.canvas(490, 275)[1])
            shown = round((grey - 12) / 12) % 20
            got = (service.sent - shown) % 20
            check(got == behind, f"map {lag} s late: the page shows the picture {got} back, want {behind}")
    finally:
        chrome.call("Page.navigate", url="about:blank")
        web.stop()
        service.stop()


class Screen:
    """The camera's own screen as a client of wcamd: how long it ever waits for a picture or a map."""

    def __init__(self, path):
        self.client, self.done, self.at = Client(path, "maps", "frames"), False, {"frame": [], "map": []}
        self.thread = threading.Thread(target=self.run, daemon=True)    # not to hang a failing test
        self.thread.start()

    def run(self):
        while not self.done:
            for words, _ in self.client.read(0):
                if words[0] in self.at:
                    self.at[words[0]].append(time.monotonic())

    def stop(self):
        self.done = True
        self.thread.join()
        return {k: (len(v), max(np.diff(v), default=99)) for k, v in self.at.items()}


def rss_mb(pid):
    return int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * os.sysconf("SC_PAGESIZE") / 1e6


def attack(rig, web):
    data = rig.work / "data"
    switch_phone(rig, True)
    check(wait_for(web.listening, 15), "the sanitized build listens")
    here = f"127.0.0.1:{web.port}"
    origin = {"Origin": f"http://{here}"}
    secret = e2e.pairs(data / "phone")["password"].encode()
    c = Client(rig.sock)
    c.send("capture", 0)
    check(c.until(lambda got: of(got, "saved")), "a capture to fetch")
    capture = sorted((data / "captures").iterdir())[0]
    big = capture / "raw.wcr"
    with open(big, "wb") as f:
        f.truncate(200 * 1000 * 1000)
    (capture / "audio.pcm").symlink_to(data / "phone")
    name = capture.name

    # --- who may ask
    for headers, want, what in (({"Host": "evil.example"}, 421, "another name (rebinding)"),
                                ({"Host": f"localhost:{web.port}"}, 421, "another name of this address"),
                                ({"Origin": "http://evil.example"}, 403, "another page"),
                                ({"Origin": "null"}, 403, "a page without an origin"),
                                (origin, 200, "our own page")):
        status = web.get("/api/items", headers=headers)[0]
        check(status == want, f"{what}: {status}")
    check(web.raw(b"GET / HTTP/1.1\r\n\r\n")[0].startswith(b"HTTP/1.1 421"), "no Host")
    check(web.raw(f"GET / HTTP/1.1\r\nHost: {here}\r\nHost: x\r\n\r\n".encode())[0].startswith(b"HTTP/1.1 400"), "two Hosts")
    before = sorted((data / "captures").iterdir())
    for headers, want in (({}, 403), ({"Origin": "http://evil.example"}, 403)):
        status = web.get("/api/capture", "POST", headers)[0]
        check(status == want, f"a capture asked from elsewhere {headers}: {status}")
    check(web.get("/api/capture", "POST", origin, body=b"x" * 10)[0] == 413, "no bodies")
    check(web.raw(f"POST /api/capture HTTP/1.1\r\nHost: {here}\r\nOrigin: http://{here}\r\n"
                  "Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n".encode())[0].startswith(b"HTTP/1.1 413"), "nor chunks")
    check(web.get("/api/capture", headers=origin)[0] == 404, "a capture is not taken by looking")
    for method in ("PUT", "DELETE", "HEAD", "OPTIONS"):
        check(web.get(f"/file/{name}/meta", method, origin)[0] == 405, f"no {method}")
    time.sleep(0.5)
    check(sorted((data / "captures").iterdir()) == before, "none of that took or removed a capture")
    answers = [web.get("/api/capture", "POST", origin)[0] for _ in range(10)]
    check(answers == [202] + [429] * 9, f"one capture a second: {answers}")

    # --- only the captures' files, by their names
    status, headers, body = web.get(f"/file/{name}/meta")
    check(status == 200 and body == (capture / "meta").read_bytes(), "a file")
    bad = ["/file/../phone", f"/file/{name}/../../phone", f"/file/{name}/..%2f..%2fphone", "/file/%2e%2e/phone",
           f"/file/{name}/%6deta", f"/file/{name}/meta/..", f"/file/{name}/meta%00", f"/file/{name}//meta",
           f"/file/{name}/audio.pcm", f"/file/{name}/meta?x", "/file/1/meta", "/file/00000000000001/meta", "/file//meta",
           "/file/9999/meta", "/phone", "/../phone", "//etc/passwd", "/wcam-web.cpp", "/api/live", "/api/live?x", "*"]
    leaked = []
    for path in bad:
        got = web.raw(f"GET {path} HTTP/1.1\r\nHost: {here}\r\nConnection: close\r\n\r\n".encode())[0]
        if not got.startswith(b"HTTP/1.1 404") or secret in got:
            leaked.append((path, got[:60]))
    check(not leaked, f"not served: {leaked}")

    # --- garbage and size
    random.seed(2)
    valid = f"GET /api/items HTTP/1.1\r\nHost: {here}\r\nConnection: close\r\n\r\n".encode()
    for i in range(400):
        junk = bytearray(os.urandom(random.randrange(1, 300)) if i % 2 else valid)
        for _ in range(random.randrange(1, 6)):
            at = random.randrange(len(junk))
            junk[at:at + random.randrange(3)] = bytes([random.randrange(256)]) * random.randrange(3)
        web.raw(bytes(junk) + (b"\r\n\r\n" if i % 3 else b""), seconds=1, shut=True)
    for junk in (b"\r\n\r\n", b" \r\n\r\n", b"GET  HTTP/1.1\r\n\r\n", b"GET / HTTP/1.1\r\n:\r\n\r\n",
                 b"GET / HTTP/1.1\r\nHost:\r\n\r\n", b"GET /api/live?after=" + b"9" * 500 + b" HTTP/1.1\r\n\r\n"):
        web.raw(junk, seconds=1, shut=True)
    got, closed = web.raw(f"GET / HTTP/1.1\r\nHost: {here}\r\nX: {'a' * 20000}\r\n\r\n".encode())
    check(closed and not got.startswith(b"HTTP/1.1 200"), f"an oversized header: {got[:40]}")
    got, closed = web.raw(b"x" * 9000)
    check(got.startswith(b"HTTP/1.1 431") and closed, f"a line without an end: {got[:40]}")
    got, closed = web.raw(b"GET / HT", shut=True)
    check(closed and not got, "half a request, then no more")
    got = web.raw(valid.replace(b"Connection: close\r\n", b"") + valid, seconds=3)[0]
    check(got.startswith(b"HTTP/1.1 200"), "two requests in one")
    check(web.get("/api/live?after=0")[0] == 200, "still serving")

    # --- slow, idle, deaf and many; the screen meanwhile
    screen = Screen(rig.sock)
    time.sleep(1.5)
    began = time.monotonic()

    def connect(source, data=b"", buffer=None):
        s = socket.socket()
        if buffer:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, buffer)
        s.bind((source, 0))
        s.connect(("127.0.0.1", web.port))
        s.sendall(data)
        return s

    def closed(s):
        s.setblocking(False)
        try:
            while True:
                if not s.recv(1 << 20):
                    return True
        except BlockingIOError:
            return False
        except OSError:
            return True

    before = rss_mb(web.process.pid)
    ask = lambda path: f"GET {path} HTTP/1.1\r\nHost: {here}\r\n\r\n".encode()
    deaf = [connect("127.0.0.3", ask(f"/file/{name}/raw.wcr"), 4096) for _ in range(6)]
    deaf += [connect("127.0.0.4", ask("/api/live?after=0") * 20, 4096) for _ in range(6)]
    slow = connect("127.0.0.5", b"GET / HTTP/1.1\r\n")
    idle = connect("127.0.0.5")
    time.sleep(0.3)
    many = [connect("127.0.0.2") for _ in range(100)]
    time.sleep(0.5)
    open_ = sum(not closed(s) for s in many)
    check(open_ == 12, f"a hundred connections from one address: {open_} are kept")
    waits = []
    for _ in range(10):
        t = time.monotonic()
        check(web.get("/api/live?after=0")[0] == 200, "another phone is served")
        waits.append(time.monotonic() - t)
    check(max(waits) < 0.5, f"and at once: {max(waits):.2f} s")
    grew = rss_mb(web.process.pid) - before
    check(grew < 100, f"six downloads of 200 MB nobody reads: {grew:.0f} MB more")
    more = [connect(f"127.0.0.{6 + i // 12}") for i in range(30)]
    time.sleep(0.5)
    kept = sum(not closed(s) for s in deaf + [slow, idle] + many + more)
    check(kept == 48, f"48 connections in all: {kept}")
    for s in many + more:
        s.close()
    while time.monotonic() - began < 9:
        try:
            slow.sendall(b"X")                  # a byte now and then does not buy more time
        except OSError:
            break
        time.sleep(1)
    time.sleep(max(0, began + 11.5 - time.monotonic()))
    check(closed(slow) and closed(idle), "a request is to be whole in 10 s")
    gone = lambda: not any(e.endswith(("raw.wcr",)) for e in (os.readlink(f) for f in Path(f"/proc/{web.process.pid}/fd").iterdir()
                                                              if f.is_symlink()))
    check(not gone(), "the deaf downloads are still open")
    check(wait_for(gone, 25, 0.5), "and are given up after 20 s without a byte taken")
    gaps = screen.stop()
    check(gaps["frame"][0] > 100 and gaps["frame"][1] < 0.5 and gaps["map"][0] > 50 and gaps["map"][1] < 1,
          f"the camera's screen waited for none of it: (count, longest gap) {gaps}")
    for s in deaf + [slow, idle]:
        s.close()

    # --- wcamd restarted under it
    rig.stop(signal.SIGKILL)
    check(wait_for(lambda: any(a["text"] == "NO SERVICE" for a in web.live()[1]["alerts"])), "wcamd gone: said")
    check(web.get("/api/capture", "POST", origin)[0] == 503, "no capture then")
    check(web.get(f"/file/{name}/meta")[0] == 200, "the files are still there")
    rig.start(*rig.more)
    check(wait_for(lambda: not web.listening()), "off again with the new wcamd")
    switch_phone(rig, True)
    check(wait_for(web.listening), "and on")
    check(wait_for(lambda: web.live()[1]["jpeg"]), "with pictures")
    web.stop()
    log = web.log.read_text()
    check(web.process.returncode == 0 and "Sanitizer" not in log and "runtime error" not in log,
          f"the sanitizers are content (exit {web.process.returncode}):\n{log[-3000:]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--keep", type=Path, help="work there and leave the files and screenshots")
    ap.add_argument("--device", help="Vulkan device for wcamd, as wcam's --device")
    args = ap.parse_args()
    build = args.build.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        work = (args.keep or Path(tmp)).resolve()
        hostile = work / "hostile"
        for d in (work, hostile):
            shutil.rmtree(d / "data", ignore_errors=True)
            d.mkdir(parents=True, exist_ok=True)
            (d / "usb").mkdir(exist_ok=True)
            for f in ("hotspot.log", "hotspot.exit", "sock", "fake", "scene.wcr"):
                (d / f).unlink(missing_ok=True)
        qr_codes(work)
        leaks = [a for k in (LEAK_A, LEAK_B) for a in ("--source", "noise,%g,%g,1.5,%g,%g,%g" % k)]
        subprocess.run([sys.executable, ROOT / "host" / "sim.py", work / "scene.wcr", "--mics", str(e2e.MICS), *leaks],
                       check=True, stdout=subprocess.DEVNULL,
                       env=dict(os.environ, OMP_NUM_THREADS=e2e.THREADS, OPENBLAS_NUM_THREADS=e2e.THREADS))
        os.link(work / "scene.wcr", hostile / "scene.wcr")
        rigs, webs = [], []
        for d, name in ((work, "wcam-web"), (hostile, "wcam-web-asan")):
            (d / "hotspot").write_text(HOTSPOT)
            (d / "hotspot").chmod(0o755)
            rig = Rig(build, d, args.device)
            web = Web(build, d, rig.sock, d / "data", name)
            rig.more = ["--no-audio", "--hotspot", str(d / "hotspot"), "--page", f"http://127.0.0.1:{web.port}/"]
            rigs.append(rig)
            webs.append(web)
        chrome = None
        try:
            chrome = Chrome(work)
            for rig, web in zip(rigs, webs):
                web.start()                    # before wcamd: it waits
                rig.start(*rig.more)
                if rig is rigs[0]:
                    phone(rig, web, chrome, work)
                    web.stop()
                    rig.stop()
                    check(web.process.returncode == 0, f"wcam-web ends cleanly: {web.process.returncode}")
                    time_match(build, work, chrome)
                else:
                    attack(rig, web)                # leaves phone access on
                    rig.stop()
                    last = (rig.work / "hotspot.log").read_text().split("\n")[-2]
                    check(last == "off ssid= password=", f"wcamd ends: the hotspot is switched off: {last}")
        finally:
            if chrome:
                chrome.close()
            for x in (*webs, *rigs):
                x.stop()
            for web in webs:                        # why it died, should the test have thrown
                log = web.log.read_text() if web.log.exists() else ""
                if "Sanitizer" in log or "runtime error" in log:
                    print(log[-3000:], file=sys.stderr)
    print(f"{e2e.checks} checks, {e2e.failed} failed")
    sys.exit(e2e.failed != 0)


if __name__ == "__main__":
    main()
