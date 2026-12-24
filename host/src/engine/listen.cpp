// SPDX-License-Identifier: MIT
#include "listen.h"
#include <algorithm>
#include <cmath>
#include "dsp.h"
#include "platform.h"

namespace {
constexpr int   OUT = Listener::BLOCK / Listener::STEP;
constexpr int   HELD = 400;                  // blocks the gain looks back: 2 s
constexpr float TARGET = 0.1f;               // rms of the automatic gain: -20 dBFS
constexpr float CEILING = 0.9f, MOST = 1e4f; // peak; largest gain, 80 dB
constexpr float RISE = 1.00577f;             // per block: 10 dB/s
constexpr float AUDIBLE = 22000;             // highest frequency of the output

double bessel(double x) {                    // I0
    double sum = 1, term = 1;
    for (int k = 1; k < 30; k++) {
        term *= x * x / (4.0 * k * k);
        sum += term;
    }
    return sum;
}
// Kaiser window at u in -1..1.
double kaiser(double u, double beta) { return std::fabs(u) < 1 ? bessel(beta * std::sqrt(1 - u * u)) / bessel(beta) : 0; }
}

Listener::Listener(const Array& a, const std::string& calibration)
    : array(a), correct(corrections(a.size(), calibration)), planar(size_t(a.size()) * (BEFORE + BLOCK)),
      spec(NBINS, 0), rms(HELD, 0), peak(HELD, 0) {}

void Listener::reset() {
    broken = true;
    frame.clear();
}

void Listener::set(const Listen& want, const std::vector<bool>& dead) {
    Voice v;
    v.l = want;
    Listen& l = v.l;
    l.band_lo = std::clamp(l.band_lo, 100.f, 110000.f);
    if (l.carrier < 0) l.carrier = l.band_lo > 20000 ? l.band_lo - 300 : 0;
    l.carrier = std::min(l.carrier, l.band_lo);
    l.band_hi = std::max(std::min({l.band_hi, l.carrier + AUDIBLE, 110000.f}), l.band_lo + 100);

    const int N = array.size();
    for (int c = 0; c < N; c++)
        if (!dead[c]) v.channel.push_back(c);
    const int n = int(v.channel.size());
    if (!n) fail("no live microphones");
    v.shift.resize(n);
    v.taps.resize(size_t(n) * TAPS);
    // the source, metres; the beam's direction if far
    const float uz = std::sqrt(std::max(0.f, 1 - l.ux * l.ux - l.uy * l.uy));
#pragma omp parallel for num_threads(2)
    for (int i = 0; i < n; i++) {
        const int c = v.channel[i];
        const double x = array.x[c], y = array.y[c], d = l.distance;
        // how much longer the path to this microphone is than to the array's centre
        const double path = d > 0 ? std::sqrt((d * l.ux - x) * (d * l.ux - x) + (d * l.uy - y) * (d * l.uy - y) +
                                              d * uz * d * uz) - d
                                  : -(x * l.ux + y * l.uy);
        // delay it by this much: later arrivals by less
        const double delay = CENTRE - path / SOUND * FS;
        const int first = int(std::floor(delay)) - (TAPS / 2 - 1);
        v.shift[i] = first;
        for (int k = 0; k < TAPS; k++) {
            // the filter's impulse response is the inverse transform of correction x delay, over the
            // calibration's bins (held beyond their ends) and on to 0 and half the sampling rate
            const double t = first + k - delay;
            const std::complex<double> step = std::polar(1.0, 2 * M_PI * t / NFFT);
            std::complex<double> z = 1;
            double s = 0;
            for (int f = 0; f <= NFFT / 2; f++, z *= step) {
                const int b = std::clamp(f - BIN_LO, 0, NBINS - 1);
                std::complex<double> h(correct[size_t(b) * N + c]);
                if (f == 0 || f == NFFT / 2) h = h.real();
                s += (f == 0 || f == NFFT / 2 ? 1 : 2) * (h * z).real();
            }
            // within 0.6 % of the delay wanted up to 100 kHz
            v.taps[size_t(i) * TAPS + k] = float(s / NFFT * kaiser(t / (TAPS / 2), 4) / n);
        }
    }
    const double centre = 0.5 * (l.band_lo + l.band_hi) / FS, half = 0.5 * (l.band_hi - l.band_lo) / FS;
    v.band_re.resize(LOWPASS);
    v.band_im.resize(LOWPASS);
    for (int k = 0; k < LOWPASS; k++) {
        const int m = k - LOWPASS / 2;
        const double h = (m ? std::sin(2 * M_PI * half * m) / (M_PI * m) : 2 * half) *
                         kaiser(double(m) / (LOWPASS / 2 + 1), 6);
        v.band_re[LOWPASS - 1 - k] = float(h * std::cos(2 * M_PI * centre * m));
        v.band_im[LOWPASS - 1 - k] = float(h * std::sin(2 * M_PI * centre * m));
    }
    v.sum.assign(LOWPASS - 1 + BLOCK, 0);
    next = std::move(v);
    pending = true;
}

void Listener::sum(Voice& v, int from) {
    float* const out = v.sum.data() + LOWPASS - 1;
    std::fill(out + from, out + BLOCK, 0.f);
    const int len = BEFORE + BLOCK;
    for (size_t i = 0; i < v.channel.size(); i++) {
        const float* x = &planar[size_t(v.channel[i]) * len] + BEFORE - v.shift[i];
        const float* h = &v.taps[i * TAPS];
        for (int k = 0; k < TAPS; k += 4) {
            const float *a = x - k, *b = x - k - 1, *c = x - k - 2, *d = x - k - 3;
#pragma omp simd
            for (int t = from; t < BLOCK; t++)
                out[t] += h[k] * a[t] + h[k + 1] * b[t] + h[k + 2] * c[t] + h[k + 3] * d[t];
        }
    }
}

// The band of the beam, carrier taken off: every STEP'th sample. Phases count from sample 0.
void Listener::shift_down(const Voice& v, uint64_t start, float* out) const {
    for (int j = 0; j < OUT; j++) {
        const float* y = v.sum.data() + j * STEP;       // the oldest of LOWPASS samples
        float re = 0, im = 0;
#pragma omp simd reduction(+ : re, im)
        for (int k = 0; k < LOWPASS; k++) {
            re += v.band_re[k] * y[k];
            im += v.band_im[k] * y[k];
        }
        const double turns = double(v.l.carrier) / FS * double(start + uint64_t(j) * STEP);
        const float p = float(2 * M_PI * (turns - std::floor(turns)));
        out[j] = 2 * (re * std::cos(p) + im * std::sin(p));
    }
}

void Listener::process(const int16_t* x, uint64_t start, std::vector<float>& out) {
    const double t0 = thread_seconds();
    const int N = array.size(), len = BEFORE + BLOCK, old = LOWPASS - 1;
    // one channel after another; only the new samples if the old ones are there, a few at a time
    // to stay in the cache
    const int kept = broken || !have ? 0 : BEFORE;
    if (kept)
        for (int c = 0; c < N; c++)
            std::copy_n(&planar[size_t(c) * len + BLOCK], BEFORE, &planar[size_t(c) * len]);
    for (int first = kept; first < len; first += 32)
        for (int c = 0; c < N; c++) {
            float* p = &planar[size_t(c) * len];
            for (int t = first; t < std::min(first + 32, len); t++) p[t] = x[size_t(t) * N + c] / 32768.f;
        }
    // a voice starts with its past computed too; one that goes on keeps its own
    float a[OUT], b[OUT];
    if (!have) {
        now = std::move(next);
        pending = false;
        have = broken = true;
    }
    if (broken) sum(now, -old);
    else {
        std::copy(now.sum.end() - old, now.sum.end(), now.sum.begin());
        sum(now, 0);
    }
    broken = false;
    shift_down(now, start, a);
    if (pending) {
        sum(next, -old);
        shift_down(next, start, b);
        for (int j = 0; j < OUT; j++) {
            const float w = 0.5f - 0.5f * std::cos(float(M_PI) * (j + 0.5f) / OUT);
            a[j] += w * (b[j] - a[j]);
        }
        now = std::move(next);
        pending = false;
    }

    // spectrum of the beam: Hann frames of NFFT, averaged over about 0.2 s
    frame.insert(frame.end(), now.sum.begin() + old, now.sum.end());
    size_t at = 0;
    for (; at + NFFT <= frame.size(); at += NFFT / 2) {
        float p[NBINS];
        power(&frame[at], p);
        for (int k = 0; k < NBINS; k++) spec[k] += 0.01f * (p[k] - spec[k]);
    }
    frame.erase(frame.begin(), frame.begin() + at);

    // Gain: set by the loudest of the last 2 s, so that it stands still through pauses and pulses;
    // down at once, up slowly.
    float sq = 0, top = 0;
    for (float s : a) sq += s * s, top = std::max(top, std::fabs(s));
    rms[blocks % HELD] = std::sqrt(sq / OUT);
    peak[blocks % HELD] = top;
    blocks++;
    float want = std::min({MOST, TARGET / (*std::max_element(rms.begin(), rms.end()) + 1e-12f),
                           CEILING / (*std::max_element(peak.begin(), peak.end()) + 1e-12f)});
    if (!std::isnan(now.l.gain_db)) want = std::pow(10.f, now.l.gain_db / 20);
    else if (gain > 0) want = std::min(want, gain * RISE);
    const float from = gain > 0 ? gain : want;
    const int ramp = want < from ? 48 : OUT;       // 1 ms down, the block up
    gain = want;
    for (int j = 0; j < OUT; j++) {
        const float g = from + (want - from) * std::min(1.f, float(j + 1) / ramp);
        out.push_back(std::clamp(g * a[j], -1.f, 1.f));
    }
    seconds += thread_seconds() - t0;
    audio += double(BLOCK) / FS;
}

Heard Listener::heard() const {
    Heard h;
    h.spectrum = spec;
    h.gain_db = gain > 0 ? 20 * std::log10(gain) : 0;
    h.used = now.l;
    h.load = audio > 0 ? seconds / audio : 0;
    return h;
}
