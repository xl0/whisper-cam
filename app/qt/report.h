// SPDX-License-Identifier: MIT
// The report picture of a capture: the camera picture with the map and the sources drawn in, as the
// screen shows them, and lines of what was set, under it. For reports, without our software.
#pragma once
#include <string>
#include "ui.h"

// JPEG; empty if it cannot be made. Needs a QGuiApplication; may run on any thread.
std::string draw_report(const ui::Still& s);
