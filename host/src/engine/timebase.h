// SPDX-License-Identifier: MIT
// Host monotonic time of the array's clock, from packets' arrival times. A packet cannot arrive
// before it was sent, and delays only add: the offset (arrival - array time) is bounded from below.
// Kept is the smallest offset of each quarter second over the last 12 s, and the line under those
// points that follows them most closely, which is the drift of the array's crystal.
#pragma once
#include <algorithm>
#include <cmath>
#include <deque>
#include <vector>

class Timebase {
public:
    // A packet whose last sample was taken at array time `array` (s) arrived at host time `host`.
    void add(double array, double host) {
        const double off = host - array;
        // the array restarted, or the host's idea of it is nonsense
        if (!min.empty() && (array < min.back().t - 1 || off < at(array) - 0.5 || off > at(array) + 5)) min.clear();
        const long block = long(array / BLOCK);
        if (min.empty() || block > last) {
            if (!min.empty()) fit();
            min.push_back({array, off});
            last = block;
            if (min.size() == 1) t0 = array, a = off, b = 0;
            if (min.size() > BLOCKS) min.pop_front();
        } else if (off < min.back().off)
            min.back() = {array, off};
        if (min.back().t - min.front().t < SLOPE_AFTER && off < a) a = off;
    }
    bool   known() const { return !min.empty(); }
    double host(double array) const { return array + at(array); }

private:
    static constexpr double BLOCK = 0.25, SLOPE_AFTER = 3;
    static constexpr size_t BLOCKS = 48;
    struct Point { double t, off; };
    double at(double t) const { return a + b * (t - t0); }
    void fit() {
        if (min.back().t - min.front().t < SLOPE_AFTER) return;
        std::vector<Point> hull;                      // lower convex hull
        double mean = 0;
        for (const Point& p : min) {
            mean += p.t / min.size();
            while (hull.size() > 1) {
                const Point &o = hull[hull.size() - 2], &q = hull.back();
                if ((q.t - o.t) * (p.off - o.off) > (q.off - o.off) * (p.t - o.t)) break;
                hull.pop_back();
            }
            hull.push_back(p);
        }
        size_t i = 0;
        while (i + 2 < hull.size() && hull[i + 1].t < mean) i++;
        t0 = hull[i].t;
        a = hull[i].off;
        b = (hull[i + 1].off - a) / (hull[i + 1].t - t0);
    }
    std::deque<Point> min;
    long   last = 0;
    double t0 = 0, a = 0, b = 0;
};
