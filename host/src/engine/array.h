// SPDX-License-Identifier: MIT
// Microphone positions in the channel order of the stream, and per-microphone calibration.
#pragma once
#include <array>
#include <complex>
#include <string>
#include <vector>
#include "common.h"

struct Array {
    // Channel m is at (x[m], y[m]) metres, seen BY THE CAMERA: +x right, +y up. The CSV is the
    // front view, so its x is mirrored on loading.
    std::vector<float> x, y;
    int   size() const { return int(x.size()); }
    float diameter() const;
};

// The rows with fit <= mics. Channel = 2 * rank of the pair among those rows' pair numbers, plus
// the row's order within its pair. (The gateware leaves the pin assignment open.)
Array load_array(const std::string& csv, int mics);

// Calibration file: lines "channel,freq_hz,gain_db,phase_deg" = the microphone's measured response;
// interpolated linearly in frequency, held beyond the ends. Returns, per bin BIN_LO..BIN_HI and
// channel, the factor that corrects a spectrum, including the half PDM period of odd channels.
std::vector<std::complex<float>> corrections(int channels, const std::string& cal_csv);
