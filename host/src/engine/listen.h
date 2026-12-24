// SPDX-License-Identifier: MIT
// One beam as sound: delay-and-sum with fractional delays and calibration, a band of it shifted
// down and resampled to 48 kHz, gain. Also the beam's spectrum.
#pragma once
#include <complex>
#include <vector>
#include "array.h"
#include "engine.h"

class Listener {
public:
    static constexpr int STEP = 5;               // input samples per output sample
    static constexpr int BLOCK = 1200;           // input samples per process(): 5 ms
    static constexpr int LOWPASS = 481;          // taps of the band filter
    static constexpr int TAPS = 16, CENTRE = 64; // of each channel's delay filter; delay of the beam
    // input samples that process() needs before its block
    static constexpr int BEFORE = LOWPASS - 1 + CENTRE + 64;
    // of the output behind the input, in input samples
    static constexpr int DELAY = CENTRE + LOWPASS / 2;

    Listener(const Array& a, const std::string& calibration);
    // Takes effect over the next block, crossfaded.
    void set(const Listen& l, const std::vector<bool>& dead);
    // x: interleaved samples [start - BEFORE, start + BLOCK), start = index of the block's first.
    // Appends BLOCK / STEP samples at 48 kHz.
    void process(const int16_t* x, uint64_t start, std::vector<float>& out);
    void reset();                                // the next block does not follow the last
    Heard heard() const;

private:
    struct Voice {                               // everything one set of parameters needs
        Listen l;
        std::vector<int>   channel, shift;       // live channels, and each one's integer delay
        std::vector<float> taps;                 // [channel][TAPS], sum of channels included
        std::vector<float> band_re, band_im;     // complex band-pass, oldest sample's tap first
        std::vector<float> sum;                  // the beam: LOWPASS - 1 old samples, then BLOCK
    };
    void sum(Voice& v, int from);                // the beam from `from` to BLOCK, out of planar
    void shift_down(const Voice& v, uint64_t start, float* out) const;

    Array array;
    std::vector<std::complex<float>> correct;    // per bin and channel
    Voice now, next;
    bool  have = false, pending = false, broken = true;
    std::vector<float> planar;                   // [channel][BEFORE + BLOCK], kept from block to block
    std::vector<float> spec, frame;              // averaged power per bin, samples waiting for an FFT
    float  gain = 0;
    std::vector<float> rms, peak;                // of the last blocks, for the gain
    size_t blocks = 0;
    double seconds = 0, audio = 0;               // spent and made
};
