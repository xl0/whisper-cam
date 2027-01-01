// SPDX-License-Identifier: MIT
// Command line shared by the engine's clients.
#pragma once
#include <map>
#include <string>
#include <vector>
#include "engine.h"

struct Change { double at; Listen to; };         // --then

struct Options {
    Config      config;
    std::string command, out, dest = "127.0.0.1:5000", screenshot, camera, save, picture, lens = "pinhole";
    double      seconds = 0, speed = 1, loss = 0, hfov = 70, width = 94, record = 0;
    int         count = 0, maps = 25;
    bool        functional = false, wait = false, wide = false;
    Listen      listen;
    std::vector<Change> then;
    double      at = 0, before = 0, freeze = 0, ago = 0, jitter = -1;
    float       again_lo = 0, again_hi = 0;     // --again: the frozen scene's band
    std::string log;
    std::string slices;                          // file of Settings::exclude; empty: none
    double      learn = 0;                       // --learn, seconds
};

void write_outputs(const std::string& prefix, const Result& r, const Status& s);
// The share of the mapped band that these slices take.
float share(const Result& r, const std::vector<Slice>& slices);
int  view(const Options& o);                     // view.cpp
