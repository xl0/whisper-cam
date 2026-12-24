// SPDX-License-Identifier: MIT
// What the screen would show, as an SVG: the same description and layout as the Qt view will use.
#pragma once
#include <string>
#include "ui.h"

std::string render(const ui::Screen& s, const ui::Model& m);
// The screen's map (ui::map_image) at a quarter of the picture's size, as PNG; empty: it shows none.
std::string map_png(const ui::Screen& s, const ui::Model& m);
