// SPDX-License-Identifier: MIT
#include "beam.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <numeric>

#include "combine16.h"
#include "combine32.h"
#include "blocks16.h"
#include "blocks32.h"
#include "direct16.h"
#include "direct32.h"
#include "resample32.h"

namespace {
constexpr int   TILE = 3, BLOCK_DEPTH = 4;       // 16 blocks, every third direction
constexpr float SPAN_X = 0.731354f, SPAN_Y = 0.615661f;   // sin 47, sin 38 degrees

struct GpuBin { float k, trace, func_scale; uint32_t nx, ny, out_offset, z_offset, pad; };
struct Push {
    uint32_t bin, bin_end;
    float    inv_focus, span_x, span_y;
    uint32_t mics, blocks, tile, out_nx, out_ny;
    float    nu;
};

double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

// Points for a grid step of lambda / 2D, a multiple of `mult`, at least two tiles.
int points(double f, double span, double d, int mult) {
    int n = int(std::ceil(2 * span / (SOUND / f / 2 / d))) + 1;
    return std::max((n + mult - 1) / mult, 2) * mult;
}

// Split the disc into 2^depth compact blocks: repeated median cut along the longer side.
void split(const Array& a, std::vector<int>::iterator lo, std::vector<int>::iterator hi, int depth,
           std::vector<int>::iterator base, std::vector<int>& first, std::vector<int>& count) {
    if (!depth) {
        first.push_back(int(lo - base));
        count.push_back(int(hi - lo));
        return;
    }
    auto range = [&](const std::vector<float>& v) {
        auto [mn, mx] = std::minmax_element(lo, hi, [&](int i, int j) { return v[i] < v[j]; });
        return v[*mx] - v[*mn];
    };
    const auto& v = range(a.x) >= range(a.y) ? a.x : a.y;
    std::stable_sort(lo, hi, [&](int i, int j) { return v[i] < v[j]; });
    auto mid = lo + (hi - lo) / 2;
    split(a, lo, mid, depth - 1, base, first, count);
    split(a, mid, hi, depth - 1, base, first, count);
}
}

Beamformer::Beamformer(const Array& a, const Settings& s, const std::string& calibration)
    : array(a), cfg(s), vk(new Vk(s.device)), correct(corrections(a.size(), calibration)) {
    if (cfg.snaps % 4 || cfg.snaps < 4 || cfg.snaps > MAX_SNAPS) fail("snapshots: 4 to 32, a multiple of 4");
    if (cfg.fp16 && !vk->fp16) fail(vk->name + " has no FP16 arithmetic and storage");
    if (cfg.exact_grid) cfg.two_stage = false;
    span_x = cfg.whole ? 1 : SPAN_X;
    span_y = cfg.whole ? 1 : SPAN_Y;
    const double d = array.diameter(), top = BIN_HI * BIN_HZ;
    out_nx = points(top, span_x, d, 1);
    out_ny = points(top, span_y, d, 1);
    // bins of one sixth of an octave share a grid, sized for the highest of them
    nx.resize(NBINS);
    ny.resize(NBINS);
    for (int b = NBINS - 1, group = -1, gx = 0, gy = 0; b >= 0; b--) {
        int g = int(std::floor(std::log2(double(b + BIN_LO) / BIN_LO) * 6));
        if (g != group) {
            group = g;
            int mult = cfg.two_stage ? TILE : 1;
            gx = points((b + BIN_LO) * BIN_HZ, span_x, d, mult);
            gy = points((b + BIN_LO) * BIN_HZ, span_y, d, mult);
        }
        nx[b] = cfg.exact_grid ? out_nx : gx;
        ny[b] = cfg.exact_grid ? out_ny : gy;
    }
    // half the sampling, over -1..1: fewer points than the map at every bin, so the buffers do
    wide_out = points(top, 1, d / 2, 1);
    wide_nx.resize(NBINS);
    for (int b = 0; b < NBINS; b++) {
        const int last = std::min(int(std::floor(BIN_LO * std::exp2((std::floor(std::log2(double(b + BIN_LO) / BIN_LO) * 6) + 1) / 6))) - BIN_LO, NBINS - 1);
        wide_nx[b] = points((std::max(last, b) + BIN_LO) * BIN_HZ, 1, d / 2, cfg.two_stage ? TILE : 1);
        wide_nx[b] = std::min(wide_nx[b], nx[b]);
    }
    wide_ny = wide_nx;
    for (int b = 0; b < NBINS; b++) wide_ny[b] = std::min(wide_ny[b], ny[b]);
    size_t zs = 0;
    for (int b = 0; b < NBINS; b++) {
        beam_points += size_t(nx[b]) * ny[b];
        zs += size_t(nx[b] / TILE) * (ny[b] / TILE) * (1 << BLOCK_DEPTH) * cfg.snaps * 2;   // reals
    }
    const size_t real = cfg.fp16 ? 2 : 4, n = array.size(), k = cfg.snaps;
    b_mics = vk->buffer(n * 16, Memory::Upload);
    b_snap = vk->buffer(NBINS * n * k * 2 * real, Memory::Upload);
    b_weight = vk->buffer(NBINS * k * 2 * 4, Memory::Upload);
    b_bins = vk->buffer(NBINS * sizeof(GpuBin), Memory::Upload);
    b_beam = vk->buffer(beam_points * 8, Memory::Device);
    b_z = vk->buffer(cfg.two_stage ? zs * real : 0, Memory::Device);
    b_blocks = vk->buffer((1 << BLOCK_DEPTH) * 16, Memory::Upload);
    b_out = vk->buffer(size_t(out_nx) * out_ny * 8, Memory::Device);
    r_out = vk->buffer(b_out.size, Memory::Readback);
    r_beam = vk->buffer(b_beam.size, Memory::Readback);
    const Buffer* bound[] = {&b_mics, &b_snap, &b_weight, &b_bins, &b_beam, &b_z, &b_blocks, &b_out};
    for (int i = 0; i < Vk::BINDINGS; i++) vk->bind(i, *bound[i]);
    const uint32_t groups = cfg.snaps / 4;
#define PIPE(name) vk->pipeline(cfg.fp16 ? name##16 : name##32, cfg.fp16 ? sizeof name##16 : sizeof name##32, groups)
    p_direct = PIPE(direct);
    p_blocks = PIPE(blocks);
    p_combine = PIPE(combine);
#undef PIPE
    p_resample = vk->pipeline(resample32, sizeof resample32, groups);
    set(cfg);
    reset_check();
    build(std::vector<bool>(n, false));
}

void Beamformer::set(const Settings& s) {
    cfg.band_lo = s.band_lo;
    cfg.band_hi = s.band_hi;
    cfg.focus = s.focus;
    cfg.check = s.check;
    lo = std::clamp(int(std::lround(s.band_lo / BIN_HZ)) - BIN_LO, 0, NBINS - 1);
    hi = std::clamp(int(std::lround(s.band_hi / BIN_HZ)) - BIN_LO + 1, lo + 1, NBINS);
    off.resize(NBINS);
    for (int b = 0; b < NBINS; b++) off[b] = taken(s.exclude, float((b + BIN_LO) * BIN_HZ), float(BIN_HZ));
    cfg.learn = s.learn;
    if (!s.learn) own_windows = 0;
}

void Beamformer::reset_check() {
    check_sum.assign(array.size(), 0);
    check_weight.assign(array.size(), 0);
    check_count = 0;
}

void Beamformer::build(const std::vector<bool>& dead) {
    geo = {};
    geo.dead = dead;
    for (int m = 0; m < array.size(); m++)
        if (!dead[m]) geo.channel.push_back(m);
    if (geo.channel.size() < (2 << BLOCK_DEPTH)) fail("too few live microphones");
    split(array, geo.channel.begin(), geo.channel.end(), BLOCK_DEPTH, geo.channel.begin(), geo.first, geo.count);
    auto* mic = static_cast<float*>(b_mics.map);
    for (size_t i = 0; i < geo.channel.size(); i++) {
        float x = array.x[geo.channel[i]], y = array.y[geo.channel[i]];
        float v[4] = {x, y, x * x + y * y, 0};
        memcpy(mic + 4 * i, v, sizeof v);
    }
    auto* blk = static_cast<float*>(b_blocks.map);
    for (size_t b = 0; b < geo.first.size(); b++) {
        float x = 0, y = 0;
        for (int i = geo.first[b]; i < geo.first[b] + geo.count[b]; i++) {
            x += array.x[geo.channel[i]] / geo.count[b];
            y += array.y[geo.channel[i]] / geo.count[b];
        }
        uint32_t range = uint32_t(geo.first[b]) | uint32_t(geo.count[b]) << 16;
        float v[4] = {x, y, x * x + y * y, 0};
        memcpy(v + 3, &range, 4);
        memcpy(blk + 4 * b, v, sizeof v);
    }
}

void Beamformer::process(const int16_t* window, const std::vector<bool>& dead, Result& out) {
    const double t0 = now();
    if (dead != geo.dead) build(dead);
    const int N = array.size(), n = int(geo.channel.size()), k = cfg.snaps;

    spec.resize(size_t(NBINS) * N * k);
    noise.assign(NBINS, 0);
    spectra(window, N, k, spec.data(), cfg.threads);
    out.spectrum.assign(NBINS, 0);
#pragma omp parallel for num_threads(cfg.threads)
    for (int b = 0; b < NBINS; b++) {
        float p = 0;
        for (int ch : geo.channel) {
            const cf c = correct[size_t(b) * N + ch];
            cf* x = &spec[(size_t(b) * N + ch) * k];
            for (int s = 0; s < k; s++) {
                x[s] *= c;
                p += std::norm(x[s]);
            }
        }
        out.spectrum[b] = p / float(n * k);
    }
    out.own.clear();
    out.learned = 0;
    if (cfg.learn) learn(out);
    // what is left out is silence from here on: no beams, no noise, no levels
    for (int b = 0; b < NBINS; b++)
        if (off[b]) std::fill_n(&spec[size_t(b) * N * k], size_t(N) * k, cf(0));
    out.left_out = float(std::count(off.begin() + lo, off.begin() + hi, true)) / float(hi - lo);

    auto* bins = static_cast<GpuBin*>(b_bins.map);
    auto* weight = static_cast<float*>(b_weight.map);
    std::vector<cf>    u(size_t(NBINS) * n * k);
    std::vector<float> lambda(size_t(NBINS) * k);
#pragma omp parallel num_threads(cfg.threads)
    {
        std::vector<cf> x(size_t(n) * k);
#pragma omp for schedule(dynamic, 4)
        for (int b = lo; b < hi; b++) {
            for (int i = 0; i < n; i++)
                memcpy(&x[size_t(i) * k], &spec[(size_t(b) * N + geo.channel[i]) * k], k * sizeof(cf));
            float* l = &lambda[size_t(b) * k];
            cf* ub = &u[size_t(b) * n * k];
            eigen_snapshots(x.data(), n, k, l, ub);
            // the median eigenvalue: sources, however loud, take only a few of the k
            std::vector<float> sorted(l, l + k);
            std::nth_element(sorted.begin(), sorted.begin() + k / 2, sorted.end());
            noise[b] = sorted[k / 2] * k / n;
            float max = 1e-30f, trace = 0;
            for (int i = 0; i < k; i++) { max = std::max(max, l[i]); trace += l[i]; }
            bins[b].trace = trace;
            bins[b].func_scale = max / n;
            for (int i = 0; i < k; i++) {
                weight[size_t(b) * 2 * k + i] = l[i];
                weight[size_t(b) * 2 * k + k + i] = l[i] > 1e-6f * max ? std::pow(l[i] / max, 1 / cfg.nu) : 0;
            }
            // [mic][group]{re[4], im[4]}
            const size_t base = size_t(b) * n * k * 2;
            for (int m = 0; m < n; m++)
                for (int c = 0; c < k; c++) {
                    size_t at = base + size_t(m) * k * 2 + (c / 4) * 8 + c % 4;
                    if (cfg.fp16) {
                        auto* d = static_cast<_Float16*>(b_snap.map);
                        d[at] = _Float16(ub[m * k + c].real());
                        d[at + 4] = _Float16(ub[m * k + c].imag());
                    } else {
                        auto* d = static_cast<float*>(b_snap.map);
                        d[at] = ub[m * k + c].real();
                        d[at + 4] = ub[m * k + c].imag();
                    }
                }
        }
    }
    const double t1 = now();

    double mac = 0;
    const float inv_focus = cfg.focus > 0 ? 1 / cfg.focus : 0;
    const std::vector<double> times = beams(nx, ny, span_x, span_y, out_nx, out_ny, inv_focus, cfg.check, &mac);
    out.gpu_beam_s = times[0];
    out.gpu_s = times[0] + times[1];
    out.bin0_hz = float(BIN_LO * BIN_HZ);
    out.bin_hz = float(BIN_HZ);
    out.band_lo = float((lo + BIN_LO) * BIN_HZ);
    out.band_hi = float((hi - 1 + BIN_LO) * BIN_HZ);

    out.nx = out_nx;
    out.ny = out_ny;
    out.span_x = span_x;
    out.span_y = span_y;
    out.levels.resize(size_t(out_nx) * out_ny);
    out.functional.resize(out.levels.size());
    const float* r = static_cast<const float*>(r_out.map);
    for (size_t i = 0; i < out.levels.size(); i++) {
        out.levels[i] = r[2 * i];
        out.functional[i] = r[2 * i + 1];
    }
    out.agreement.clear();
    out.check_bins = 0;
    if (cfg.check) self_check(u, lambda, out);
    wide_levels.clear();
    if (!cfg.whole && maps++ % WIDE_EVERY == 0) {
        // focused at 1 m, whatever the map's focus: the least lost from 0.5 m to far
        const std::vector<double> wide = beams(wide_nx, wide_ny, 1, 1, wide_out, wide_out, 1, false, &mac);
        out.gpu_s += wide[0] + wide[1];
        const float* w = static_cast<const float*>(r_out.map);
        wide_levels.resize(size_t(wide_out) * wide_out);
        wide_functional.resize(wide_levels.size());
        for (size_t i = 0; i < wide_levels.size(); i++) {
            wide_levels[i] = w[2 * i];
            wide_functional[i] = w[2 * i + 1];
        }
    }
    out.gmac = mac / 1e9;
    out.cpu_s = t1 - t0;
}

std::vector<double> Beamformer::beams(const std::vector<int>& nx, const std::vector<int>& ny, float span_x,
                                      float span_y, int out_nx, int out_ny, float inv_focus, bool keep,
                                      double* mac) {
    const int n = int(geo.channel.size()), k = cfg.snaps, groups = k / 4;
    auto* bins = static_cast<GpuBin*>(b_bins.map);
    uint32_t offset = 0, zoffset = 0;
    for (int b = lo; b < hi; b++) {
        bins[b].k = float(2 * M_PI * (b + BIN_LO) * BIN_HZ / SOUND);
        bins[b].nx = nx[b];
        bins[b].ny = ny[b];
        bins[b].out_offset = offset;
        bins[b].z_offset = zoffset;
        offset += nx[b] * ny[b];
        zoffset += (nx[b] / TILE) * (ny[b] / TILE) * int(geo.first.size()) * groups * 2;
    }
    Push pc{0, 0, inv_focus, span_x, span_y, uint32_t(n), uint32_t(geo.first.size()),
            TILE, uint32_t(out_nx), uint32_t(out_ny), cfg.nu};
    vk->begin();
    auto each = [&](VkPipeline p, auto invocations) {
        for (int b = lo; b < hi; b++) {
            pc.bin = b;
            vk->dispatch(p, &pc, sizeof pc, invocations(b));
        }
        vk->barrier();
    };
    const uint32_t nb = uint32_t(geo.first.size());
    for (int b = lo; b < hi; b++) {
        double fine = double(nx[b]) * ny[b];
        *mac += 4 * k * (cfg.two_stage ? fine / (TILE * TILE) * n + fine * nb : fine * n);
    }
    if (cfg.two_stage) {
        each(p_blocks, [&](int b) { return uint32_t(nx[b] / TILE) * (ny[b] / TILE) * nb; });
        each(p_combine, [&](int b) { return uint32_t(nx[b]) * ny[b]; });
    } else
        each(p_direct, [&](int b) { return uint32_t(nx[b]) * ny[b]; });
    vk->stamp();
    pc.bin = lo;
    pc.bin_end = hi;
    vk->dispatch(p_resample, &pc, sizeof pc, uint32_t(out_nx) * out_ny);
    vk->barrier();
    vk->copy(b_out, r_out, size_t(out_nx) * out_ny * 8);
    if (keep) vk->copy(b_beam, r_beam, size_t(offset) * 8);
    return vk->run();
}

// In every bin where one eigenvector dominates, find that bin's peak and compare each
// microphone's phase with the one a source there would give. A swapped, inverted or badly placed
// channel disagrees; a source straight ahead cannot show a swap.
void Beamformer::self_check(const std::vector<cf>& u, const std::vector<float>& lambda, Result& out) {
    const int n = int(geo.channel.size()), k = cfg.snaps;
    const auto* bins = static_cast<const GpuBin*>(b_bins.map);
    const float* beam = static_cast<const float*>(r_beam.map);
    const float invz = cfg.focus > 0 ? 1 / cfg.focus : 0;
    for (int b = lo; b < hi; b++) {
        const float* l = &lambda[size_t(b) * k];
        const int top = int(std::max_element(l, l + k) - l);
        if (!(l[top] > 0.6f * bins[b].trace) || (b + BIN_LO) * BIN_HZ < 10e3) continue;
        const float* p = beam + 2 * size_t(bins[b].out_offset);
        const int w = nx[b], h = ny[b];
        int best = 0;
        for (int i = 1; i < w * h; i++)
            if (p[2 * i] > p[2 * best]) best = i;
        int ix = best % w, iy = best / w;
        auto vertex = [&](float a, float c, float d) {      // of the parabola through 3 samples
            float q = a - 2 * c + d;
            return q < 0 ? std::clamp(0.5f * (a - d) / q, -0.5f, 0.5f) : 0.f;
        };
        float fx = float(ix), fy = float(iy);
        if (ix > 0 && ix < w - 1) fx += vertex(p[2 * (best - 1)], p[2 * best], p[2 * (best + 1)]);
        if (iy > 0 && iy < h - 1) fy += vertex(p[2 * (best - w)], p[2 * best], p[2 * (best + w)]);
        const float ux = span_x * (2 * fx / (w - 1) - 1), uy = span_y * (2 * fy / (h - 1) - 1);
        // whatever the map's focus, the phases are compared at the distance that fits them best
        std::vector<cf> r(n), tried(n);
        cf sum = 0;
        float total = 0;
        for (int f = -1; f <= int(std::size(SWEEP)); f++) {
            const float z = f < 0 ? invz : f == 0 ? 0 : 1 / SWEEP[f - 1];
            cf s = 0;
            float t = 0;
            for (int i = 0; i < n; i++) {
                const float x = array.x[geo.channel[i]], y = array.y[geo.channel[i]];
                const float p2 = x * x + y * y, pu = x * ux + y * uy;
                const float path = (p2 * z - 2 * pu) / (std::sqrt(1 - 2 * pu * z + p2 * z * z) + 1);
                tried[i] = u[(size_t(b) * n + i) * k + top] * std::polar(1.f, bins[b].k * path);
                s += tried[i];
                t += std::abs(tried[i]);
            }
            if (std::abs(s) > std::abs(sum)) {
                r.swap(tried);
                sum = s;
                total = t;
            }
        }
        if (!(std::abs(sum) > 0.9f * total)) continue;     // not one source, or too blurred to tell
        const float share = l[top] / bins[b].trace;
        for (int i = 0; i < n; i++) {
            float mag = std::abs(r[i]) * std::abs(sum);
            if (mag <= 0) continue;
            check_sum[geo.channel[i]] += share * (r[i] * std::conj(sum)).real() / mag;
            check_weight[geo.channel[i]] += share;
        }
        check_count++;
    }
    out.check_bins = check_count;
    out.agreement.assign(array.size(), 1);
    for (int m = 0; m < array.size(); m++)
        if (check_weight[m] > 8) out.agreement[m] = check_sum[m] / check_weight[m];
}
