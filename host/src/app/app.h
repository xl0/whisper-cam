// SPDX-License-Identifier: MIT
// Command line shared by the engine's clients.
#pragma once
#include <map>
#include <string>
#include "engine.h"

struct Options {
    Config      config;
    std::string command, out, dest = "127.0.0.1:5000", screenshot, camera;
    double      seconds = 0, speed = 1, loss = 0, hfov = 70;
    int         count = 1, maps = 25;
    bool        functional = false, wait = false;
};

void write_outputs(const std::string& prefix, const Result& r, const Status& s);
int  view(const Options& o);                     // view.cpp
