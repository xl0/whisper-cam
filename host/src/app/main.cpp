// SPDX-License-Identifier: MIT
// wcam: the headless client of the engine, the simulated array's sender, and the viewer's entry.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>
#include <random>
#include <thread>
#include "app.h"
#include "packet.h"
#include "platform.h"
#ifdef WCAM_USB
#include "usb.h"
#endif

static const char* USAGE = R"(wcam <command> [options]

  devices                     list Vulkan devices
  maps FILE --out PREFIX      maps of consecutive 40 ms windows of a recording; writes the last
                              (--count N; default 5 with automatic focus, else 1) and prints timing
  live [--out PREFIX]         receive, make maps, report losses and timing (--seconds S, default 5)
                              --record S --save FILE: keep the first S seconds, write them while
                              reception goes on
                              --history S: keep the past in memory; --record S --before B --at T
                              --save FILE: at T, keep the last B and the next S seconds;
                              --freeze T [--ago S] [--again LO HI]: at T freeze, map (--out), keep all (--save)
                              --log FILE: per map "number time host_time", then per source "ux,uy,level,focus,doubt"
  maps | live ... --learn S   find the camera's own lines in S seconds (8 or more) and print them. In a quiet
                              place; swing the camera meanwhile, 30 degrees and more to all sides
  listen [FILE] --out X.wav   the sound from --dir AZ EL (deg) at --distance M, --band LO HI (kHz),
                              --carrier KHZ (default automatic), --gain DB (default automatic),
                              --then T AZ EL LO HI (change at second T). FILE: unpaced, all of it;
                              else from the network for --seconds S, --log FILE: "time samples"
  record FILE                 receive and write the packets (--seconds S, default 1)
  play FILE                   send a recording as the array does (--dest IP:PORT, --seconds S,
                              --speed X, 0 = as fast as possible; --loss P; --wait: only after
                              the receiver's start packet, to its sender; --jitter MS: each packet
                              is held back by up to MS after it was captured)
  usb                         the small board at USB: who it is, then its counter for --seconds S (default 2),
                              which tries cable and computer without the microphones, then what it says of itself
  view                        the viewer (--file FILE or --port; --camera /dev/videoN or --picture FILE.ppm,
                              --lens pinhole|fisheye (ideal, --hfov DEG over the picture's width) or
                              --lens FILE (measured, README "Lenses"); --wide: begin with the whole
                              picture as it is, --width DEG: of the straightened view;
                              --screenshot OUT.ppm after --maps N; --learn S: learn at once, for S seconds)

Source:  --file FILE | --port N (default 5000)   --fpga IP (send start/stop there)
         --usb (the small board at its socket "Data"; its network chip sleeps meanwhile)
Array:   --mics N (default 208; 32: the small board)  --array CSV (positions, else those in docs/)  --cal CSV
Maps:    --band LO HI (kHz)  --focus auto|M (0 = far; default auto)  --functional  --nu X  --snaps K  --direct  --exact
         --exclude LO HI (kHz, leave out; any number of times)  --slices FILE (the same, kept: lines lo_hz,hi_hz;
         default CAL.slices beside the calibration, if there; the viewer writes it)
         --whole (the map spans all directions in front, not +-47 x +-38 deg)
         --fp16  --check  --device NAME  --threads N
)";

static Options parse(int argc, char** argv) {
    Options o;
    o.config.port = -1;
    if (argc < 2) { fputs(USAGE, stdout); exit(2); }
    o.command = argv[1];
    Settings& s = o.config.settings;
    int i = 2;
    auto value = [&]() -> std::string {
        if (i + 1 >= argc) throw std::runtime_error(std::string("missing value after ") + argv[i]);
        return argv[++i];
    };
    auto num = [&]() { return std::stod(value()); };
    auto sine = [](double deg) { return float(std::sin(deg * M_PI / 180)); };
    for (; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--file") o.config.file = value();
        else if (a == "--port") o.config.port = int(num());
        else if (a == "--fpga") o.config.fpga = value();
        else if (a == "--usb") o.config.usb = true;
        else if (a == "--array") o.config.array_csv = value();
        else if (a == "--mics") o.config.mics = int(num());
        else if (a == "--cal") o.config.calibration = value();
        else if (a == "--band") {
            s.band_lo = o.listen.band_lo = float(num() * 1e3);
            s.band_hi = o.listen.band_hi = float(num() * 1e3);
        }
        else if (a == "--dir") { o.listen.ux = sine(num()); o.listen.uy = sine(num()); }
        else if (a == "--distance") o.listen.distance = float(num());
        else if (a == "--carrier") o.listen.carrier = float(num() * 1e3);
        else if (a == "--gain") o.listen.gain_db = float(num());
        else if (a == "--then") {
            Change c{num(), o.listen};
            c.to.ux = sine(num());
            c.to.uy = sine(num());
            c.to.band_lo = float(num() * 1e3);
            c.to.band_hi = float(num() * 1e3);
            o.then.push_back(c);
        }
        else if (a == "--history") s.history = float(num());
        else if (a == "--before") o.before = num();
        else if (a == "--at") o.at = num();
        else if (a == "--freeze") o.freeze = num();
        else if (a == "--ago") o.ago = num();
        else if (a == "--again") { o.again_lo = float(num() * 1e3); o.again_hi = float(num() * 1e3); }
        else if (a == "--jitter") o.jitter = num() * 1e-3;
        else if (a == "--log") o.log = value();
        else if (a == "--focus") { const auto v = value(); s.focus = v == "auto" ? -1 : std::stof(v); }
        else if (a == "--nu") s.nu = float(num());
        else if (a == "--snaps") s.snaps = int(num());
        else if (a == "--direct") s.two_stage = false;
        else if (a == "--exact") s.exact_grid = true;
        else if (a == "--fp16") s.fp16 = true;
        else if (a == "--check") s.check = true;
        else if (a == "--exclude") { const float lo = float(num() * 1e3); s.exclude.push_back({lo, float(num() * 1e3)}); }
        else if (a == "--slices") o.slices = value();
        else if (a == "--learn") o.learn = num();
        else if (a == "--device") s.device = value();
        else if (a == "--threads") s.threads = int(num());
        else if (a == "--functional") o.functional = true;
        else if (a == "--out") o.out = value();
        else if (a == "--dest") o.dest = value();
        else if (a == "--seconds") o.seconds = num();
        else if (a == "--speed") o.speed = num();
        else if (a == "--loss") o.loss = num();
        else if (a == "--record") o.record = num();
        else if (a == "--save") o.save = value();
        else if (a == "--count") o.count = int(num());
        else if (a == "--maps") o.maps = int(num());
        else if (a == "--wait") o.wait = true;
        else if (a == "--camera") o.camera = value();
        else if (a == "--hfov") o.hfov = num();
        else if (a == "--picture") o.picture = value();
        else if (a == "--lens") o.lens = value();
        else if (a == "--width") o.width = num();
        else if (a == "--wide") o.wide = true;
        else if (a == "--whole") s.whole = true;
        else if (a == "--screenshot") o.screenshot = value();
        else if (a[0] != '-' && o.config.file.empty()) o.config.file = a;
        else throw std::runtime_error("unknown option " + a);
    }
    if (o.config.port < 0) o.config.port = 5000;
    const bool named = !o.slices.empty();
    if (!named && !o.config.calibration.empty()) o.slices = o.config.calibration + ".slices";
    if (std::ifstream(o.slices).good() || (named && o.command != "view"))
        for (const Slice& e : load_slices(o.slices)) s.exclude.push_back(e);
    if (o.learn > 0 && o.count <= 0) o.count = int(std::ceil(o.learn * 25));
    if (o.count <= 0) o.count = s.focus < 0 ? int(std::size(SWEEP)) : 1;
    if (o.command == "record") {                 // its file is written, not played
        if (o.config.file.empty()) throw std::runtime_error("record needs a file name");
        o.out = o.config.file;
        o.config.file.clear();
    }
    if (o.config.array_csv.empty())
        o.config.array_csv = std::string(WCAM_ARRAYS) + (o.config.mics == 32 ? "32.csv" : "208.csv");
    return o;
}

float share(const Result& r, const std::vector<Slice>& slices) {
    int in = 0, all = 0;
    for (float hz = r.band_lo; hz < r.band_hi + r.bin_hz / 2; hz += r.bin_hz) all++, in += taken(slices, hz, r.bin_hz);
    return float(in) / float(all);
}

static void write_npy(const std::string& path, const std::vector<float>& v, int rows, int cols) {
    std::string h = "{'descr': '<f4', 'fortran_order': False, 'shape': (" + std::to_string(rows) + ", " +
                    std::to_string(cols) + "), }";
    h += std::string(63 - (10 + h.size()) % 64, ' ') + "\n";
    std::ofstream f(path, std::ios::binary);
    const uint16_t n = uint16_t(h.size());
    f.write("\x93NUMPY\x01\x00", 8);
    f.write(reinterpret_cast<const char*>(&n), 2);
    f << h;
    f.write(reinterpret_cast<const char*>(v.data()), std::streamsize(v.size() * 4));
    if (!f) throw std::runtime_error("cannot write " + path);
}

void write_outputs(const std::string& prefix, const Result& r, const Status& s) {
    write_npy(prefix + "_levels.npy", r.levels, r.ny, r.nx);
    write_npy(prefix + "_functional.npy", r.functional, r.ny, r.nx);
    std::ofstream f(prefix + ".json");
    auto list = [&](const auto& v) {
        f << "[";
        for (size_t i = 0; i < v.size(); i++) f << (i ? "," : "") << v[i];
        f << "]";
    };
    f << "{\"device\":\"" << s.device << "\",\"time\":" << r.time << ",\"span\":[" << r.span_x << "," << r.span_y
      << "],\"band\":[" << r.band_lo << "," << r.band_hi << "],\"left_out\":" << r.left_out << ",\"gmac\":" << r.gmac << ",\"gpu_s\":" << r.gpu_s
      << ",\"cpu_s\":" << r.cpu_s << ",\"lost\":" << s.lost << ",\"check_bins\":" << r.check_bins << ",\"bad\":";
    list(s.bad);
    f << ",\"own\":[";
    for (size_t i = 0; i < r.own.size(); i++) f << (i ? "," : "") << "[" << r.own[i].lo << "," << r.own[i].hi << "]";
    f << "],\"spectrum\":";
    list(r.spectrum);
    f << ",\"agreement\":";
    list(r.agreement);
    f << ",\"peaks\":[";
    const auto& peaks = r.sources;
    for (size_t i = 0; i < peaks.size(); i++)
        f << (i ? "," : "") << "{\"ux\":" << peaks[i].ux << ",\"uy\":" << peaks[i].uy << ",\"level\":" << peaks[i].level
          << ",\"strength\":" << peaks[i].strength << ",\"focus\":" << peaks[i].focus << ",\"doubt\":" << peaks[i].doubt
          << ",\"echo_of\":" << peaks[i].echo_of
          << ",\"extra\":" << peaks[i].extra << ",\"outside\":" << peaks[i].outside << "}";
    f << "]";
    f << "}\n";
    if (!f) throw std::runtime_error("cannot write " + prefix + ".json");
}

struct Times {
    std::vector<double> gpu, beam, cpu;
    static double at(std::vector<double> v, double q) {      // quantile
        std::nth_element(v.begin(), v.begin() + size_t(q * (v.size() - 1)), v.end());
        return v[size_t(q * (v.size() - 1))];
    }
};

static void report(const Result& r, const Status& s, const Times& t) {
    printf("%s, %s, %d channels, band %.1f-%.1f kHz\n", s.device.c_str(), s.fp16 ? "FP16" : "FP32", s.channels,
           r.band_lo / 1e3, r.band_hi / 1e3);
    if (r.left_out > 0) printf("left out: %.1f %% of the band\n", 100 * r.left_out);
    printf("%zu maps: GPU %.2f ms per map (median; fastest %.2f, of which beams %.2f), CPU %.2f ms\n",
           t.gpu.size(), Times::at(t.gpu, 0.5) * 1e3, Times::at(t.gpu, 0) * 1e3, Times::at(t.beam, 0) * 1e3,
           Times::at(t.cpu, 0.5) * 1e3);
    printf("%.3f GMAC per map: %.1f GMAC/s needed for 25 maps/s, %.0f GMAC/s achieved in the fastest beam stage\n",
           r.gmac, r.gmac * 25, r.gmac / Times::at(t.beam, 0));
    if (s.restarts) printf("the stream began again %llu times\n", (unsigned long long)s.restarts);
    printf("packets %llu, lost %llu, rejected %llu, FPGA dropped %llu, map periods skipped %llu, bad mics %zu\n",
           (unsigned long long)s.packets, (unsigned long long)s.lost, (unsigned long long)s.rejected,
           (unsigned long long)s.fpga_dropped, (unsigned long long)s.skipped, s.bad.size());
    for (size_t i = 0; i < r.sources.size(); i++) {
        const Peak& p = r.sources[i];
        printf("  peak %zu: az %6.1f el %6.1f deg  %6.1f dBFS  (%.1f dB in the sharpened map)", i + 1,
               std::asin(p.ux) * 180 / M_PI, std::asin(p.uy) * 180 / M_PI, p.level, p.strength);
        if (p.echo_of >= 0) printf("  possible reflection of peak %d, %.2f m longer", p.echo_of + 1, p.extra);
        if (p.outside) printf("  OUT OF VIEW");
        printf("\n");
    }
    if (!r.agreement.empty()) {
        printf("self-check over %d bins, channels that disagree:", r.check_bins);
        int n = 0;
        for (size_t i = 0; i < r.agreement.size(); i++)
            if (r.agreement[i] < 0.6f) n++, printf(" %zu (%.2f)", i, r.agreement[i]);
        printf(n ? "\n" : " none\n");
    }
}

static void report_learned(const Result& r) {
    printf("learnt for %.1f s: %zu lines of the camera's own, %.1f %% of the band\n", r.learned, r.own.size(),
           100 * share(r, r.own));
    for (const Slice& e : r.own) {
        float top = 0;
        for (size_t b = 0; b < r.spectrum.size(); b++)
            if (taken({e}, r.bin0_hz + float(b) * r.bin_hz, r.bin_hz)) top = std::max(top, r.spectrum[b]);
        printf("  --exclude %.2f %.2f   (%.0f dBFS at a microphone)\n", e.lo / 1e3, e.hi / 1e3, 10 * std::log10(top));
    }
}

// Freeze, look at the scene again, and keep it.
static int run_frozen(const Options& o, Engine& engine) {
    const Status before = engine.status();
    engine.freeze(o.ago);
    if (o.again_hi > 0) {
        Settings s = o.config.settings;
        s.band_lo = o.again_lo;
        s.band_hi = o.again_hi;
        engine.configure(s);
    }
    Result r;                                            // the newest map of the frozen scene
    while (engine.next(r, r.frozen ? 300 : 5000)) {}
    if (!r.frozen) throw std::runtime_error("no map of the frozen scene");
    printf("frozen: %.2f s of history, map %.3f %.1f-%.1f kHz, %zu sources\n", before.history, double(r.time),
           r.band_lo / 1e3, r.band_hi / 1e3, r.sources.size());
    if (!o.save.empty()) {
        engine.record(0, before.history + 1);
        printf("%zu packets written\n", engine.save(o.save));
    }
    if (!o.out.empty()) write_outputs(o.out, r, engine.status());
    engine.unfreeze();
    const auto at = r.time;
    while (r.frozen)
        if (!engine.next(r, 5000)) throw std::runtime_error("no live map after unfreeze");
    printf("live again, %.2f s after the frozen map\n", double(r.time - at) / 96e6);
    engine.stop();
    return 0;
}

static void write_wav(const std::string& path, const std::vector<float>& x) {
    std::ofstream f(path, std::ios::binary);
    auto u32 = [&](uint32_t v) { f.write(reinterpret_cast<const char*>(&v), 4); };
    auto u16 = [&](uint16_t v) { f.write(reinterpret_cast<const char*>(&v), 2); };
    const uint32_t bytes = uint32_t(2 * x.size());
    f << "RIFF"; u32(36 + bytes); f << "WAVEfmt "; u32(16); u16(1); u16(1); u32(AUDIO_RATE); u32(2 * AUDIO_RATE);
    u16(2); u16(16); f << "data"; u32(bytes);
    for (float v : x) u16(uint16_t(int16_t(std::lround(v * 32767))));
    if (!f) throw std::runtime_error("cannot write " + path);
}

static int run_listen(Options o) {
    if (o.out.empty()) throw std::runtime_error("listen needs --out X.wav");
    const bool file = !o.config.file.empty();
    o.config.realtime = !file;
    Engine engine(o.config);
    engine.listen(o.listen);
    std::ofstream log;
    if (!o.log.empty()) log.open(o.log);
    if (!file) {
        engine.start();
        printf("ready\n"), fflush(stdout);
    }
    const auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    const double limit = o.seconds > 0 ? o.seconds : file ? 1e9 : 5;
    std::vector<float> wav, part(AUDIO_RATE);
    size_t change = 0;
    while (file ? wav.size() < limit * AUDIO_RATE : elapsed() < limit) {
        // changes fall on the sample asked for, to the 5 ms of a block
        size_t max = part.size();
        if (change < o.then.size()) {
            const size_t at = size_t(o.then[change].at * AUDIO_RATE);
            if (wav.size() >= at) { engine.listen(o.then[change++].to); continue; }
            max = std::min(max, at - wav.size());
        }
        double host = 0;
        const size_t n = engine.audio(part.data(), max, 100, &host);
        if (log.is_open() && n)
            log << std::fixed << std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count()
                << " " << wav.size() << " " << n << " " << host << "\n";
        wav.insert(wav.end(), part.begin(), part.begin() + n);
        const Status s = engine.status();
        if (!s.error.empty()) throw std::runtime_error(s.error);
        if (file && !n) break;
    }
    const Status s = engine.status();
    const Heard h = engine.heard();
    engine.stop();
    if (wav.empty()) throw std::runtime_error("no sound: nothing received, or not from --mics microphones?");
    write_wav(o.out, wav);
    printf("%.2f s written, band %.1f-%.1f kHz less %.1f kHz, gain %.1f dB, %.1f %% of a core, "
           "%llu samples dropped, lost %llu packets\n", double(wav.size()) / AUDIO_RATE, h.used.band_lo / 1e3,
           h.used.band_hi / 1e3, h.used.carrier / 1e3, h.gain_db, 100 * h.load, (unsigned long long)s.audio_dropped,
           (unsigned long long)s.lost);
    std::ofstream f(o.out + ".json");
    f << "{\"gain_db\":" << h.gain_db << ",\"load\":" << h.load << ",\"dropped\":" << s.audio_dropped
      << ",\"spectrum\":[";
    for (size_t i = 0; i < h.spectrum.size(); i++) f << (i ? "," : "") << h.spectrum[i];
    f << "]}\n";
    return 0;
}

static int run_engine(Options o) {
    const bool maps = o.command == "maps", rec = o.command == "record";
    if (maps) o.config.realtime = false;
    if (maps && o.config.file.empty()) throw std::runtime_error("maps needs a recording");
    o.config.settings.learn = o.learn > 0;
    Engine engine(o.config);
    Result r;
    Times times;
    size_t heard = 0, loud = 0;          // sources listed, over all maps; maps with any
    engine.start();
    if (rec) engine.record(o.seconds > 0 ? o.seconds : 1);
    std::ofstream log;
    if (!o.log.empty()) log.open(o.log);
    bool recorded = false, saved = false;
    if (!maps && !rec) printf("ready\n"), fflush(stdout);
    const auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    const double limit = o.seconds > 0 ? o.seconds : o.learn > 0 ? o.learn + 1 : 5;
    while (maps ? int(times.gpu.size()) < o.count : rec ? elapsed() < (o.seconds > 0 ? o.seconds : 1) + 1 : elapsed() < limit) {
        if (engine.next(r, 200)) {
            if (log.is_open()) {
                log << std::fixed << r.number << " " << r.time << " " << r.host_time;
                for (const Peak& q : r.sources)
                    log << " " << q.ux << "," << q.uy << "," << q.level << "," << q.focus << "," << q.doubt;
                log << std::endl;
            }
            times.gpu.push_back(r.gpu_s);
            times.beam.push_back(r.gpu_beam_s);
            times.cpu.push_back(r.cpu_s);
            heard += r.sources.size();
            loud += !r.sources.empty();
        }
        const Status s = engine.status();
        if (!s.error.empty()) throw std::runtime_error(s.error);
        if (o.learn > 0 && r.learned >= o.learn - 0.01) break;
        if (s.ended || (rec && s.packets && !engine.recording())) break;
        if (o.freeze > 0 && elapsed() >= o.freeze) return run_frozen(o, engine);
        if (!o.save.empty() && !recorded && s.packets && elapsed() >= o.at) {
            engine.record(o.record, o.before);
            recorded = true;
        }
        if (recorded && !saved && !engine.recording()) {
            const double from = elapsed();
            const size_t n = engine.save(o.save);
            printf("saved %zu packets in %.2f s\n", n, elapsed() - from);
            saved = true;
        }
    }
    if (!o.save.empty() && !saved) throw std::runtime_error("nothing saved: the recording did not fill");
    const Status s = engine.status();
    engine.stop();
    if (rec) {
        const size_t n = engine.save(o.out);
        printf("%zu packets written, %llu lost\n", n, (unsigned long long)s.lost);
        return 0;
    }
    if (times.gpu.empty()) throw std::runtime_error("no maps: nothing received?");
    report(r, s, times);
    if (o.learn > 0) report_learned(r);
    printf("sources listed: %zu, in %zu of %zu maps\n", heard, loud, times.gpu.size());
    if (!o.out.empty()) write_outputs(o.out, r, s);
    return 0;
}

// The sender side of the simulated array: a recording at the array's pace, repeated with
// continuing sequence numbers and time.
static int play(const Options& o) {
    std::ifstream f(o.config.file, std::ios::binary | std::ios::ate);
    if (!f) throw std::runtime_error("cannot open " + o.config.file);
    std::vector<uint8_t> file(size_t(f.tellg()));
    f.seekg(0);
    f.read(reinterpret_cast<char*>(file.data()), std::streamsize(file.size()));
    std::vector<std::pair<size_t, size_t>> packets;
    for (size_t at = 0; at + sizeof(PacketHeader) <= file.size();) {
        PacketHeader h;
        memcpy(&h, &file[at], sizeof h);
        const size_t n = packet_size(h);
        if (!n || at + n > file.size()) throw std::runtime_error("not a recording: " + o.config.file);
        packets.push_back({at, n});
        at += n;
    }
    if (packets.empty()) throw std::runtime_error("empty recording");

    const auto colon = o.dest.find(':');
    std::string ip = o.dest.substr(0, colon);
    int port = std::stoi(o.dest.substr(colon + 1));
    Udp udp(o.wait ? CONTROL_PORT : 0);
    if (o.wait) {
        std::vector<uint8_t> c;
        do {
            if (!udp.receive_from(c, ip, port, 30000)) throw std::runtime_error("no start packet in 30 s");
        } while (!(c.size() == 6 && c[0] == 'W' && c[1] == 'C' && c[2] == 0 && (c[4] & 1)));
        printf("start packet from %s:%d\n", ip.c_str(), port);
    }

    PacketHeader first;
    memcpy(&first, &file[0], sizeof first);
    const double period = double(first.records) / FS;
    const uint64_t total = o.seconds > 0 ? uint64_t(o.seconds / period) : packets.size();
    std::mt19937 rng(1);
    std::uniform_real_distribution<double> uniform(0, 1);
    Datagrams d(MAX_PACKET);
    uint64_t sent = 0, dropped = 0, bytes = 0, time = packet_time(first);
    uint32_t seq = first.seq;
    const auto t0 = std::chrono::steady_clock::now();
    auto now = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    printf("sample 0 at %.9f s, %.6f x the array's rate\n",
           std::chrono::duration<double>(t0.time_since_epoch()).count(), o.speed);
    // With --jitter the packets keep the times of a real array: each is sent once its samples are
    // captured, plus a random delay, and may pass others.
    const bool timed = o.jitter >= 0;
    if (timed && o.speed <= 0) throw std::runtime_error("--jitter needs a --speed");
    std::multimap<double, std::pair<std::vector<uint8_t>, int>> held;       // by when to send
    double behind = 0;                                                      // at worst, of the schedule
    auto release = [&](double until) {
        while (!held.empty() && held.begin()->first <= until) {
            while (now() < held.begin()->first) std::this_thread::sleep_for(std::chrono::microseconds(50));
            behind = std::max(behind, now() - held.begin()->first);
            const auto& [data, size] = held.begin()->second;
            memcpy(d.at(d.count), data.data(), data.size());
            d.size[d.count++] = size;
            held.erase(held.begin());
            if (d.count == 16 || held.empty() || held.begin()->first > now()) {
                udp.send_batch(ip, port, d);
                for (int k = 0; k < d.count; k++) bytes += d.size[k];
                sent += d.count;
                d.count = 0;
            }
        }
    };
    double due = 0;
    for (uint64_t i = 0; i < total; i++) {
        const auto [at, n] = packets[i % packets.size()];
        PacketHeader h;
        memcpy(&h, &file[at], sizeof h);
        h.seq = seq++;
        set_packet_time(h, time);
        time += uint64_t(h.records) * TICKS_PER_SAMPLE;
        if (uniform(rng) < o.loss) dropped++;
        else if (timed) {
            std::vector<uint8_t> copy(&file[at], &file[at] + n);
            memcpy(copy.data(), &h, sizeof h);
            const double captured = (i + 1) * period / o.speed;
            release(captured);
            // sent on ticks of 200 us, so that the sender keeps up: it sleeps once a tick
            held.emplace(std::ceil((captured + uniform(rng) * o.jitter) / 2e-4) * 2e-4,
                         std::make_pair(std::move(copy), int(n)));
        } else {
            memcpy(d.at(d.count), &file[at], n);
            memcpy(d.at(d.count), &h, sizeof h);
            d.size[d.count++] = int(n);
        }
        if (timed) {
            if (i + 1 == total) release(1e30);
        } else if (d.count == 16 || (i + 1 == total && d.count)) {
            udp.send_batch(ip, port, d);
            for (int k = 0; k < d.count; k++) bytes += d.size[k];
            sent += d.count;
            d.count = 0;
            if (o.speed > 0) {
                due += 16 * period / o.speed;
                // After a stall, send at most 512 packets back to back (6 ms; wcam's receiver holds
                // some 3000) and give up the rest of the backlog: the FPGA never bursts.
                due = std::max(due, now() - 512 * period / o.speed);
                while (now() < due) std::this_thread::sleep_for(std::chrono::microseconds(100));
            }
        }
    }
    const double s = now();
    printf("sent %llu packets (%llu left out as lost) in %.2f s: %.0f Mbit/s of payload, %.2f x the array's rate\n",
           (unsigned long long)sent, (unsigned long long)dropped, s, bytes * 8 / s / 1e6, total * period / s);
    if (timed) printf("behind the schedule by up to %.1f ms\n", behind * 1e3);
    return 0;
}

#ifdef WCAM_USB
// The first steps with a board at USB (gateware/README.md).
static int try_usb(const Options& o) {
    {
        Usb usb(16384);
        printf("%s\n", usb.describe().c_str()), fflush(stdout);
        const auto c = usb.count(o.seconds > 0 ? o.seconds : 2);
        printf("counter: %.0f Mbit/s, %llu errors in %.1f MB (the sound needs 125)\n", 8e-6 * double(c.bytes) / c.seconds,
               (unsigned long long)c.wrong, 1e-6 * double(c.bytes));
        fflush(stdout);
    }
    Usb usb;
    usb.stream(true);
    Datagrams d(MAX_PACKET);
    int word[64], packets = 0, lost = 0, bad = 0;
    std::fill(word, word + 64, -1);
    uint32_t next = 0;
    const auto t0 = std::chrono::steady_clock::now();
    while (std::chrono::steady_clock::now() - t0 < std::chrono::milliseconds(500)) {
        if (!packets) usb.write(0x42, 0);           // read register 0 of the USB chip, its maker's number
        if (!usb.receive(d, 100)) continue;
        for (int i = 0; i < d.count; i++) {
            PacketHeader h;
            memcpy(&h, d.at(i), sizeof h);
            if (packets++) lost += int(h.seq - next);
            next = h.seq + 1, bad = h.bad_count;
            if (h.status_addr < 64) word[h.status_addr] = h.status_data;
        }
    }
    usb.stream(false);
    if (!packets) throw std::runtime_error("the counter comes, and no sound");
    printf("sound: %d packets in 0.5 s, %d lost, %d of 32 microphones bad\n", packets, lost, bad);
    printf("the board: network chip %s, carrier %s, at most %d of 32 packets waited\n", word[56] & 4 ? "asleep" : "awake",
           word[56] & 2 ? "feeds" : "absent", word[60]);
    printf("USB chip: number 0x%02x (0x24 is right), clock %.2f MHz (60)\n", word[57] & 255, word[59] / 65536. * 96 * 8);
    return 0;
}
#else
static int try_usb(const Options&) { throw std::runtime_error("built without USB"); }
#endif

int main(int argc, char** argv) {
    try {
        const Options o = parse(argc, argv);
        if (o.command == "devices") {
            for (auto& d : Engine::devices()) printf("%s\n", d.c_str());
            return 0;
        }
        if (o.command == "usb") return try_usb(o);
        if (o.command == "play") return play(o);
        if (o.command == "listen") return run_listen(o);
        if (o.command == "maps" || o.command == "live" || o.command == "record") return run_engine(o);
        if (o.command == "view") {
#ifdef WCAM_VIEWER
            return view(o);
#else
            throw std::runtime_error("built without the viewer");
#endif
        }
        fputs(USAGE, stdout);
        return 2;
    } catch (const std::exception& e) {
        fprintf(stderr, "wcam: %s\n", e.what());
        return 1;
    }
}
