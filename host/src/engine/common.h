// SPDX-License-Identifier: MIT
// Shared constants and error handling.
#pragma once
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

constexpr double SOUND = 343.0;             // m/s
constexpr int    FS = 240000;               // PCM samples per second
constexpr int    TICKS_PER_SAMPLE = 400;    // packet time is in 96 MHz ticks
constexpr int    NFFT = 512;
constexpr int    WINDOW = FS / 25;          // samples per map: 40 ms
constexpr int    BIN_LO = 5, BIN_HI = 213;  // FFT bins mapped: 2.3 to 99.8 kHz
constexpr int    NBINS = BIN_HI - BIN_LO + 1;
constexpr double BIN_HZ = double(FS) / NFFT;
constexpr double PDM_HALF_PERIOD = 0.5 / 4.8e6;  // odd channels are sampled this much later

[[noreturn]] inline void fail(const std::string& m) { throw std::runtime_error(m); }
[[noreturn]] inline void fail_errno(const std::string& m) { perror(m.c_str()); fail(m); }
