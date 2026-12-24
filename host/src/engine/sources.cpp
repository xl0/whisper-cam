// SPDX-License-Identifier: MIT
// Which peaks of the maps are sources, how loud each one is by itself, and which are delayed copies of
// another.
#include <algorithm>
#include <cmath>
#include "beam.h"

namespace {
constexpr int   CANDIDATES = 16, LISTED = 8;
constexpr float RANGE_DB = 35;       // of the sharpened map, below its maximum
// The map's median is what diffuse sound adds in every direction; it is taken off each fitted level,
// and what is left must exceed it again, plus K_NOISE standard deviations of what noise alone puts
// into the levels map. False alarms measured: README.
constexpr float K_NOISE = 9;

// A source is taken for a delayed copy of another if their beams correlate at least this well, at a
// delay no other comes near (tones and narrow bands repeat) and that the array's own sidelobes cannot
// make. Measured: reflections 0.5-0.98, unrelated sources under 0.45 (README).
constexpr float ECHO_RHO = 0.45f, ECHO_UNIQUE = 0.6f;
constexpr int   ECHO_NFFT = 16384, ECHO_LAG = ECHO_NFFT - WINDOW - 1;    // samples, about 28 ms

// FFT of ECHO_NFFT points, in place, not scaled, on split arrays. Forward takes natural order and
// leaves bit-reversed order, inverse the other way round: nothing is ever reordered.
struct LongFft {
    std::vector<float> wr, wi;                 // of the stage with butterflies `half` apart: at [half + j]
    std::vector<int>   rev;                    // where frequency k is
    LongFft() : wr(ECHO_NFFT), wi(ECHO_NFFT), rev(ECHO_NFFT) {
        for (int half = 1; half < ECHO_NFFT; half *= 2)
            for (int j = 0; j < half; j++) {
                wr[half + j] = float(std::cos(M_PI * j / half));
                wi[half + j] = float(-std::sin(M_PI * j / half));
            }
        for (int k = 1; k < ECHO_NFFT; k++) rev[k] = rev[k / 2] / 2 + (k & 1) * (ECHO_NFFT / 2);
    }
    void forward(float* re, float* im) const {
        for (int half = ECHO_NFFT / 2; half; half /= 2)
            for (int i = 0; i < ECHO_NFFT; i += 2 * half) {
                float *ar = re + i, *ai = im + i, *br = ar + half, *bi = ai + half;
#pragma omp simd
                for (int j = 0; j < half; j++) {
                    const float dr = ar[j] - br[j], di = ai[j] - bi[j];
                    ar[j] += br[j];
                    ai[j] += bi[j];
                    br[j] = dr * wr[half + j] - di * wi[half + j];
                    bi[j] = dr * wi[half + j] + di * wr[half + j];
                }
            }
    }
    void inverse(float* re, float* im) const {
        for (int half = 1; half < ECHO_NFFT; half *= 2)
            for (int i = 0; i < ECHO_NFFT; i += 2 * half) {
                float *ar = re + i, *ai = im + i, *br = ar + half, *bi = ai + half;
#pragma omp simd
                for (int j = 0; j < half; j++) {
                    const float tr = br[j] * wr[half + j] + bi[j] * wi[half + j];
                    const float ti = bi[j] * wr[half + j] - br[j] * wi[half + j];
                    br[j] = ar[j] - tr;
                    bi[j] = ai[j] - ti;
                    ar[j] += tr;
                    ai[j] += ti;
                }
            }
    }
};

// Local maxima of the sharpened map, the highest in the levels map first.
std::vector<Peak> candidates(const Result& r) {
    const auto& map = r.functional;
    const int w = r.nx, h = r.ny;
    auto db = [](float v) { return 10 * std::log10(std::max(v, 1e-20f)); };
    const float top = db(*std::max_element(map.begin(), map.end()));
    std::vector<std::pair<float, int>> found;          // level, point
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const float v = map[y * w + x];
            if (!(v > 0) || db(v) < top - RANGE_DB) continue;
            bool peak = true;
            for (int j = std::max(y - 1, 0); j <= std::min(y + 1, h - 1); j++)
                for (int i = std::max(x - 1, 0); i <= std::min(x + 1, w - 1); i++)
                    if (map[j * w + i] > v) peak = false;
            if (peak) found.push_back({r.levels[y * w + x], y * w + x});
        }
    std::sort(found.rbegin(), found.rend());
    std::vector<Peak> out;
    for (auto& [level, i] : found) {
        const int x = i % w, y = i / w;
        auto vertex = [&](int step) {    // of the parabola through 3 samples, in dB
            float a = db(map[i - step]), b = db(map[i]), c = db(map[i + step]), q = a - 2 * b + c;
            return q < 0 ? std::clamp(0.5f * (a - c) / q, -0.5f, 0.5f) : 0.f;
        };
        const float fx = x + (x > 0 && x < w - 1 ? vertex(1) : 0), fy = y + (y > 0 && y < h - 1 ? vertex(w) : 0);
        Peak p{r.span_x * (2 * fx / (w - 1) - 1), r.span_y * (2 * fy / (h - 1) - 1), 0, db(map[i]) - top, 0};
        bool near = false;
        for (auto& q : out) near |= std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.04f;
        if (near) continue;
        out.push_back(p);
        if (int(out.size()) == CANDIDATES) break;
    }
    return out;
}

// sin and cos of 2 pi t, |error| < 1e-4, without branches so that loops over it vectorise.
inline void cis_turns(float t, float& c, float& sn) {
    t -= std::floor(t + 0.5f);                       // -0.5 .. 0.5
    const float q = std::floor(t * 4 + 0.5f);        // nearest quarter turn
    const float a = (t - q * 0.25f) * 6.2831853f, a2 = a * a;
    const float s0 = a * (1 + a2 * (-1.0f / 6 + a2 * (1.0f / 120 - a2 / 5040)));
    const float c0 = 1 + a2 * (-0.5f + a2 * (1.0f / 24 + a2 * (-1.0f / 720 + a2 / 40320)));
    const int i = int(q) & 3;
    c = i == 0 ? c0 : i == 1 ? -s0 : i == 2 ? -c0 : s0;
    sn = i == 0 ? s0 : i == 1 ? c0 : i == 2 ? -s0 : -c0;
}

// The snapshots of one bin, split into [snapshot][mic] real and imaginary parts.
struct Split {
    std::vector<float> re, im;
    int n, k;
    Split(int n, int k) : re(size_t(n) * k), im(size_t(n) * k), n(n), k(k) {}
    // power of the beam with weights conj(g), averaged over the snapshots
    float beam(const float* gr, const float* gi) const {
        float total = 0;
        for (int s = 0; s < k; s++) {
            const float *xr = &re[size_t(s) * n], *xi = &im[size_t(s) * n];
            float yr = 0, yi = 0;
#pragma omp simd reduction(+ : yr, yi)
            for (int i = 0; i < n; i++) {
                yr += gr[i] * xr[i] + gi[i] * xi[i];
                yi += gr[i] * xi[i] - gi[i] * xr[i];
            }
            total += yr * yr + yi * yi;
        }
        return total / k;
    }
};

// a x = b for a small system, by elimination with partial pivoting; the answer replaces b.
void solve(std::vector<float>& a, std::vector<float>& b) {
    const int n = int(b.size());
    for (int c = 0; c < n; c++) {
        int p = c;
        for (int i = c + 1; i < n; i++)
            if (std::fabs(a[i * n + c]) > std::fabs(a[p * n + c])) p = i;
        for (int j = 0; j < n; j++) std::swap(a[c * n + j], a[p * n + j]);
        std::swap(b[c], b[p]);
        for (int i = c + 1; i < n; i++) {
            const float f = a[i * n + c] / a[c * n + c];
            for (int j = c; j < n; j++) a[i * n + j] -= f * a[c * n + j];
            b[i] -= f * b[c];
        }
    }
    for (int i = n - 1; i >= 0; i--) {
        for (int j = i + 1; j < n; j++) b[i] -= a[i * n + j] * b[j];
        b[i] /= a[i * n + i];
    }
}

// The path differences of a source at distance z (0 = far) to the live microphones, m.
void paths(const Array& array, const std::vector<int>& channel, const Peak& p, float z, float* out) {
    const float invz = z > 0 ? 1 / z : 0;
    for (size_t i = 0; i < channel.size(); i++) {
        const float x = array.x[channel[i]], y = array.y[channel[i]];
        const float p2 = x * x + y * y, pu = x * p.ux + y * p.uy;
        out[i] = (p2 * invz - 2 * pu) / (std::sqrt(1 - 2 * pu * invz + p2 * invz * invz) + 1);
    }
}
}

// Delay-and-sum each source's sound out of the window, and correlate the pairs.
void Beamformer::find_echoes(std::vector<Peak>& sources, const int16_t* window) const {
    const int J = int(sources.size()), N = array.size();
    if (J < 2) return;
    std::vector<int> used;               // every other pair: enough to tell, at half the CPU time
    for (int c : geo.channel)
        if (c / 2 % 2 == 0) used.push_back(c);
    const int n = int(used.size());
    constexpr int PAD = 64;                              // more than the array's radius in samples
    std::vector<float> mic(size_t(n) * WINDOW);
    for (int at = 0; at < WINDOW; at += 256)             // in blocks, for the cache
        for (int m = 0; m < n; m++)
            for (int t = at; t < std::min(at + 256, WINDOW); t++)
                mic[size_t(m) * WINDOW + t] = window[size_t(t) * N + used[m]];
    std::vector<float> beam(size_t(J) * WINDOW, 0);
#pragma omp parallel for num_threads(cfg.threads)
    for (int j = 0; j < J; j++) {
        std::vector<float> path(n);
        paths(array, used, sources[j], sources[j].focus, path.data());
        float* out = &beam[size_t(j) * WINDOW];
        for (int m = 0; m < n; m++) {
            // odd channels are sampled half a PDM period late
            const float at = path[m] * float(FS / SOUND) - (used[m] % 2) * float(PDM_HALF_PERIOD * FS);
            const int d = int(std::floor(at));
            const float b = at - d, a = 1 - b;
            const float* x = &mic[size_t(m) * WINDOW];
#pragma omp simd
            for (int t = PAD; t < WINDOW - PAD; t++) out[t] += a * x[t + d] + b * x[t + d + 1];
        }
    }

    static const LongFft fft;
    // the mapped band of each beam's spectrum (in the FFT's order), and its energy
    const int first = int((lo + BIN_LO) * BIN_HZ * ECHO_NFFT / FS), last = int((hi - 1 + BIN_LO) * BIN_HZ * ECHO_NFFT / FS);
    std::vector<float> re(size_t(J) * ECHO_NFFT, 0), im(re);
    std::vector<double> energy(J, 0);
#pragma omp parallel for num_threads(cfg.threads)
    for (int j = 0; j < J; j++) {
        float *xr = &re[size_t(j) * ECHO_NFFT], *xi = &im[size_t(j) * ECHO_NFFT];
        std::copy_n(&beam[size_t(j) * WINDOW], WINDOW, xr);
        fft.forward(xr, xi);
        for (int k = first; k <= last; k++) energy[j] += xr[fft.rev[k]] * xr[fft.rev[k]] + xi[fft.rev[k]] * xi[fft.rev[k]];
    }

    std::vector<std::pair<int, int>> pairs;
    for (int i = 1; i < J; i++)
        for (int j = 0; j < i; j++) pairs.push_back({i, j});
    std::vector<int> delay(pairs.size(), 0);             // of the first after the second, samples; 0: none
#pragma omp parallel for num_threads(cfg.threads) schedule(dynamic)
    for (int q = 0; q < int(pairs.size()); q++) {
        const auto [i, j] = pairs[q];
        std::vector<float> cr(ECHO_NFFT, 0), ci(cr);
        const float *ar = &re[size_t(i) * ECHO_NFFT], *ai = &im[size_t(i) * ECHO_NFFT];
        const float *br = &re[size_t(j) * ECHO_NFFT], *bi = &im[size_t(j) * ECHO_NFFT];
        for (int k = first; k <= last; k++) {
            const int at = fft.rev[k];
            cr[at] = ar[at] * br[at] + ai[at] * bi[at];
            ci[at] = ai[at] * br[at] - ar[at] * bi[at];
        }
        fft.inverse(cr.data(), ci.data());
        auto at = [&](int lag) { return cr[(lag + ECHO_NFFT) % ECHO_NFFT]; };
        int best = 0;
        for (int lag = -ECHO_LAG; lag <= ECHO_LAG; lag++)
            if (at(lag) > at(best)) best = lag;
        float other = 0;
        for (int lag = -ECHO_LAG; lag <= ECHO_LAG; lag++)
            if (std::abs(lag - best) > FS / 5000) other = std::max(other, std::fabs(at(lag)));
        // sidelobes of one source in the other's beam arrive within the array's own delays
        const float own = 0.5f * array.diameter() * std::hypot(sources[i].ux - sources[j].ux,
                                                             sources[i].uy - sources[j].uy) * float(FS / SOUND);
        const double rho = at(best) / std::sqrt(energy[i] * energy[j] + 1e-30);
        if (rho > ECHO_RHO && other < ECHO_UNIQUE * at(best) && std::abs(best) > own + 1) delay[q] = best;
    }

    // the later one of a pair is the copy; of several originals, the earliest
    std::vector<int> earliest(J, 0);
    for (size_t q = 0; q < pairs.size(); q++) {
        if (!delay[q]) continue;
        auto [copy, original] = pairs[q];
        if (delay[q] < 0) std::swap(copy, original);
        if (std::abs(delay[q]) > earliest[copy]) {
            earliest[copy] = std::abs(delay[q]);
            sources[copy].echo_of = original;
            sources[copy].extra = float(std::abs(delay[q]) * SOUND / FS);
        }
    }
}

void Beamformer::find_sources(Result& r, const std::vector<float>& focus, const int16_t* window) {
    const int N = array.size(), n = int(geo.channel.size()), k = cfg.snaps;
    r.sources = candidates(r);
    const int J = int(r.sources.size());

    // What noise alone gives the levels map (diagonal removed): variance sigma^4 / (n (n-1) k) per
    // bin, about twice that for the sum, since the Hann window ties neighbouring bins together.
    double variance = 0;
    for (int b = lo; b < hi; b++) variance += 2.0 * noise[b] * noise[b] / (double(n) * (n - 1) * k);
    std::vector<float> levels = r.levels;
    std::nth_element(levels.begin(), levels.begin() + levels.size() / 2, levels.end());
    const float floor = std::max(levels[levels.size() / 2], 0.f);
    r.threshold = float(K_NOISE * std::sqrt(variance)) + 2 * floor;

    // the steering phasors for bin b
    auto steer = [&](const float* path, int b, float* gr, float* gi) {
        const float turns = float((b + BIN_LO) * BIN_HZ / SOUND);
#pragma omp simd
        for (int i = 0; i < n; i++) cis_turns(-turns * path[i], gr[i], gi[i]);
    };
    auto load = [&](int b, Split& x) {
        for (int i = 0; i < n; i++) {
            const cf* in = &spec[(size_t(b) * N + geo.channel[i]) * k];
            for (int s = 0; s < k; s++) {
                x.re[size_t(s) * n + i] = in[s].real();
                x.im[size_t(s) * n + i] = in[s].imag();
            }
        }
    };

    // Each source's distance, from every fourth bin, loudest first and with the louder ones projected
    // out of the beam: at a weak source their sidelobes are louder than it, and more so out of focus.
    const int Z = int(focus.size());
    std::vector<float> path(size_t(J) * n);
    std::vector<Split> some;
    if (Z > 1)
        for (int b = lo; b < hi; b += 4) {
            some.emplace_back(n, k);
            load(b, some.back());
        }
    for (int j = 0; j < J; j++) {
        std::vector<float> tried(size_t(Z) * n), at(Z, 0);
        for (int z = 0; z < Z; z++) paths(array, geo.channel, r.sources[j], focus[z], &tried[size_t(z) * n]);
#pragma omp parallel num_threads(cfg.threads)
        {
            std::vector<float> basis(size_t(2 * J) * n), mine(Z, 0), gr(n), gi(n);
#pragma omp for schedule(dynamic, 4)
            for (int q = 0; q < int(some.size()); q++) {
                const int b = lo + 4 * q;
                // take away from (gr, gi) its part along the first `count` orthonormal vectors
                auto project = [&](int count) {
                    for (int i = 0; i < count; i++) {
                        const float *er = &basis[size_t(2 * i) * n], *ei = er + n;
                        float dr = 0, di = 0;
#pragma omp simd reduction(+ : dr, di)
                        for (int m = 0; m < n; m++) {
                            dr += er[m] * gr[m] + ei[m] * gi[m];
                            di += er[m] * gi[m] - ei[m] * gr[m];
                        }
#pragma omp simd
                        for (int m = 0; m < n; m++) {
                            gr[m] -= dr * er[m] - di * ei[m];
                            gi[m] -= dr * ei[m] + di * er[m];
                        }
                    }
                };
                auto norm = [&] {
                    float sum = 0;
#pragma omp simd reduction(+ : sum)
                    for (int m = 0; m < n; m++) sum += gr[m] * gr[m] + gi[m] * gi[m];
                    return sum;
                };
                int count = 0;
                for (int i = 0; i < j; i++) {
                    steer(&path[size_t(i) * n], b, gr.data(), gi.data());
                    project(count);
                    const float left = norm();
                    if (left < 0.5f * n) continue;       // within the beam of those before it
                    const float scale = 1 / std::sqrt(left);
                    for (int m = 0; m < n; m++) {
                        basis[size_t(2 * count) * n + m] = gr[m] * scale;
                        basis[size_t(2 * count + 1) * n + m] = gi[m] * scale;
                    }
                    count++;
                }
                for (int z = 0; z < Z; z++) {
                    steer(&tried[size_t(z) * n], b, gr.data(), gi.data());
                    project(count);
                    const float left = norm();
                    if (left > 0.5f * n) mine[z] += some[q].beam(gr.data(), gi.data()) / left;
                }
            }
#pragma omp critical
            for (int z = 0; z < Z; z++) at[z] += mine[z];
        }
        const int z = int(std::max_element(at.begin(), at.end()) - at.begin());
        r.sources[j].focus = focus[z];
        paths(array, geo.channel, r.sources[j], focus[z], &path[size_t(j) * n]);
    }

    // Per bin, what each beam reads is the sum over the sources of their power times the others'
    // pattern there (diagonal removed): solve for the powers.
    std::vector<double> power(J, 0);
#pragma omp parallel num_threads(cfg.threads)
    {
        Split x(n, k);
        std::vector<float> gr(size_t(J) * n), gi(size_t(J) * n);
        std::vector<double> mine(J, 0);
#pragma omp for schedule(dynamic, 4)
        for (int b = lo; b < hi; b++) {
            load(b, x);
            float trace = 0;
#pragma omp simd reduction(+ : trace)
            for (size_t i = 0; i < x.re.size(); i++) trace += x.re[i] * x.re[i] + x.im[i] * x.im[i];
            trace /= k;
            std::vector<float> a(size_t(J) * J, 0), p(J);
            for (int j = 0; j < J; j++) {
                float *jr = &gr[size_t(j) * n], *ji = &gi[size_t(j) * n];
                steer(&path[size_t(j) * n], b, jr, ji);
                p[j] = (x.beam(jr, ji) - trace) / (float(n) * (n - 1));
                a[size_t(j) * J + j] = 1;
                for (int i = 0; i < j; i++) {
                    const float *ir = &gr[size_t(i) * n], *ii = &gi[size_t(i) * n];
                    float dr = 0, di = 0;
#pragma omp simd reduction(+ : dr, di)
                    for (int m = 0; m < n; m++) {
                        dr += ir[m] * jr[m] + ii[m] * ji[m];
                        di += ir[m] * ji[m] - ii[m] * jr[m];
                    }
                    const float share = (dr * dr + di * di) / (float(n) * n);
                    // within each other's beam the two cannot be told apart at this frequency
                    if (share < 0.25f)
                        a[size_t(i) * J + j] = a[size_t(j) * J + i] = (share * n - 1) / (n - 1);
                }
            }
            solve(a, p);
            for (int j = 0; j < J; j++) mine[j] += p[j];
        }
#pragma omp critical
        for (int j = 0; j < J; j++) power[j] += mine[j];
    }

    std::vector<Peak> heard;
    for (int j = 0; j < J; j++)
        if (power[j] > r.threshold) {
            r.sources[j].level = float(10 * std::log10(power[j] - floor));
            heard.push_back(r.sources[j]);
        }
    std::sort(heard.begin(), heard.end(), [](const Peak& a, const Peak& b) { return a.level > b.level; });
    if (heard.size() > LISTED) heard.resize(LISTED);
    find_echoes(heard, window);
    r.sources = heard;
}
