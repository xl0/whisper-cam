// SPDX-License-Identifier: MIT
// One window of samples in, two maps out. Everything about grids, groups and blocks is in here.
#pragma once
#include <memory>
#include <string>
#include <vector>
#include "array.h"
#include "dsp.h"
#include "engine.h"
#include "vk.h"

class Beamformer {
public:
    Beamformer(const Array& array, const Settings& s, const std::string& calibration);
    // window: WINDOW samples x array.size() channels. dead: channels to leave out.
    void process(const int16_t* window, const std::vector<bool>& dead, Result& out);
    void set(const Settings& s);                 // band, focus, check, exclude, learn
    // Fill r.sources and r.threshold from r's maps and the last window processed. focus: metres to
    // try for each source, 0 = far. window: the samples of that window, for the reflections.
    void find_sources(Result& r, const std::vector<float>& focus, const int16_t* window);
    // The next window has nothing to do with the last: look outside the map again.
    void forget() { maps = 0; outside.clear(); }
    const Settings& settings() const { return cfg; }
    const std::string& device() const { return vk->name; }
    void reset_check();

private:
    struct Geometry {                            // of the live channels, grouped by block
        std::vector<bool>  dead;
        std::vector<int>   channel;              // live channel numbers in block order
        std::vector<int>   first, count;         // blocks
    };
    void build(const std::vector<bool>& dead);
    // The beams of every bin of the band, summed into two maps at out_nx x out_ny, into r_out.
    // Returns the GPU seconds of the beams and of the rest.
    std::vector<double> beams(const std::vector<int>& nx, const std::vector<int>& ny, float span_x, float span_y,
                              int out_nx, int out_ny, float inv_focus, bool keep, double* mac);
    void find_echoes(std::vector<Peak>& sources, const int16_t* window) const;
    void learn(Result& out);                     // the camera's own lines, from `spec`
    void self_check(const std::vector<cf>& u, const std::vector<float>& lambda, Result& out);

    Array    array;
    Settings cfg;
    std::unique_ptr<Vk> vk;
    std::vector<std::complex<float>> correct;
    std::vector<int> nx, ny;                     // per bin
    // The same for the whole half space, on a grid twice as coarse, to find what is outside the map
    std::vector<int>   wide_nx, wide_ny;
    int                wide_out = 0;             // points each way of its output grid
    std::vector<float> wide_levels, wide_functional;   // filled: not yet looked at
    std::vector<Peak>  outside;                  // the sources found there last time
    int                maps = 0;
    float    span_x, span_y;                   // of the map, direction cosines
    int      out_nx, out_ny;
    Geometry geo;
    int      lo = 0, hi = NBINS;               // the band, in bins
    Buffer   b_mics, b_snap, b_weight, b_bins, b_beam, b_z, b_blocks, b_out, r_out, r_beam;
    VkPipeline p_direct, p_blocks, p_combine, p_resample;
    std::vector<cf>    spec;                     // calibrated, of the last window
    std::vector<float> noise;                    // per bin: the power of one microphone's noise
    std::vector<bool>  off;                      // per bin: left out
    // Learning: per bin the strongest OWN_KEPT eigenvectors of the covariance summed over all windows, times
    // the root of their eigenvalues ([bin][mic][vector]), and the sum of its trace.
    std::vector<cf>    own_sum;
    std::vector<double> own_trace;
    std::vector<int>   own_channels;             // the live ones they are of
    int                own_windows = 0;
    std::vector<Slice> own;                      // the last proposal
    std::vector<float> check_sum, check_weight;
    size_t   beam_points = 0;
    int      check_count = 0;                  // bins the self-check has used
};
