// SPDX-License-Identifier: MIT
// Which peaks of the maps are sources, how loud each one is by itself, and which are delayed copies of
// another; and which lines of the spectrum are the camera's own.
#include <algorithm>
#include <cmath>
#include "beam.h"

namespace {
constexpr int   CANDIDATES = 16, LISTED = 8;
constexpr float RANGE_DB = 35;       // of the sharpened map, below its maximum
constexpr int   OUTSIDE = 4;         // sources looked for outside the map
// The map's median is what diffuse sound adds in every direction; it is taken off each fitted level,
// and what is left must exceed it again, plus K_NOISE standard deviations of what noise alone puts
// into the levels map. False alarms measured: README.
constexpr float K_NOISE = 9;
// Distance. The microphones' phases are taken to be wrong by this much, rms, in a fixed pattern: of
// that, what looks like curvature cannot be told from distance, however long one looks.
constexpr float PHASE_ERROR = 0.2f;  // rad
constexpr float NEAREST = 0.25f;     // m, the nearest distance told
constexpr float NO_DISTANCE = 10;    // doubt, 1/m: nothing is known
// The distance search reads every third bin of the band: a tone shows in no bin but its own and about one
// on either side. The bins are fixed, from the band's lower edge: choosing them by their power, or taking
// more of a narrow band, lifts the level of noise candidates (the maximum of what the test then reads).
constexpr int   SEARCH_STEP = 3;

// A source is taken for a delayed copy of another if their beams correlate at least this well, at a
// delay no other comes near (tones and narrow bands repeat) and that the array's own sidelobes cannot
// make. Measured: reflections 0.5-0.98, unrelated sources under 0.45 (README).
constexpr float ECHO_RHO = 0.45f, ECHO_UNIQUE = 0.6f;
// The camera's own lines, found while it is swung: numbers from simulations (README).
constexpr int   OWN_KEPT = 12, OWN_SNAPS = MAX_SNAPS - OWN_KEPT;
constexpr int   OWN_EVERY = 25;      // windows between two proposals: 1 s
constexpr int   OWN_BESIDE = 8;      // bins to each side that a line is compared with
constexpr float OWN_LEVEL = 0.05f;   // of a microphone's power there, for a line to be found
constexpr float OWN_SKIRT = 0.02f;   // the same for the bins at its sides: fainter they show in no map
constexpr float OWN_NARROW = 4;      // times the median of the bins beside it
constexpr float OWN_STEADY = 0.9f;   // of its power comes in one pattern over the microphones, all the time
constexpr float OWN_MICS = 0.5f;     // share of the microphones it is in, by the spread of its power
constexpr float OWN_FRONT = 0.9f;    // of it fits a wave from one place in front: then that is where it is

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

// Local maxima of the sharpened map, the highest in the levels map first (`level` is that, for now).
// loudest: the level in dB of the loudest source outside the map, which counts for the range: the
// map then holds little but that one's sidelobes, far below it. Its slope at the edge is no peak.
std::vector<Peak> candidates(const Result& r, const std::vector<Peak>& outside, float loudest) {
    const auto& map = r.functional;
    const int w = r.nx, h = r.ny;
    auto db = [](float v) { return 10 * std::log10(std::max(v, 1e-20f)); };
    const float highest = db(*std::max_element(map.begin(), map.end())), top = std::max(highest, loudest);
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
        Peak p{r.span_x * (2 * fx / (w - 1) - 1), r.span_y * (2 * fy / (h - 1) - 1), db(level),
               db(map[i]) - highest, 0};
        bool near = (x == 0 || x == w - 1 || y == 0 || y == h - 1) && db(level) < loudest;
        for (auto& q : outside) near |= std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.04f;
        for (auto& q : out) near |= std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.04f;
        // of a map of everything, the corners are no directions; a source at its rim may peak just beyond
        const float over = std::hypot(p.ux, p.uy);
        if (near || over > 1.02f) continue;
        if (over > 1) p.ux /= over, p.uy /= over;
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
    std::vector<float> beam(size_t(J) * WINDOW, 0), to(size_t(J) * n);
#pragma omp parallel for num_threads(cfg.threads)
    for (int j = 0; j < J; j++) {
        float* path = &to[size_t(j) * n];
        paths(array, used, sources[j], sources[j].focus, path);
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
        for (int k = first; k <= last; k++)
            if (off[std::clamp((k + ECHO_NFFT / NFFT / 2) / (ECHO_NFFT / NFFT) - BIN_LO, 0, NBINS - 1)]) xr[fft.rev[k]] = xi[fft.rev[k]] = 0;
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
        if (!(rho > ECHO_RHO && other < ECHO_UNIQUE * at(best) && std::abs(best) > own + 1)) continue;
        // Just past that delay, a weak source's beam can still be mostly the other's sound: the
        // correlation must be well above what the pattern of the one beam lets through to the other.
        const int loud = sources[i].level > sources[j].level ? i : j, quiet = i + j - loud;
        double through = 0;
        for (int from = first; from <= last; from += 64) {       // the pattern varies slowly
            const float turns = float(from * double(FS) / ECHO_NFFT / SOUND);
            float sr = 0, si = 0;
#pragma omp simd reduction(+ : sr, si)
            for (int m = 0; m < n; m++) {
                float c, s;
                cis_turns(turns * (to[size_t(quiet) * n + m] - to[size_t(loud) * n + m]), c, s);
                sr += c;
                si += s;
            }
            double power = 0;
            for (int k = from; k < std::min(from + 64, last + 1); k++) {
                const int b = fft.rev[k];
                const float xr = re[size_t(loud) * ECHO_NFFT + b], xi = im[size_t(loud) * ECHO_NFFT + b];
                power += xr * xr + xi * xi;
            }
            through += power * (sr * sr + si * si) / (double(n) * n);
        }
        if (rho * rho > 2 * through / (energy[quiet] + 1e-30)) delay[q] = best;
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

    // What noise alone gives the levels map (diagonal removed): variance sigma^4 / (n (n-1) k) per
    // bin, about twice that for the sum, since the Hann window ties neighbouring bins together.
    double variance = 0;
    for (int b = lo; b < hi; b++) variance += 2.0 * noise[b] * noise[b] / (double(n) * (n - 1) * k);
    std::vector<float> levels;
    for (int y = 0; y < r.ny; y++)
        for (int x = 0; x < r.nx; x++)
            if (std::hypot(r.span_x * (2.f * x / (r.nx - 1) - 1), r.span_y * (2.f * y / (r.ny - 1) - 1)) <= 1) levels.push_back(r.levels[size_t(y) * r.nx + x]);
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

    // A source's distance, and for one outside the map its direction, are where its beam is strongest,
    // from every third bin, with the louder ones projected out of the beam: at a weak source their
    // sidelobes are louder than it, and more so out of focus.
    const int Z = int(focus.size());
    std::vector<Split> some;
    std::vector<int> bin;
    for (int b = lo; b < hi; b += SEARCH_STEP) bin.push_back(b);
    for (int b : bin) {
        some.emplace_back(n, k);
        load(b, some.back());
    }
    const int Q = int(some.size());
    std::vector<Peak> found;                           // those placed so far, loudest first
    std::vector<float> path;                           // theirs, n each

    // take away from (gr, gi) its part along the first `count` orthonormal vectors
    auto project = [&](const std::vector<float>& basis, int count, float* gr, float* gi) {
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
    auto norm = [&](const float* gr, const float* gi) {
        float sum = 0;
#pragma omp simd reduction(+ : sum)
        for (int m = 0; m < n; m++) sum += gr[m] * gr[m] + gi[m] * gi[m];
        return sum;
    };
    // per bin of `some`, an orthonormal basis of the beams of those found
    std::vector<std::vector<float>> basis(Q);
    std::vector<int> spanned(Q, 0);
    auto add = [&](const Peak& p) {
        found.push_back(p);
        path.resize(found.size() * n);
        float* mine = &path[(found.size() - 1) * n];
        paths(array, geo.channel, p, p.focus, mine);
#pragma omp parallel for num_threads(cfg.threads)
        for (int q = 0; q < Q; q++) {
            std::vector<float> gr(n), gi(n);
            steer(mine, bin[q], gr.data(), gi.data());
            project(basis[q], spanned[q], gr.data(), gi.data());
            const float left = norm(gr.data(), gi.data());
            if (left < 0.5f * n) continue;                   // within the beam of those before it
            const float scale = 1 / std::sqrt(left);
            for (int m = 0; m < n; m++) gr[m] *= scale;
            for (int m = 0; m < n; m++) gi[m] *= scale;
            basis[q].insert(basis[q].end(), gr.begin(), gr.end());
            basis[q].insert(basis[q].end(), gi.begin(), gi.end());
            spanned[q]++;
        }
    };
    // the beam power of each of `tried`
    auto score = [&](const std::vector<Peak>& tried) {
        const int T = int(tried.size());
        std::vector<float> at(T, 0), to(size_t(T) * n);
        for (int t = 0; t < T; t++) paths(array, geo.channel, tried[t], tried[t].focus, &to[size_t(t) * n]);
#pragma omp parallel num_threads(cfg.threads)
        {
            std::vector<float> mine(T, 0), one(T), gr(n), gi(n);
#pragma omp for schedule(dynamic, 4)
            for (int q = 0; q < Q; q++) {
                int t = 0;                          // a bin counts for all of `tried` or for none
                for (; t < T; t++) {
                    steer(&to[size_t(t) * n], bin[q], gr.data(), gi.data());
                    project(basis[q], spanned[q], gr.data(), gi.data());
                    const float left = norm(gr.data(), gi.data());
                    if (!(left > 0.5f * n)) break;
                    one[t] = some[q].beam(gr.data(), gi.data()) / left;
                }
                if (t == T)
                    for (t = 0; t < T; t++) mine[t] += one[t];
            }
#pragma omp critical
            for (int t = 0; t < T; t++) at[t] += mine[t];
        }
        return at;
    };
    // the strongest of `tried` takes p's place
    auto best = [&](Peak& p, const std::vector<Peak>& tried, const std::vector<float>& at) {
        const size_t i = std::max_element(at.begin(), at.end()) - at.begin();
        const bool moved = tried[i].ux != p.ux || tried[i].uy != p.uy;
        p = tried[i];
        return moved;
    };
    // The beam's power at the distances of `focus` (in order of 1/distance), and between them the top of
    // the parabola in 1/distance through the logarithms of the strongest and its neighbours: the beam
    // evaluated in between would add nothing.
    auto distance = [&](Peak& p) {
        std::vector<Peak> tried(Z, p);
        for (int z = 0; z < Z; z++) tried[z].focus = focus[z];
        if (Z < 3) { p = tried[0]; return; }
        const std::vector<float> at = score(tried);
        const int top = int(std::max_element(at.begin(), at.end()) - at.begin()), mid = std::clamp(top, 1, Z - 2);
        auto w = [&](int z) { return focus[z] > 0 ? 1 / focus[z] : 0.f; };
        const float left = w(mid - 1) - w(mid), right = w(mid + 1) - w(mid);
        const float a = std::log(at[mid - 1] / at[mid]) / left, b = std::log(at[mid + 1] / at[mid]) / right;
        const float bend = (b - a) / (right - left);                   // of the parabola: y = x (a + bend (x - left))
        const float x = bend < 0 ? std::clamp(w(mid) + (left - a / bend) / 2, 0.f, 1 / NEAREST) : w(top);
        p.focus = x > 0 ? 1 / x : 0;
    };

    // A fresh wide map: what stands out outside the map's directions is found anew. Its peaks are
    // rough (coarse grid, one focus), so each is walked to where the beam is strongest.
    if (!wide_levels.empty()) {
        const int w = wide_out;
        auto u = [&](float i) { return 2 * i / (w - 1) - 1; };
        const float most = *std::max_element(wide_functional.begin(), wide_functional.end());
        std::vector<std::pair<float, int>> peaks;          // level, point
        for (int y = 0; y < w; y++)                        // the edges too: that is 90 degrees
            for (int x = 0; x < w; x++) {
                const int i = y * w + x;
                const float v = wide_functional[i];
                // a margin inside the map's edge: the direction is rough yet
                if (std::fabs(u(x)) < r.span_x - 0.05f && std::fabs(u(y)) < r.span_y - 0.05f) continue;
                if (u(x) * u(x) + u(y) * u(y) > 1.05f || !(wide_levels[i] > r.threshold / 2) ||
                    !(v > most * std::pow(10.f, -RANGE_DB / 10))) continue;
                bool peak = true;
                for (int j = std::max(y - 1, 0); j <= std::min(y + 1, w - 1); j++)
                    for (int l = std::max(x - 1, 0); l <= std::min(x + 1, w - 1); l++)
                        if (wide_functional[j * w + l] > v) peak = false;
                if (peak) peaks.push_back({wide_levels[i], i});
            }
        std::sort(peaks.rbegin(), peaks.rend());
        const std::vector<Peak> last = std::move(outside);
        outside.clear();
        for (auto& [level, i] : peaks) {
            Peak p{u(float(i % w)), u(float(i / w)), 0, 10 * std::log10(wide_functional[i] / most), 0};
            p.outside = true;
            // one found last time is walked on from there, in small steps only
            const Peak* known = nullptr;
            for (auto& q : last)
                if (std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.08f) known = &q;
            if (known) p.ux = known->ux, p.uy = known->uy, p.focus = known->focus;
            else distance(p);
            for (float step = known ? 0.002f : 0.016f; step > 0.0007f; step /= 2)
                for (int moves = 0; moves < 4; moves++) {
                    std::vector<Peak> tried(5, p);
                    tried[1].ux -= step;
                    tried[2].ux += step;
                    tried[3].uy -= step;
                    tried[4].uy += step;
                    for (Peak& t : tried) {             // no direction has ux^2 + uy^2 > 1
                        const float over = std::max(std::hypot(t.ux, t.uy), 1.f);
                        t.ux /= over;
                        t.uy /= over;
                    }
                    if (!best(p, tried, score(tried))) break;
                }
            distance(p);
            if (std::fabs(p.ux) <= r.span_x && std::fabs(p.uy) <= r.span_y) continue;    // the map's to find
            bool near = false;
            for (auto& q : found) near |= std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.08f;
            if (near) continue;
            // its level, roughly, for the order and the range
            paths(array, geo.channel, p, p.focus, &(path.resize((found.size() + 1) * n), path)[found.size() * n]);
            double power = 0;
            std::vector<float> gr(n), gi(n);
            for (int q = 0; q < Q; q++) {
                steer(&path[found.size() * n], bin[q], gr.data(), gi.data());
                float trace = 0;
                const Split& x = some[q];
#pragma omp simd reduction(+ : trace)
                for (size_t m = 0; m < x.re.size(); m++) trace += x.re[m] * x.re[m] + x.im[m] * x.im[m];
                power += (x.beam(gr.data(), gi.data()) - trace / k) / (double(n) * (n - 1));
            }
            power *= double(hi - lo) / Q;
            if (!(power > r.threshold)) continue;
            p.level = float(10 * std::log10(power));
            add(p);
            outside.push_back(p);
            if (int(outside.size()) == OUTSIDE) break;
        }
        wide_levels.clear();
        found.clear();
        path.clear();
        for (auto& b : basis) b.clear();
        std::fill(spanned.begin(), spanned.end(), 0);
    }

    // Candidates of the map and those outside it, loudest first; the map's get their distance.
    float loudest = -200;
    for (auto& p : outside) loudest = std::max(loudest, p.level);
    std::vector<Peak> all = candidates(r, outside, loudest);
    all.insert(all.end(), outside.begin(), outside.end());
    std::stable_sort(all.begin(), all.end(), [](const Peak& a, const Peak& b) { return a.level > b.level; });
    for (Peak p : all) {
        if (!p.outside) {
            p.focus = focus[0];
            if (Z > 1) distance(p);
        }
        add(p);
    }
    r.sources = found;
    const int J = int(r.sources.size());

    // Per bin, what each beam reads is the sum over the sources of their power times the others'
    // pattern there (diagonal removed): solve for the powers.
    std::vector<double> power(J, 0);
    std::vector<float> per_bin(size_t(hi - lo) * J);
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
            std::copy(p.begin(), p.end(), &per_bin[size_t(b - lo) * J]);
        }
#pragma omp critical
        for (int j = 0; j < J; j++) power[j] += mine[j];
    }

    // How well each distance is known: 1/distance is found from the curvature of the wavefront, which
    // grows with frequency and with the array's extent as seen from the source's direction. From blocks
    // of bins that the source stands out in: the assumed phase errors, and what noise adds.
    auto doubt = [&](int j) {
        if (Z < 3) return NO_DISTANCE;                      // focus set by hand: the distance is not looked for
        const Peak& p = r.sources[j];
        // what of the path difference per 1/distance a change of direction cannot make: its rms
        std::vector<float> h(n), a(9, 0), c(3, 0);
        for (int i = 0; i < n; i++) {
            const float x = array.x[geo.channel[i]], y = array.y[geo.channel[i]], pu = x * p.ux + y * p.uy;
            const float term[3] = {1, x, y};
            h[i] = (x * x + y * y - pu * pu) / 2;
            for (int u = 0; u < 3; u++) {
                c[u] += term[u] * h[i];
                for (int v = 0; v < 3; v++) a[u * 3 + v] += term[u] * term[v];
            }
        }
        solve(a, c);
        double spread = 0;
        for (int i = 0; i < n; i++) {
            const float left = h[i] - c[0] - c[1] * array.x[geo.channel[i]] - c[2] * array.y[geo.channel[i]];
            spread += left * left;
        }

        double s1 = 0, s2 = 0, hiss = 0;       // of power x wavenumber, x wavenumber^2; of the noise in the latter
        for (int from = lo; from < hi; from += 8) {
            double sum = 0, var = 0, b1 = 0, b2 = 0;
            for (int b = from; b < std::min(from + 8, hi); b++) {
                const double q = per_bin[size_t(b - lo) * J + j], wave = 2 * M_PI * (b + BIN_LO) * BIN_HZ / SOUND;
                sum += q;
                var += 2.0 * noise[b] * noise[b] / (double(n) * (n - 1) * k);
                b1 += q * wave;
                b2 += q * wave * wave;
                // noise from every bin: the search reads those the source does not stand out in too
                hiss += wave * wave * noise[b] * (std::max(q, 0.0) + noise[b] / double(n));
            }
            if (sum > 3 * std::sqrt(var)) s1 += b1, s2 += b2;
        }
        if (!(s2 > 0 && s1 > 0)) return NO_DISTANCE;
        // noise: the search takes one bin in SEARCH_STEP, `snaps` snapshots of each
        const double variance =
            (PHASE_ERROR * PHASE_ERROR * s1 * s1 + SEARCH_STEP * hiss / (2 * k)) / (spread * s2 * s2);
        return std::min(float(2 * std::sqrt(variance)), NO_DISTANCE);
    };

    std::vector<Peak> heard;
    for (int j = 0; j < J; j++)
        if (power[j] > r.threshold) {
            r.sources[j].doubt = doubt(j);
            r.sources[j].level = float(10 * std::log10(power[j] - floor));
            heard.push_back(r.sources[j]);
        }
    // those in view first: what is outside takes none of their places (OUTSIDE bounds its own)
    std::sort(heard.begin(), heard.end(), [](const Peak& a, const Peak& b) {
        return a.outside != b.outside ? b.outside : a.level > b.level;
    });
    const auto out = std::find_if(heard.begin(), heard.end(), [](const Peak& p) { return p.outside; });
    if (out - heard.begin() > LISTED) heard.erase(heard.begin() + LISTED, out);
    find_echoes(heard, window);
    r.sources = heard;
}

// A line is the camera's own if it is narrow and its pattern over the microphones, whatever that is, stays
// the same while the camera turns. Supply noise (alike in all) looks like a far source straight ahead, and
// only the turning tells them apart. One that fits a wave from elsewhere in front is never taken, turned
// or not.
void Beamformer::learn(Result& out) {
    const int N = array.size(), n = int(geo.channel.size()), k = std::min(cfg.snaps, OWN_SNAPS), K = OWN_KEPT;
    if (!own_windows || own_channels != geo.channel) {
        own_sum.assign(size_t(NBINS) * n * K, 0);
        own_trace.assign(NBINS, 0);
        own_channels = geo.channel;
        own_windows = 0;
        own.clear();
    }
    own_windows++;
    // The eigenvalues of the sum, largest first
    std::vector<float> value(size_t(NBINS) * K);
#pragma omp parallel for num_threads(cfg.threads) schedule(dynamic, 4)
    for (int b = 0; b < NBINS; b++) {
        const int w = K + k;
        std::vector<cf> x(size_t(n) * w), u(size_t(n) * w);
        cf* sum = &own_sum[size_t(b) * n * K];
        for (int i = 0; i < n; i++) {
            std::copy_n(sum + size_t(i) * K, K, &x[size_t(i) * w]);
            const cf* in = &spec[(size_t(b) * N + geo.channel[i]) * cfg.snaps];
            for (int s = 0; s < k; s++) own_trace[b] += std::norm(x[size_t(i) * w + K + s] = in[s]);
        }
        float lambda[MAX_SNAPS];
        eigen_snapshots(x.data(), n, w, lambda, u.data());
        int order[MAX_SNAPS];
        for (int i = 0; i < w; i++) order[i] = i, lambda[i] *= w;
        std::sort(order, order + w, [&](int i, int j) { return lambda[i] > lambda[j]; });
        for (int j = 0; j < K; j++) {
            value[size_t(b) * K + j] = lambda[order[j]];
            const float root = std::sqrt(std::max(lambda[order[j]], 0.f));
            for (int i = 0; i < n; i++) sum[size_t(i) * K + j] = root * u[size_t(i) * w + order[j]];
        }
    }
    out.learned = float(own_windows) * WINDOW / FS;
    if (own_windows % OWN_EVERY == 0) {
        // what stands out of the noise, whose eigenvalues are nearly alike: the steadiest pattern's share
        // of it, and that pattern's power against a microphone's power thereabouts
        auto beside = [](const auto& v, int b) {
            std::vector<double> near(v.begin() + std::max(b - OWN_BESIDE, 0), v.begin() + std::min(b + OWN_BESIDE + 1, NBINS));
            std::nth_element(near.begin(), near.begin() + near.size() / 2, near.end());
            return near[near.size() / 2];
        };
        std::vector<float> power(NBINS), steady(NBINS);
        for (int b = 0; b < NBINS; b++) {
            const float *l = &value[size_t(b) * K], first = l[0] - l[K - 1];
            float all = 0;
            for (int j = 0; j < K; j++) all += l[j] - l[K - 1];
            power[b] = first;
            steady[b] = all > 0 ? first / all : 0;
        }
        std::vector<char> mine(NBINS, false);
#pragma omp parallel for num_threads(cfg.threads) schedule(dynamic, 1)
        for (int b = 0; b < NBINS; b++) {
            if (!(power[b] > OWN_LEVEL * beside(own_trace, b) && power[b] > OWN_NARROW * beside(power, b) &&
                  steady[b] > OWN_STEADY)) continue;
            std::vector<float> re(n), im(n);
            double two = 0, four = 0;
            for (int i = 0; i < n; i++) {
                const cf g = own_sum[(size_t(b) * n + i) * K];
                re[i] = g.real(), im[i] = g.imag();
                two += std::norm(g), four += std::norm(g) * std::norm(g);
            }
            if (!(two * two > OWN_MICS * n * four)) continue;
            // the wave from in front that fits best
            const float turns = float((b + BIN_LO) * BIN_HZ / SOUND), beam = 1 / (turns * array.diameter());
            std::vector<float> path(n);
            auto fit = [&](const Peak& p) {
                // a tone up to 3 bins above this one seems to come from beyond the edge
                if (std::hypot(p.ux, p.uy) > 1 + 3.f / float(b + BIN_LO)) return 0.f;
                paths(array, geo.channel, p, p.focus, path.data());
                float sr = 0, si = 0;
#pragma omp simd reduction(+ : sr, si)
                for (int i = 0; i < n; i++) {
                    float c, s;
                    cis_turns(turns * path[i], c, s);
                    sr += c * re[i] - s * im[i];
                    si += c * im[i] + s * re[i];
                }
                return float((sr * sr + si * si) / (n * two));
            };
            Peak best{0, 0, 0, 0, 0};
            float most = 0;
            auto around = [&](const Peak& c, float reach, float step) {
                for (float y = -reach; y <= reach; y += step)
                    for (float x = -reach; x <= reach; x += step) {
                        const Peak p{c.ux + x, c.uy + y, 0, 0, c.focus};
                        if (const float v = fit(p); v > most) most = v, best = p;
                    }
            };
            for (float z : {0.f, SWEEP[1], SWEEP[3]}) around(Peak{0, 0, 0, 0, z}, 1, std::min(beam / 2, 0.25f));
            for (float step = beam / 4; step > beam / 20; step /= 2) around(Peak(best), step, step);
            mine[b] = !(most > OWN_FRONT && std::hypot(best.ux, best.uy) > beam / 2);
        }
        // and to both sides as far as the line's pattern goes on
        auto spread = [&](int from, int to) {
            if (to < 0 || to >= NBINS || !mine[from] || mine[to] || power[to] < OWN_SKIRT * beside(own_trace, to) ||
                power[to] > 0.7f * power[from]) return;          // its skirt falls; noise of a wide band does not
            cf dot = 0;
            float one = 0, two = 0;
            for (int i = 0; i < n; i++) {
                const cf a = own_sum[(size_t(from) * n + i) * K], c = own_sum[(size_t(to) * n + i) * K];
                dot += std::conj(a) * c;
                one += std::norm(a), two += std::norm(c);
            }
            mine[to] = std::norm(dot) > 0.5f * one * two;
        };
        for (int b = 0; b < NBINS; b++) spread(b, b + 1);
        for (int b = NBINS - 1; b >= 0; b--) spread(b, b - 1);
        own.clear();
        for (int b = 0; b < NBINS; b++) {
            if (!mine[b]) continue;
            const float hz = float((b + BIN_LO) * BIN_HZ);
            if (b && mine[b - 1]) own.back().hi = hz + 200;
            else own.push_back({hz - 200, hz + 200});
        }
    }
    out.own = own;
}
