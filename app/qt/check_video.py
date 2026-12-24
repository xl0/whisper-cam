#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The videos app/qt/test had wcam-ui export, read by programs that are not ours: ffprobe and ffmpeg,
GStreamer's discoverer (its own AVI reader).

    check_video.py DIR      DIR: the test's video/, its usb/ with the exports of clips 0009 and 0010

Needs numpy, ffmpeg, gst-discoverer-1.0."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

checks = failed = 0


def check(ok, what):
    global checks, failed
    checks += 1
    if not ok:
        failed += 1
        print("FAILED:", what)


def run(*command):
    r = subprocess.run(command, capture_output=True, timeout=60)
    check(r.returncode == 0 and (command[0] != "ffmpeg" or not r.stderr),
          f"{command[0]} {command[-1]}: {r.stderr.decode(errors='replace')[-300:]}")
    return r.stdout


def read(avi):
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", avi) or "{}")
    streams = {s["codec_type"]: s for s in info.get("streams", [])}
    v = streams.get("video", {})
    w, h = v.get("width", 0), v.get("height", 0)
    check(v.get("codec_name") == "mjpeg" and v.get("r_frame_rate") == "10/1" and v.get("nb_frames") == "40",
          f"{avi}: 40 frames of MJPEG at 10 a second: {v.get('codec_name')} {v.get('r_frame_rate')} {v.get('nb_frames')}")
    check(w == 1280 and 720 < h < 900 and h % 2 == 0, f"{avi}: {w} x {h}")
    raw = run("ffmpeg", "-v", "error", "-xerror", "-i", avi, "-map", "0:v", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(int)
    check(len(frames) == 40, f"{avi}: {len(frames)} frames decoded")
    found = run("gst-discoverer-1.0", avi).decode()
    check("Audio Video Interleave" in found and "JPEG" in found and "0:00:04.000000000" in found,
          f"{avi}: GStreamer finds\n{found}")
    check(("16-bit PCM" in found) == ("audio" in streams), f"{avi}: GStreamer and the sound\n{found}")
    return streams, frames


def pixel(ux, uy):
    """Where a direction is in the video (app/ui-core/ui.cpp: project), its picture 1280 px wide."""
    f = 490 / np.tan(np.radians(105) / 2)
    uz = np.sqrt(1 - ux * ux - uy * uy)
    k = 1280 / 980
    return int((490 + f * ux / uz) * k), int((275.5 - f * uy / uz) * k)


def red(frame, ux, uy):
    x, y = pixel(ux, uy)
    p = frame[y - 40:y + 40, x - 40:x + 40]
    return int(((p[..., 0] > 150) & (p[..., 1] < 120) & (p[..., 2] < 120)).sum())


def ring(frame, ux, uy, radius):
    """White at the bottom of a ring of `radius` screen pixels."""
    x, y = pixel(ux, uy)
    y += round(radius * 1280 / 980)
    return (frame[y - 3:y + 4, x].min(axis=1) > 200).any()


def main():
    work = Path(sys.argv[1])
    first, second = (-0.33, 0.12), (0.27, -0.08)

    def exported(number):             # the newest of that number: other folders there are not ours
        return str(max((work / "usb").glob(f"*_{number}*/clip.avi"), key=lambda p: p.stat().st_mtime))

    streams, frames = read(exported("0009"))
    for k, grey, here, there, radius in ((5, 40, first, second, 28), (15, 80, first, second, 28),
                                         (25, 120, second, first, 28), (39, 160, second, first, 28)):
        got = frames[k][300, 100]
        check(np.abs(got - grey).max() < 6, f"frame {k}: the picture of its second, {got}")
        check(red(frames[k], *here) > 100 and red(frames[k], *there) == 0, f"frame {k}: the map of its moment")
        check(ring(frames[k], *here, radius) and not ring(frames[k], *there, radius), f"frame {k}: the ring of its moment")
    caption = frames[:, 720:]
    check((caption[5] > 200).sum() > 1000, "lines under the picture")
    check((caption[5] != caption[6]).sum() > 20, "their time runs")

    a = streams.get("audio", {})
    check(a.get("codec_name") == "pcm_s16le" and a.get("sample_rate") == "48000" and a.get("channels") == 1,
          f"16 bit sound at 48 kHz: {a.get('codec_name')} {a.get('sample_rate')} {a.get('channels')}")
    pcm = np.frombuffer(run("ffmpeg", "-v", "error", "-xerror", "-i", exported("0009"),
                            "-map", "0:a", "-f", "s16le", "-"), np.int16)
    want = (np.arange(4 * 48000) % 200 * 100 - 10000).astype(np.int16)
    for a, b in ((0, 0.5), (1.5, 2.5), (3.5, 4)):
        want[int(a * 48000):int(b * 48000)] = 0
    check(pcm.size == want.size and np.array_equal(pcm, want),
          f"every sample where it was heard: {pcm.size}, {int((pcm[:want.size] != want[:pcm.size]).sum())} differ")

    streams, frames = read(exported("0010"))
    check("audio" not in streams, "a clip without sound has no sound track")
    check(red(frames[5], *first) > 100 and not ring(frames[5], *first, 28) and not ring(frames[5], *first, 17),
          "a clip from before: the map, no rings")

    print(f"{checks} checks, {failed} failed")
    sys.exit(failed != 0)


if __name__ == "__main__":
    main()
