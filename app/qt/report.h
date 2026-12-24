// SPDX-License-Identifier: MIT
// A capture as a picture: the camera's picture with the map and the sources drawn in, as the screen
// shows them, and lines of what was set, under it. For reports and for the frames of an exported clip.
#pragma once
#include <QImage>
#include <string>
#include "ui.h"

QImage decode_jpeg(const std::string& jpeg);                    // null if it is none
std::string encode_jpeg(const QImage& image, int quality);      // of an RGB32 image; empty on failure
// `width` px wide, the camera's picture stretched to the screen's shape. Null `camera`: none.
// Needs a QGuiApplication; may run on any thread.
QImage draw_still(const ui::Still& s, const QImage& camera, int width);
// The report picture: JPEG at the camera's width, at least 1280; empty if it cannot be made.
std::string draw_report(const ui::Still& s);
