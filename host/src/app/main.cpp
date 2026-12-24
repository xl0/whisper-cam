// SPDX-License-Identifier: MIT
// wcam: the headless client of the engine, the simulated array's sender, and the viewer's entry.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <fstream>
#include <random>
#include <thread>
#include "app.h"
#include "packet.h"
#include "platform.h"

static const char* USAGE = R"(wcam <command> [options]

  devices                     list Vulkan devices
  maps FILE --out PREFIX      maps of consecutive 40 ms windows of a recording; writes the last
                              (--count N; default 5 with automatic focus, else 1) and prints timing
  live [--out PREFIX]         receive, make maps, report losses and timing (--seconds S, default 5)
  record FILE                 receive and write the packets (--seconds S, default 1)
  play FILE                   send a recording as the array does (--dest IP:PORT, --seconds S,
                              --speed X, 0 = as fast as possible; --loss P; --wait: only after
                              the receiver's start packet, to its sender)
  view                        the viewer (--file FILE or --port; --camera /dev/videoN, --hfov DEG,
                              --screenshot OUT.ppm after --maps N)

Source:  --file FILE | --port N (default 5000)   --fpga IP (send start/stop there)
Array:   --array CSV  --mics N (default 208)  --cal CSV
Maps:    --band LO HI (kHz)  --focus auto|M (0 = far; default auto)  --functional  --nu X  --snaps K  --direct  --exact
         --fp16  --check  --device NAME  --threads N
)";

static Options parse(int argc, char** argv) {
    Options o;
    o.config.array_csv = WCAM_ARRAY;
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
    for (; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--file") o.config.file = value();
        else if (a == "--port") o.config.port = int(num());
        else if (a == "--fpga") o.config.fpga = value();
        else if (a == "--array") o.config.array_csv = value();
        else if (a == "--mics") o.config.mics = int(num());
        else if (a == "--cal") o.config.calibration = value();
        else if (a == "--band") { s.band_lo = float(num() * 1e3); s.band_hi = float(num() * 1e3); }
        else if (a == "--focus") { const auto v = value(); s.focus = v == "auto" ? -1 : std::stof(v); }
        else if (a == "--nu") s.nu = float(num());
        else if (a == "--snaps") s.snaps = int(num());
        else if (a == "--direct") s.two_stage = false;
        else if (a == "--exact") s.exact_grid = true;
        else if (a == "--fp16") s.fp16 = true;
        else if (a == "--check") s.check = true;
        else if (a == "--device") s.device = value();
        else if (a == "--threads") s.threads = int(num());
        else if (a == "--functional") o.functional = true;
        else if (a == "--out") o.out = value();
        else if (a == "--dest") o.dest = value();
        else if (a == "--seconds") o.seconds = num();
        else if (a == "--speed") o.speed = num();
        else if (a == "--loss") o.loss = num();
        else if (a == "--count") o.count = int(num());
        else if (a == "--maps") o.maps = int(num());
        else if (a == "--wait") o.wait = true;
        else if (a == "--camera") o.camera = value();
        else if (a == "--hfov") o.hfov = num();
        else if (a == "--screenshot") o.screenshot = value();
        else if (a[0] != '-' && o.config.file.empty()) o.config.file = a;
        else throw std::runtime_error("unknown option " + a);
    }
    if (o.config.port < 0) o.config.port = 5000;
    if (o.count <= 0) o.count = s.focus < 0 ? int(std::size(SWEEP)) : 1;
    if (o.command == "record") {                 // its file is written, not played
        if (o.config.file.empty()) throw std::runtime_error("record needs a file name");
        o.out = o.config.file;
        o.config.file.clear();
    }
    return o;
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
      << "],\"band\":[" << r.band_lo << "," << r.band_hi << "],\"gmac\":" << r.gmac << ",\"gpu_s\":" << r.gpu_s
      << ",\"cpu_s\":" << r.cpu_s << ",\"lost\":" << s.lost << ",\"check_bins\":" << r.check_bins << ",\"bad\":";
    list(s.bad);
    f << ",\"spectrum\":";
    list(r.spectrum);
    f << ",\"agreement\":";
    list(r.agreement);
    f << ",\"peaks\":[";
    const auto& peaks = r.sources;
    for (size_t i = 0; i < peaks.size(); i++)
        f << (i ? "," : "") << "{\"ux\":" << peaks[i].ux << ",\"uy\":" << peaks[i].uy << ",\"level\":" << peaks[i].level
          << ",\"strength\":" << peaks[i].strength << ",\"echo_of\":" << peaks[i].echo_of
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
    printf("%zu maps: GPU %.2f ms per map (median; fastest %.2f, of which beams %.2f), CPU %.2f ms\n",
           t.gpu.size(), Times::at(t.gpu, 0.5) * 1e3, Times::at(t.gpu, 0) * 1e3, Times::at(t.beam, 0) * 1e3,
           Times::at(t.cpu, 0.5) * 1e3);
    printf("%.3f GMAC per map: %.1f GMAC/s needed for 25 maps/s, %.0f GMAC/s achieved in the fastest beam stage\n",
           r.gmac, r.gmac * 25, r.gmac / Times::at(t.beam, 0));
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

static int run_engine(Options o) {
    const bool maps = o.command == "maps", rec = o.command == "record";
    if (maps) o.config.realtime = false;
    if (maps && o.config.file.empty()) throw std::runtime_error("maps needs a recording");
    Engine engine(o.config);
    Result r;
    Times times;
    size_t heard = 0, loud = 0;          // sources listed, over all maps; maps with any
    engine.start();
    if (rec) engine.record(o.seconds > 0 ? o.seconds : 1);
    const auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    const double limit = o.seconds > 0 ? o.seconds : 5;
    while (maps ? int(times.gpu.size()) < o.count : rec ? elapsed() < (o.seconds > 0 ? o.seconds : 1) + 1 : elapsed() < limit) {
        if (engine.next(r, 200)) {
            times.gpu.push_back(r.gpu_s);
            times.beam.push_back(r.gpu_beam_s);
            times.cpu.push_back(r.cpu_s);
            heard += r.sources.size();
            loud += !r.sources.empty();
        }
        const Status s = engine.status();
        if (!s.error.empty()) throw std::runtime_error(s.error);
        if (s.ended || (rec && s.packets && !engine.recording())) break;
    }
    const Status s = engine.status();
    engine.stop();
    if (rec) {
        const size_t n = engine.save(o.out);
        printf("%zu packets written, %llu lost\n", n, (unsigned long long)s.lost);
        return 0;
    }
    if (times.gpu.empty()) throw std::runtime_error("no maps: nothing received?");
    report(r, s, times);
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
    double due = 0;
    for (uint64_t i = 0; i < total; i++) {
        const auto [at, n] = packets[i % packets.size()];
        PacketHeader h;
        memcpy(&h, &file[at], sizeof h);
        h.seq = seq++;
        set_packet_time(h, time);
        time += uint64_t(h.records) * TICKS_PER_SAMPLE;
        if (uniform(rng) < o.loss) dropped++;
        else {
            memcpy(d.at(d.count), &file[at], n);
            memcpy(d.at(d.count), &h, sizeof h);
            d.size[d.count++] = int(n);
        }
        if (d.count == 16 || (i + 1 == total && d.count)) {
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
    return 0;
}

int main(int argc, char** argv) {
    try {
        const Options o = parse(argc, argv);
        if (o.command == "devices") {
            for (auto& d : Engine::devices()) printf("%s\n", d.c_str());
            return 0;
        }
        if (o.command == "play") return play(o);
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
