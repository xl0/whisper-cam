// SPDX-License-Identifier: MIT
// The engine's whole interface: capture (or playback), calibration, beamforming and recording.
// No window system, no SDL, its own Vulkan device; results are copied out. Clients: the viewer
// and the headless commands in ../app/.
#pragma once
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

// A range of the spectrum, Hz. It stands for every bin that it touches.
struct Slice {
    float lo, hi;
    bool operator==(const Slice& s) const { return lo == s.lo && hi == s.hi; }
};
// Does one of the slices touch the bin at hz, bin_hz wide?
inline bool taken(const std::vector<Slice>& slices, float hz, float bin_hz) {
    for (const Slice& s : slices)
        if (s.lo < hz + bin_hz / 2 && s.hi > hz - bin_hz / 2) return true;
    return false;
}
// Kept as lines "lo_hz,hi_hz", # for comments. load_slices() fails if there is no such file.
std::vector<Slice> load_slices(const std::string& path);
void save_slices(const std::string& path, const std::vector<Slice>& slices);

struct Settings {
    bool  two_stage = true;
    bool  exact_grid = false;     // every bin on the output grid: the reference, slow
    bool  fp16 = false;
    int   snaps = 20;             // per bin and map; 4 to 32, a multiple of 4
    // Seconds of the stream kept in memory for freeze() and for record()'s `before`; 0 = none.
    // 100 MB/s with 208 microphones, 61 with 128.
    float history = 0;
    float band_lo = 2000, band_hi = 100000;   // Hz
    float focus = -1;             // metres; 0 = far field; < 0 = automatic (see SWEEP)
    float nu = 4;                 // exponent of the functional map
    bool  check = false;          // run the microphone self-check (reads all beams back)
    std::vector<Slice> exclude;   // the camera's own noise: left out of maps, sources, threshold and levels
    // Look for the camera's own lines, in live maps or a file, and propose slices: see Result::own. The
    // camera must be swung meanwhile, 30 degrees and more to all sides: what turns with it is its own.
    bool  learn = false;
    bool  whole = false;          // maps of all directions in front, not +-47 x +-38 degrees; fixed at the start
    int   threads = 4;            // CPU side
    std::string device;           // Vulkan: index or part of the name; empty = best
};

// Automatic focus: each map is made at the next of these distances, in metres, and every direction of
// the result comes from the one of the last five maps whose sharpened map is strongest there. Spaced
// evenly in 1/distance, for under 0.7 dB of loss at 100 kHz from 0.33 m to infinity.
constexpr float SWEEP[] = {3, 1, 0.6f, 0.43f, 0.33f};

struct Config {
    std::string array_csv;        // microphone positions
    int         mics = 208;
    std::string calibration;      // CSV "channel,freq_hz,gain_db,phase_deg"; empty = none
    std::string file;             // play this recording; empty = receive from the network
    bool        realtime = true;  // false (files only): consecutive windows, one per next()
    int         port = 0;         // UDP port to receive on; 0 = any
    std::string fpga;             // address to send start and stop to; empty = send nothing
    bool        usb = false;      // receive from the small board at USB instead
    Settings    settings;
};

struct Peak {
    float ux, uy;                 // direction cosines
    float level;                  // band power of this source alone, dB re full scale
    float strength;               // of the sharpened map there, dB below its maximum (<= 0)
    // Distance from the array's centre, m: where its beam is strongest, 0 = too far to show curvature.
    // With a focus set by hand it is that focus, and doubt says that nothing is known.
    float focus;
    // 1/distance lies within 1/focus +- doubt, 1/m (1/focus = 0 for focus 0): about 95 %, for one
    // source in that direction and microphones whose phases are 0.2 rad off. 10: nothing is known.
    float doubt = 10;
    // A possible reflection: this one's sound is a delayed copy of that of sources[echo_of] (-1: of
    // none seen), which came by a path `extra` metres shorter. Needs broadband sound: never on tones.
    int   echo_of = -1;
    float extra = 0;
    // Outside the map (see Result::span_x): ux, uy are still its direction, ux^2 + uy^2 <= 1. A planar
    // array cannot tell front from back, so it may also be behind. Looked for on every WIDE_EVERY'th map.
    bool  outside = false;
};
constexpr int WIDE_EVERY = 5;

// Grids are in direction cosines as the camera sees them (+x right, +y up):
// ux = -span_x..span_x over nx points, uy likewise; value at [iy * nx + ix].
// One direction as sound: see Engine::listen().
struct Listen {
    float ux = 0, uy = 0;         // direction cosines, as in the maps
    float distance = 0;           // metres; 0 = far
    float band_lo = 35000, band_hi = 45000;   // Hz taken from the beam
    // Hz taken off: a sound at f is heard at f - carrier. < 0: automatic, band_lo - 300 above
    // 20 kHz, else 0. The band is cut to what then stays under 22 kHz.
    float carrier = -1;
    float gain_db = NAN;          // NAN = automatic
};

// What listening is doing.
struct Heard {
    std::vector<float> spectrum;  // of the beam, before the band: as Result::spectrum, ~0.2 s average
    float  gain_db = 0;
    Listen used;                  // with carrier and band as applied
    double load = 0;              // of one CPU core: the thread's CPU time per second of sound
};
constexpr int AUDIO_RATE = 48000;

struct Result {
    uint64_t number = 0;          // of this map, from 1
    // First sample of its window, 96 MHz ticks of the array. Negative: from before the array's clock
    // started, when that has just restarted.
    int64_t  time = 0;
    // When the sound of that sample reached the microphones, on the host's monotonic clock
    // (CLOCK_MONOTONIC, std::chrono::steady_clock; V4L2 timestamps use it), in seconds; the window
    // lasts 40 ms from here. The filters' delay is taken off (timebase.h). Estimated from the packets'
    // arrival times, so late by the least delay from array to engine. 0: unpaced playback.
    double   host_time = 0;
    bool     frozen = false;      // made from the frozen history
    int      nx = 0, ny = 0;
    float    span_x = 0, span_y = 0;
    std::vector<float> levels;        // band power, re int16 full scale squared
    std::vector<float> functional;    // the same, sharpened; do not read levels off it
    std::vector<float> spectrum;      // mean power of a microphone per bin, all bins
    // The sources heard, those in the map first, then those outside it, each loudest first: peaks of the sharpened map (it has no sidelobes to speak of)
    // whose level stands out of the noise. Levels are fitted jointly, so that one source's sidelobes
    // are not counted into another. Empty in silence.
    std::vector<Peak> sources;
    float    threshold = 0;           // levels below this (linear, as in `levels`) are noise
    float    bin0_hz = 0, bin_hz = 0;
    float    band_lo = 0, band_hi = 0;    // Hz actually mapped
    float    focus = 0;               // as in Settings; < 0: the maps combine a sweep
    std::vector<float> agreement;     // self-check, per channel: 1 = as expected; empty if off
    int      check_bins = 0;          // bins the self-check has used since it was switched on
    float    left_out = 0;            // share of the band that Settings::exclude takes
    std::vector<Slice> own;           // learning: what to exclude, as far as is known; anew once a second
    float    learned = 0;             // seconds of sound learnt from since Settings::learn was switched on
    double   cpu_s = 0, gpu_s = 0;
    double   gpu_beam_s = 0;          // of gpu_s: the beams; the rest is resampling and copies
    double   gmac = 0;                // of the beamforming: complex MACs x 4
};

struct Status {
    std::string device;           // Vulkan device
    bool     fp16 = false;
    int      channels = 0;
    uint64_t packets = 0, lost = 0, rejected = 0;
    uint64_t fpga_dropped = 0;
    uint64_t restarts = 0;        // times the board at USB was plugged in anew, or began again
    uint64_t skipped = 0;         // map periods that passed without a map
    std::vector<int> bad;         // channels the array reports as bad; left out of the maps
    bool     ended = false;       // unpaced playback reached the end
    bool     frozen = false;
    double   history = 0;         // seconds of the past held
    uint64_t audio_dropped = 0;   // 48 kHz samples lost: not fetched in time, or made too slowly
    std::string error;            // set if the engine stopped by itself
};

class Engine {
public:
    explicit Engine(const Config& c);      // opens the device and the source; throws on failure
    ~Engine();
    void start();
    void stop();
    void configure(const Settings& s);     // band, focus, check; takes effect on the next map
    // Waits for a map newer than out.number. false: none within the timeout, or the end.
    bool next(Result& out, int timeout_ms);
    Status status() const;
    // Keep packets in memory: the last `before` seconds of the history (at least that, to 40 ms; no
    // more than it holds), then the next `seconds`. Replaces what was kept before. The cut is in the
    // order of arrival, which is not quite the order of sending: both ends are ragged by a few ms.
    void   record(double seconds, double before = 0);
    bool   recording() const;                  // still waiting for packets
    // Write what record() kept; returns the packet count. Ends the recording. Reception, maps and
    // sound go on while it writes.
    size_t save(const std::string& path);

    // Stop the history where it is, and make a map (Result::frozen) of the 40 ms window that ends
    // `ago` seconds before its end; again on every freeze() and configure(), so that the scene can be
    // looked at in another band or at another focus. Live maps stop, listen() stays live. To save the
    // frozen scene: record(0, seconds), save(). Throws if there is no history.
    void   freeze(double ago = 0);
    void   unfreeze();                         // live maps again; the history starts anew

    // Sound from one direction, mono, AUDIO_RATE, floats in -1..1: delay-and-sum of the live
    // microphones, the band shifted down. Call again at any time to change anything: the change is
    // crossfaded over 5 ms. About 12 ms behind the array, plus what the client buffers.
    void   listen(const Listen& l);
    void   stop_listening();
    // Up to max samples, waiting up to timeout_ms for the first; returns how many. host_time: of the
    // first one, as Result::host_time. Unfetched samples are dropped after 0.5 s.
    // Unpaced playback (Config::realtime false): audio() reads the file itself, so call listen() and
    // audio() instead of start() and next(); 0 = the end.
    size_t audio(float* out, size_t max, int timeout_ms, double* host_time = nullptr);
    Heard  heard() const;

    static std::vector<std::string> devices();

private:
    struct Impl;
    std::unique_ptr<Impl> p;
};
