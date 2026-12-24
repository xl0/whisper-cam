// SPDX-License-Identifier: MIT
// CPU side of a map: windowed FFTs of all channels, and per bin the eigen-decomposition of the
// snapshots' Gram matrix.
#pragma once
#include <complex>
#include <cstdint>
#include <vector>
#include "common.h"

constexpr int MAX_SNAPS = 32;
using cf = std::complex<float>;

// window: WINDOW samples x channels, interleaved. out[(bin*channels + ch)*snaps + s], bins
// BIN_LO..BIN_HI, scaled so that the powers of all bins sum to the signal's mean square re full
// scale (int16). Snapshots are spread evenly over the window, Hann weighted.
void spectra(const int16_t* window, int channels, int snaps, cf* out, int threads);

// Power per bin BIN_LO..BIN_HI of one Hann weighted frame of NFFT samples, scaled as above.
void power(const float* x, float* out);

// x: n mics x k snapshots, x[m*k + s]. Eigen-decomposition of x x^H / k through its k x k Gram
// matrix: lambda[i], and u[m*k + i] = the unit eigenvector i (zero where lambda is nil).
void eigen_snapshots(const cf* x, int n, int k, float* lambda, cf* u);
