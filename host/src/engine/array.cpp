// SPDX-License-Identifier: MIT
#include "array.h"
#include <algorithm>
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>

static std::vector<std::vector<double>> read_csv(const std::string& path, size_t columns) {
    std::ifstream f(path);
    if (!f) fail("cannot open " + path);
    std::vector<std::vector<double>> rows;
    for (std::string line; std::getline(f, line);) {
        if (line.empty() || line[0] == '#' || isalpha((unsigned char)line[0])) continue;
        std::stringstream s(line);
        std::vector<double> r;
        for (std::string c; r.size() < columns && std::getline(s, c, ',');) r.push_back(std::stod(c));
        if (r.size() < columns) fail("too few columns in " + path + ": " + line);
        rows.push_back(r);
    }
    return rows;
}

float Array::diameter() const {
    float r = 0;
    for (int i = 0; i < size(); i++) r = std::max(r, std::hypot(x[i], y[i]));
    return 2 * r;
}

// Columns x_mm,y_mm,fit,pair,clock,line,select. Channel = 2 * rank of the line among the fitted
// lines, + 1 for the microphone with SELECT low (docs/design.md 4).
Array load_array(const std::string& csv, int mics) {
    std::map<std::pair<int, int>, std::pair<double, double>> fitted;   // ordered by line, then side
    for (auto& r : read_csv(csv, 7))
        if (r[2] <= mics) fitted[{int(r[5]), 1 - int(r[6])}] = {r[0], r[1]};
    Array a;
    for (auto& [at, p] : fitted) {
        if (!fitted.count({at.first, 1 - at.second}))
            fail("line " + std::to_string(at.first) + " is not whole in " + csv);
        a.x.push_back(float(-p.first * 1e-3));
        a.y.push_back(float(p.second * 1e-3));
    }
    if (a.size() != mics)
        fail(csv + " has " + std::to_string(a.size()) + " microphones for a build of " + std::to_string(mics));
    return a;
}

std::vector<std::complex<float>> corrections(int channels, const std::string& cal_csv) {
    std::vector<std::map<double, std::complex<double>>> response(channels);
    if (!cal_csv.empty())
        for (auto& r : read_csv(cal_csv, 4)) {
            int m = int(r[0]);
            if (m < 0 || m >= channels) fail("calibration channel out of range");
            response[m][r[1]] = std::polar(std::pow(10.0, r[2] / 20), r[3] * M_PI / 180);
        }
    std::vector<std::complex<float>> out(size_t(NBINS) * channels);
    for (int b = 0; b < NBINS; b++) {
        double f = (b + BIN_LO) * BIN_HZ;
        for (int m = 0; m < channels; m++) {
            std::complex<double> h = 1;
            auto& t = response[m];
            if (!t.empty()) {
                auto hi = t.lower_bound(f);
                if (hi == t.end()) h = t.rbegin()->second;
                else if (hi == t.begin()) h = hi->second;
                else {
                    auto lo = std::prev(hi);
                    double w = (f - lo->first) / (hi->first - lo->first);
                    h = lo->second * (1 - w) + hi->second * w;
                }
            }
            if (m & 1) h *= std::polar(1.0, 2 * M_PI * f * PDM_HALF_PERIOD);
            out[size_t(b) * channels + m] = std::complex<float>(1.0 / h);
        }
    }
    return out;
}
