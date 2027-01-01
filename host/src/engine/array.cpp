// SPDX-License-Identifier: MIT
#include "array.h"
#include "engine.h"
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

Array load_array(const std::string& csv, int mics) {
    std::map<std::pair<int, int>, std::pair<double, double>> fitted;   // ordered by line, then side
    std::ifstream f(csv);
    std::map<std::string, size_t> column;
    for (std::string line; column.empty() && std::getline(f, line);) {
        if (line[0] == '#') continue;
        std::stringstream s(line);
        for (std::string c; std::getline(s, c, ',');) column.emplace(c, column.size());
    }
    for (const char* name : {"x_mm", "y_mm", "line", "select"})
        if (!column.count(name)) fail("no column " + std::string(name) + " in " + csv);
    const size_t x = column["x_mm"], y = column["y_mm"], wire = column["line"], select = column["select"];
    const bool partial = column.count("fit");
    const size_t last = std::max({x, y, wire, select, partial ? column["fit"] : 0});      // text may stand in the columns after it
    for (auto& r : read_csv(csv, last + 1))
        if (!partial || r[column["fit"]] <= mics) fitted[{int(r[wire]), 1 - int(r[select])}] = {r[x], r[y]};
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

std::vector<Slice> load_slices(const std::string& path) {
    std::vector<Slice> out;
    for (auto& r : read_csv(path, 2)) {
        if (!(r[0] <= r[1])) fail("a slice that ends before it begins in " + path);
        out.push_back({float(r[0]), float(r[1])});
    }
    return out;
}

void save_slices(const std::string& path, const std::vector<Slice>& slices) {
    std::ofstream f(path);
    f << "# lo_hz,hi_hz: the camera's own noise, left out of its maps\n" << std::fixed;
    f.precision(0);
    for (const Slice& s : slices) f << s.lo << "," << s.hi << "\n";
    f.flush();
    if (!f) fail("cannot write " + path);
}
