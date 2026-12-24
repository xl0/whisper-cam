// SPDX-License-Identifier: MIT
// A clip as an ordinary video: AVI with MJPEG and, if the clip has sound, 16 bit PCM. Each frame is
// draw_still() of its moment.
#pragma once
#include <functional>
#include <string>

constexpr int VIDEO_FPS = 10;          // as often as the maps come
constexpr int VIDEO_WIDTH = 1280;

// Writes `file`, whole or not at all (`file`.part until then). `progress`: 0..1. Throws with a
// message for the user. Needs a QGuiApplication.
void write_video(const std::string& clip_dir, const std::string& file, const std::function<void(double)>& progress);

// The exporter wcamd runs: the clip's files and clip.avi into a folder under `to` (store.h
// export_place), which appears whole or not at all. Prints "progress PERCENT", then "exported NAME",
// or "error WHY"; returns the exit status.
int export_clip(const std::string& clip_dir, const std::string& to);
