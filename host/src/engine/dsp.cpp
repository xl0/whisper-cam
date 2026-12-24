// SPDX-License-Identifier: MIT
#include "dsp.h"
#include <algorithm>
#include <cmath>
#include <cstring>

namespace {
// Radix-2 FFT of L complex series at once, stored re[NFFT][L]: the inner loop vectorises.
struct Fft {
    float wr[NFFT / 2], wi[NFFT / 2], win[NFFT], scale;
    int   rev[NFFT];
    Fft() {
        for (int i = 0; i < NFFT / 2; i++) {
            wr[i] = float(std::cos(2 * M_PI * i / NFFT));
            wi[i] = float(-std::sin(2 * M_PI * i / NFFT));
        }
        double sq = 0;
        for (int i = 0; i < NFFT; i++) {
            win[i] = float(0.5 - 0.5 * std::cos(2 * M_PI * i / NFFT));
            sq += double(win[i]) * win[i];
            int r = 0;
            for (int b = 0; (1 << b) < NFFT; b++) r = r << 1 | (i >> b & 1);
            rev[i] = r;
        }
        scale = float(std::sqrt(2.0 / (NFFT * sq)) / 32768.0);
    }
    void run(float* re, float* im, int L) const {      // input in bit-reversed order
        for (int half = 1; half < NFFT; half *= 2)
            for (int i = 0; i < NFFT; i += 2 * half)
                for (int j = 0; j < half; j++) {
                    const float c = wr[j * (NFFT / 2 / half)], s = wi[j * (NFFT / 2 / half)];
                    float* __restrict ar = re + size_t(i + j) * L;
                    float* __restrict ai = im + size_t(i + j) * L;
                    float* __restrict br = re + size_t(i + j + half) * L;
                    float* __restrict bi = im + size_t(i + j + half) * L;
#pragma GCC ivdep
                    for (int l = 0; l < L; l++) {
                        float tr = br[l] * c - bi[l] * s, ti = br[l] * s + bi[l] * c;
                        br[l] = ar[l] - tr; bi[l] = ai[l] - ti;
                        ar[l] += tr;        ai[l] += ti;
                    }
                }
    }
};
}

static const Fft& tables() {
    static const Fft fft;
    return fft;
}

void power(const float* x, float* out) {
    const Fft& fft = tables();
    float re[NFFT], im[NFFT] = {};
    for (int t = 0; t < NFFT; t++) re[fft.rev[t]] = fft.win[t] * fft.scale * 32768 * x[t];
    fft.run(re, im, 1);
    for (int b = 0; b < NBINS; b++) out[b] = re[b + BIN_LO] * re[b + BIN_LO] + im[b + BIN_LO] * im[b + BIN_LO];
}

void spectra(const int16_t* window, int channels, int snaps, cf* out, int threads) {
    const Fft& fft = tables();
    const int L = (channels + 1) / 2;      // two real channels per complex series
#pragma omp parallel num_threads(threads)
    {
        std::vector<float> re(size_t(NFFT) * L), im(size_t(NFFT) * L);
#pragma omp for
        for (int s = 0; s < snaps; s++) {
            const int16_t* x = window + size_t(s * (WINDOW - NFFT) / std::max(snaps - 1, 1)) * channels;
            for (int t = 0; t < NFFT; t++) {
                const int16_t* row = x + size_t(t) * channels;
                float* r = &re[size_t(fft.rev[t]) * L];
                float* i = &im[size_t(fft.rev[t]) * L];
                const float w = fft.win[t] * fft.scale;
                for (int l = 0; l < channels / 2; l++) { r[l] = w * row[2 * l]; i[l] = w * row[2 * l + 1]; }
                if (channels & 1) { r[L - 1] = w * row[channels - 1]; i[L - 1] = 0; }
            }
            fft.run(re.data(), im.data(), L);
            for (int b = 0; b < NBINS; b++) {
                const int k = b + BIN_LO;
                cf* o = out + size_t(b) * channels * snaps + s;
                for (int l = 0; l < L; l++) {
                    cf z(re[size_t(k) * L + l], im[size_t(k) * L + l]);
                    cf c(re[size_t(NFFT - k) * L + l], -im[size_t(NFFT - k) * L + l]);
                    o[size_t(2 * l) * snaps] = 0.5f * (z + c);
                    if (2 * l + 1 < channels) o[size_t(2 * l + 1) * snaps] = cf(0, -0.5f) * (z - c);
                }
            }
        }
    }
}

void eigen_snapshots(const cf* x, int n, int k, float* lambda, cf* u) {
    // split real and imaginary parts, one column after another: vectorisable
    std::vector<float> xr(size_t(n) * k), xi(size_t(n) * k);
    for (int m = 0; m < n; m++)
        for (int s = 0; s < k; s++) {
            xr[size_t(s) * n + m] = x[m * k + s].real();
            xi[size_t(s) * n + m] = x[m * k + s].imag();
        }
    cf a[MAX_SNAPS][MAX_SNAPS], v[MAX_SNAPS][MAX_SNAPS];
    for (int i = 0; i < k; i++)
        for (int j = i; j < k; j++) {
            const float *ar = &xr[size_t(i) * n], *ai = &xi[size_t(i) * n];
            const float *br = &xr[size_t(j) * n], *bi = &xi[size_t(j) * n];
            float re = 0, im = 0;
#pragma omp simd reduction(+ : re, im)
            for (int m = 0; m < n; m++) {
                re += ar[m] * br[m] + ai[m] * bi[m];
                im += ar[m] * bi[m] - ai[m] * br[m];
            }
            a[i][j] = cf(re, im) / float(k);
            a[j][i] = std::conj(a[i][j]);
        }
    for (int i = 0; i < k; i++)
        for (int j = 0; j < k; j++) v[i][j] = i == j;

    float trace = 0;
    for (int i = 0; i < k; i++) trace += a[i][i].real();
    const float tiny = 1e-6f * trace / k;
    for (int sweep = 0; sweep < 12; sweep++) {             // cyclic Jacobi, Hermitian
        bool done = true;
        for (int p = 0; p < k - 1; p++)
            for (int q = p + 1; q < k; q++) {
                const float g = std::abs(a[p][q]);
                if (g <= tiny) continue;
                done = false;
                const float tau = (a[q][q].real() - a[p][p].real()) / (2 * g);
                const float t = std::copysign(1.f, tau) / (std::fabs(tau) + std::sqrt(1 + tau * tau));
                const float c = 1 / std::sqrt(1 + t * t), s = t * c;
                const cf ph = a[p][q] / g;
                const float sr = s * ph.real(), si = s * ph.imag(), cr = c * ph.real(), ci = c * ph.imag();
                // columns p, q of a and v times J; then rows of a times J^H
                auto cols = [&](cf (*mat)[MAX_SNAPS]) {
                    for (int i = 0; i < k; i++) {
                        const float pr = mat[i][p].real(), pi = mat[i][p].imag();
                        const float qr = mat[i][q].real(), qi = mat[i][q].imag();
                        mat[i][p] = cf(c * pr - (sr * qr + si * qi), c * pi - (sr * qi - si * qr));
                        mat[i][q] = cf(s * pr + (cr * qr + ci * qi), s * pi + (cr * qi - ci * qr));
                    }
                };
                cols(a);
                cols(v);
                for (int i = 0; i < k; i++) {
                    const float pr = a[p][i].real(), pi = a[p][i].imag();
                    const float qr = a[q][i].real(), qi = a[q][i].imag();
                    a[p][i] = cf(c * pr - (sr * qr - si * qi), c * pi - (sr * qi + si * qr));
                    a[q][i] = cf(s * pr + (cr * qr - ci * qi), s * pi + (cr * qi + ci * qr));
                }
                a[p][q] = a[q][p] = 0;
            }
        if (done) break;
    }

    std::vector<float> ur(n), ui(n);
    for (int i = 0; i < k; i++) {
        lambda[i] = std::max(a[i][i].real(), 0.f);
        std::fill(ur.begin(), ur.end(), 0.f);
        std::fill(ui.begin(), ui.end(), 0.f);
        const float norm = lambda[i] > 1e-6f * trace / k ? 1 / std::sqrt(k * lambda[i]) : 0;
        for (int j = 0; j < k; j++) {
            const float vr = v[j][i].real() * norm, vi = v[j][i].imag() * norm;
            const float *cr = &xr[size_t(j) * n], *ci = &xi[size_t(j) * n];
#pragma omp simd
            for (int m = 0; m < n; m++) {
                ur[m] += cr[m] * vr - ci[m] * vi;
                ui[m] += cr[m] * vi + ci[m] * vr;
            }
        }
        for (int m = 0; m < n; m++) u[m * k + i] = cf(ur[m], ui[m]);
    }
}
