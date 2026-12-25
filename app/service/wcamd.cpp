// SPDX-License-Identifier: MIT
// wcamd: the one owner of the engine, the camera and the files. Clients (the screen, the command
// line, the web server) speak the protocol of ../ui-core/proto.h over a Unix socket; see
// ../README.md. One thread: the engine has its own.
#include <SDL.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <termios.h>
#include <sys/prctl.h>
#include <sys/random.h>
#include <sys/wait.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <ctime>
#include <deque>
#include <filesystem>
#include <sstream>
#include <fstream>
#include <future>
#include <memory>
#include <stdexcept>
#include "camera.h"
#include "engine.h"
#include "player.h"
#include "proto.h"
#include "store.h"

static const char* USAGE = R"(wcamd [options]
  --socket PATH    (default $XDG_RUNTIME_DIR/wcamd.sock)
  --data DIR       settings and captures (default ./wcam-data)
  --export DIR     where "export" copies to (a mounted USB stick)
  --exporter CMD   exports a clip, with its video (default wcam-ui)
  --link DIR       the array's network port, as /sys/class/net/eth0: says why no sound comes
  --file REC       play a recording, over and over; else receive: --port N (5005), --fpga IP
  --array CSV      microphone positions       --mics N (208)    --cal CSV
  --camera DEV     /dev/videoN, or "sim" (default)
  --mcu PATH       serial port of the power microcontroller (../firmware/power): battery and halt
  --on-halt CMD    run by the shell when it asks to shut down, after the files are finished
                   (default: only say so in the log)
  --hotspot CMD    run by the shell as CMD on|off, with WCAM_SSID and WCAM_PASSWORD, when phone access
                   is switched (default: nothing is run, no network is touched)
  --page URL       the phone page's address, as the screen shows it (http://10.42.0.1:8080/)
  --history S      seconds of the past kept for freeze and pre-trigger (5; 100 MB/s at 208 mics)
  --no-audio       listening makes no sound
  --sim            accept the "sim" and "quit" messages (tests)
)";

namespace {

constexpr double WINDOW_S = 0.04;          // of one map
constexpr double CLICK_BEFORE = 0.02, CLICK_AFTER = 0.03, HELD_MOST = 0.5;   // s: keys click
constexpr double FREEZE_GUARD = 0.03;      // s before a key press at which "the moment" ends
constexpr double SOURCE_HELD = 1.5;        // s a source stays listed after it was last heard
constexpr float  SAME_SOURCE = 0.09f;      // in direction cosines: about 5 deg
constexpr double CLIP_MOST = 300;          // s
constexpr size_t PAYLOAD_MOST = 8 << 20;   // bytes a client may send as one message
constexpr double SOUND_AHEAD = 0.2;        // s of a playing clip's sound given to the sound card early
constexpr size_t BACKLOG = 4 << 20;        // bytes a slow client may have waiting before frames are dropped
constexpr double MCU_STALE = 3;            // s after its last line that the battery is still vouched for
constexpr double HALT_SAVING_MOST = 20;    // s waited for raw audio; the microcontroller cuts power at 30

volatile sig_atomic_t stopping = 0;
void on_signal(int) { stopping = 1; }

double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

struct Options {
    std::string socket, data = "wcam-data", export_dir, link, exporter = "wcam-ui", camera = "sim", mcu, on_halt;
    std::string hotspot, page = "http://10.42.0.1:8080/";
    Config engine;
    bool audio = true, sim = false;
};

struct Client {
    int fd;
    std::string in, out;
    bool maps = false, frames = false, spectrum = false, dead = false;
};

struct Track {                     // a source with a lasting id
    int id;
    Peak p;
    int echo_id;
    double seen;
};

struct Map {                       // an accepted map, ready to send and to store
    double host_time = 0;
    bool frozen = false;
    Msg msg;                       // "map number time frozen nx ny span_x span_y threshold"
};

std::string floats(const std::vector<float>& v) {
    return std::string(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(float));
}
float db(float x) { return 10 * std::log10(x + 1e-20f); }

class Service {
public:
    explicit Service(const Options& o) : opt(o), store(o.data) {
        settings = default_settings();
        for (const auto& [k, v] : store.settings())
            if (settings.count(k)) settings[k] = v;
        settings["phone"] = "off";          // nobody is let in until asked again; the command is run "off"
        camera = open_camera(o.camera);
        start_engine();
        load_phrases();
        if (opt.audio) {
            SDL_AudioSpec want{};
            want.freq = AUDIO_RATE;
            want.format = AUDIO_F32SYS;
            want.channels = 1;
            want.samples = 512;
            if (SDL_InitSubSystem(SDL_INIT_AUDIO) ||
                !(speaker = SDL_OpenAudioDevice(nullptr, 0, &want, nullptr, 0)))
                fprintf(stderr, "wcamd: no sound output: %s\n", SDL_GetError());
            else
                SDL_PauseAudioDevice(speaker, 0);
        }
        if (!o.mcu.empty()) open_mcu(o.mcu);
        listen_on(o.socket);
    }
    ~Service() {
        stop_export();
        stop_clip();
        settings["phone"] = "off";                  // the Wi-Fi does not outlive us
        for (int i = 0; i < 1000 && !opt.hotspot.empty() && (hotspot_pid > 0 || hotspot_asked != 0); i++) {
            watch_hotspot();
            usleep(10000);
        }
        if (saver.valid()) saver.wait();
        flush_settings();
        for (auto& c : clients) close(c.fd);
        if (mcu >= 0) close(mcu);
        if (server >= 0) close(server), unlink(opt.socket.c_str());
    }

    void run() {
        while (!stopping) {
            poll_clients();
            const double now = now_s();
            take_frame(now);
            take_map(now);
            take_audio();
            play_on(now);
            watch_export();
            watch_hotspot();
            finish_raw();
            read_mcu(now);
            halt_when_saved(now);
            if (now >= next_state) {
                next_state = now + 0.1;
                load_phrases();
                link_fault = check_link(now);
                broadcast(state_msg(now));
                send_spectrum();
            }
            if (clip) {
                try {
                    clip->sync(now);
                    if (now - clip->start() >= CLIP_MOST) stop_clip();
                } catch (const std::exception& e) {
                    stop_clip();
                    tell("warning", "RECORDING STOPPED: STORAGE");
                    fprintf(stderr, "wcamd: %s\n", e.what());
                }
            }
            if (settings_due && now >= settings_due) flush_settings();
        }
    }

private:
    Options opt;
    Store store;
    Pairs settings;
    double settings_due = 0;

    std::unique_ptr<Engine> engine;
    Result result;
    double engine_retry = 0, last_map_at = 0, last_accepted = 0, packet_at = 0;
    uint64_t packets = 0;
    std::string link_fault;                  // why there is no sound, if the network port can tell
    std::string engine_error;
    bool frozen = false;
    double frozen_at = 0;
    uint64_t lost_seen = 0;
    double lost_until = 0;

    std::unique_ptr<Camera> camera;
    std::deque<Frame> frames;             // the last 2 s
    Frame frozen_frame;
    std::deque<Map> maps;                 // the last 2 s

    std::vector<Track> tracks;
    int selected = 0;
    Listen listening_to;
    bool listening = false, audio_on = false;
    SDL_AudioDeviceID speaker = 0;
    std::deque<double> clicks;

    std::unique_ptr<Clip> clip;
    std::string clip_id;

    // a clip being played to one client; its sound goes to the sound card
    std::unique_ptr<Player> player;
    std::string play_id;
    Pairs play_meta;
    int play_fd = -1;
    bool play_run = false;
    double play_pos = 0, play_wall = 0, play_told = 0;

    // A clip on its way to the drive, made by a process of its own: it takes minutes, and may be
    // stopped, fail or die with us; what it has not finished stays in export_tmp().
    struct Export {
        pid_t pid = -1;
        int fd = -1, percent = 0;
        std::string id, tmp, name, said, error;
    } job;

    Phrases phrases;
    std::string phrases_seen;              // of the file: to read it again when it changes
    std::string raw_path;                 // where the raw audio being recorded goes
    std::future<void> saver;

    int server = -1;
    std::vector<Client> clients;
    double next_state = 0;
    int sim_batt = -1;
    bool sim_camera_off = false;

    // the power microcontroller: its last status line (firmware/power/README.md)
    int mcu = -1;
    std::string mcu_in;
    Pairs power;
    double power_at = 0;
    double halt_since = 0;                 // 0: not asked to
    bool halted = false;                   // the command has been run
    pid_t halter = -1;

    // the camera's Wi-Fi: what the command was last run with (-1: not yet), and while it runs
    int hotspot_asked = -1;
    pid_t hotspot_pid = -1;
    Pairs credentials;                     // "ssid", "password"

    // --- phone access ---
    Msg phone_msg() const {
        if (settings.at("phone") != "on") return {"phone"};
        return {"phone", credentials.at("ssid"), credentials.at("password"), opt.page};
    }
    // Made once and kept, so that a phone remembers the network.
    void make_credentials() {
        credentials = store.phone();
        if (!credentials["ssid"].empty() && !credentials["password"].empty()) return;
        // 32 characters that are not taken for one another: 5 bits each
        const char* const letters = "abcdefghijkmnpqrstuvwxyz23456789";
        uint8_t random[20];
        if (getrandom(random, sizeof random, 0) != sizeof random) throw std::runtime_error("no random numbers");
        std::string s;
        for (uint8_t r : random) s += letters[r & 31];
        credentials = {{"ssid", "wcam-" + s.substr(16)},
                       {"password", s.substr(0, 4) + "-" + s.substr(4, 4) + "-" + s.substr(8, 4) + "-" + s.substr(12, 4)}};
        store.phone(credentials);
    }
    // Runs the command until it was last run with what the setting says; one at a time.
    void watch_hotspot() {
        if (opt.hotspot.empty()) return;
        const int want = settings.at("phone") == "on";
        if (hotspot_pid > 0) {
            int status = 0;
            if (waitpid(hotspot_pid, &status, WNOHANG) != hotspot_pid) return;
            hotspot_pid = -1;
            if (WIFEXITED(status) && !WEXITSTATUS(status)) return;
            fprintf(stderr, "wcamd: the hotspot command failed: %s %s\n", opt.hotspot.c_str(), hotspot_asked ? "on" : "off");
            tell("warning", hotspot_asked ? "PHONE ACCESS FAILED" : "PHONE ACCESS NOT SWITCHED OFF");
            if (hotspot_asked && want) {                 // say that it is off; then make sure of it
                settings["phone"] = "off";
                broadcast({"set", "phone", "off"});
                broadcast(phone_msg());
            }
            return;
        }
        if (want == hotspot_asked) return;
        hotspot_asked = want;
        // the password in the environment, not among the arguments that anyone may list
        std::vector<std::string> env;
        for (char** e = environ; *e; e++) env.push_back(*e);
        if (want) env.push_back("WCAM_SSID=" + credentials.at("ssid")), env.push_back("WCAM_PASSWORD=" + credentials.at("password"));
        std::vector<char*> envp;
        for (auto& e : env) envp.push_back(e.data());
        envp.push_back(nullptr);
        const std::string script = opt.hotspot + " \"$0\"";
        const char* command = script.c_str();
        hotspot_pid = fork();
        if (hotspot_pid == 0) {                          // only system calls until exec
            close_range(3, ~0u, 0);
            execle("/bin/sh", "sh", "-c", command, want ? "on" : "off", static_cast<char*>(nullptr), envp.data());
            _exit(127);
        }
        if (hotspot_pid < 0) fprintf(stderr, "wcamd: cannot run the hotspot command\n"), hotspot_asked = -1;
    }

    // --- power ---
    void open_mcu(const std::string& path) {
        mcu = open(path.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
        termios t{};
        if (mcu < 0 || tcgetattr(mcu, &t)) throw std::runtime_error("cannot open the serial port " + path);
        cfmakeraw(&t);
        t.c_cflag |= CLOCAL | CREAD;
        cfsetspeed(&t, B115200);
        if (tcsetattr(mcu, TCSANOW, &t)) throw std::runtime_error("cannot set up the serial port " + path);
        tcflush(mcu, TCIFLUSH);
    }
    // Lines "$S k=v ...*XX", XX the XOR of what is between $ and *. Anything else is noise.
    void read_mcu(double now) {
        if (mcu < 0) return;
        char b[512];
        const ssize_t n = read(mcu, b, sizeof b);
        if (n <= 0) return;                      // nothing there: what we know goes stale
        mcu_in.append(b, size_t(n));
        for (size_t end; (end = mcu_in.find('\n')) != std::string::npos; mcu_in.erase(0, end + 1)) {
            std::string line = mcu_in.substr(0, end);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            const size_t from = line.rfind('$'), star = line.rfind('*');
            if (from == std::string::npos || star == std::string::npos || star < from || line.size() != star + 3) continue;
            unsigned sum = 0;
            for (size_t i = from + 1; i < star; i++) sum ^= uint8_t(line[i]);
            char want[3];
            std::snprintf(want, sizeof want, "%02X", sum);
            if (line.compare(star + 1, 2, want)) continue;
            std::istringstream words(line.substr(from + 1, star - from - 1));
            std::string w;
            if (!(words >> w) || w != "S") continue;
            power.clear();
            while (words >> w)
                if (const size_t eq = w.find('='); eq != std::string::npos) power[w.substr(0, eq)] = w.substr(eq + 1);
            power_at = now;
            if (power["state"] == "halt") halt_asked(now);
            else halt_since = 0, halted = false;
        }
        if (mcu_in.size() > 512) mcu_in.clear();
    }
    // Finish what is being written. An export takes minutes and leaves nothing half done: stopped.
    void halt_asked(double now) {
        if (halt_since) return;
        halt_since = now;
        fprintf(stderr, "wcamd: the microcontroller asks to shut down (%s)\n", power["why"].c_str());
        stop_export();
        stop_clip();
        flush_settings();
    }
    void halt_when_saved(double now) {
        if (halter > 0 && waitpid(halter, nullptr, WNOHANG) == halter) halter = -1;
        if (!halt_since || halted) return;
        const bool saving = !raw_path.empty() ||
                            (saver.valid() && saver.wait_for(std::chrono::seconds(0)) != std::future_status::ready);
        if (saving && now - halt_since < HALT_SAVING_MOST) return;
        halted = true;
        flush_settings();
        sync();
        if (opt.on_halt.empty()) {
            fprintf(stderr, "wcamd: files are finished; no --on-halt command, so nothing is shut down\n");
            return;
        }
        fprintf(stderr, "wcamd: files are finished; running: %s\n", opt.on_halt.c_str());
        const char* command = opt.on_halt.c_str();
        halter = fork();
        if (halter == 0) {                          // only system calls until exec
            close_range(3, ~0u, 0);
            execl("/bin/sh", "sh", "-c", command, static_cast<char*>(nullptr));
            _exit(127);
        }
        if (halter < 0) fprintf(stderr, "wcamd: cannot run it\n");
    }

    // --- engine ---
    Settings engine_settings() const {
        Settings s = opt.engine.settings;
        s.band_lo = std::stof(settings.at("band_lo"));
        s.band_hi = std::stof(settings.at("band_hi"));
        const std::string& f = settings.at("focus");
        s.focus = f == "auto" ? -1 : std::stof(f);
        s.check = settings.at("check") == "on";
        return s;
    }
    void start_engine() {
        Config c = opt.engine;
        c.settings = engine_settings();
        engine = std::make_unique<Engine>(c);
        engine->start();
        result = Result();
        listening = false;
        frozen = false;
        lost_seen = 0;
        packets = 0;
        packet_at = now_s();
    }

    void take_frame(double now) {
        Frame f;
        if (sim_camera_off || !camera->grab(f, now)) return;
        if (clip) clip->frame(f.time, f.jpeg);
        frames.push_back(std::move(f));
        while (frames.back().time - frames.front().time > 2) frames.pop_front();
        if (!frozen) send_frame(frames.back());
    }
    void send_frame(const Frame& f) {
        Msg m{"frame", fmt_time(f.time)};
        m.blob = f.jpeg;
        for (auto& c : clients)
            if (c.frames && c.out.size() < BACKLOG) c.out += encode(m);
    }
    const Frame* frame_at(double t) const {
        const Frame* best = nullptr;
        for (const auto& f : frames)
            if (!best || std::abs(f.time - t) < std::abs(best->time - t)) best = &f;
        return best;
    }

    // "" while sound comes, or with no port to look at (a recording is played, no --link). Else
    // "missing", "off" (the port is down), "down" (no link), "slow:MBIT", "silent" (no packets).
    std::string check_link(double now) const {
        if (opt.link.empty() || !opt.engine.file.empty() || now - last_map_at <= 1) return "";
        std::error_code error;
        if (!std::filesystem::is_directory(opt.link, error)) return "missing";
        std::string carrier;
        std::ifstream(opt.link + "/carrier") >> carrier;           // cannot be read while the port is down
        if (carrier.empty()) return "off";
        if (carrier != "1") return "down";
        int speed = 0;                                             // -1 or unreadable: not known
        std::ifstream(opt.link + "/speed") >> speed;
        if (speed > 0 && speed <= 100) return "slow:" + std::to_string(speed);
        return engine && now - packet_at > 1 ? "silent" : "";
    }

    // Keys click in ultrasound: is this map's sound free of it?
    bool clicked(const Result& r, double now) {
        while (!clicks.empty() && clicks.front() < now - 2) clicks.pop_front();
        if (r.frozen || !r.host_time) return false;
        // with automatic focus a map is made of the last five
        const double from = r.host_time - (settings.at("focus") == "auto" ? 4 * WINDOW_S : 0);
        for (double c : clicks)
            if (c + CLICK_AFTER > from && c - CLICK_BEFORE < r.host_time + WINDOW_S) return true;
        return false;
    }

    void take_map(double now) {
        if (!engine) {
            if (now >= engine_retry) {
                try {
                    start_engine();
                    engine_error.clear();
                } catch (const std::exception& e) {
                    engine_error = e.what();
                    engine_retry = now + 2;
                }
            }
            return;
        }
        const Status st = engine->status();
        if (!st.error.empty()) {
            fprintf(stderr, "wcamd: engine: %s\n", st.error.c_str());
            engine_error = st.error;
            if (saver.valid()) saver.wait();             // it reads the engine
            raw_path.clear();
            maps.clear();
            tracks.clear();
            engine.reset();
            engine_retry = now + 2;
            return;
        }
        // rejected ones too: they came, so neither the link nor a silent array is to blame
        if (st.packets + st.rejected != packets) packets = st.packets + st.rejected, packet_at = now;
        if (st.lost > lost_seen) lost_seen = st.lost, lost_until = now + 5;
        if (!engine->next(result, 0)) return;
        last_map_at = now;
        if (result.frozen != frozen) return;            // made before the last freeze or unfreeze
        if (clicked(result, now) && now - last_accepted < HELD_MOST) return;
        last_accepted = now;
        track(result, now);

        Map m;
        m.host_time = result.host_time;
        m.frozen = result.frozen;
        m.msg = {"map", std::to_string(result.number), fmt_time(result.host_time), result.frozen ? "1" : "0",
                 std::to_string(result.nx), std::to_string(result.ny), fmt(result.span_x), fmt(result.span_y),
                 fmt(result.threshold)};
        m.msg.blob = floats(result.levels) + floats(result.functional);
        const std::string wire = encode(m.msg);
        for (auto& c : clients)
            if (c.maps && c.out.size() < BACKLOG) c.out += wire;
        const Msg heard = sources_msg();
        if (clip && !result.frozen) {
            clip->map(result.host_time, m.msg.blob, result.threshold);
            std::string line = "sources " + fmt_time(result.host_time - clip->start()) + " " + std::to_string(selected);
            for (size_t i = 1; i < heard.words.size(); i++) line += " " + heard.words[i];
            clip->line(line);
        }
        maps.push_back(std::move(m));
        while (maps.size() > 50) maps.pop_front();
        broadcast(heard);
        follow();
    }

    // Give each peak the id of the source it was last time, and hold the ones gone quiet.
    void track(const Result& r, double now) {
        std::vector<Track> next;
        std::vector<bool> used(tracks.size());
        std::vector<int> ids(r.sources.size());
        for (size_t i = 0; i < r.sources.size(); i++) {
            const Peak& p = r.sources[i];
            int best = -1;
            float near = SAME_SOURCE;
            for (size_t j = 0; j < tracks.size(); j++) {
                const float d = std::hypot(tracks[j].p.ux - p.ux, tracks[j].p.uy - p.uy);
                if (!used[j] && d < near) near = d, best = int(j);
            }
            if (best >= 0) used[best] = true, ids[i] = tracks[best].id;
            next.push_back({ids[i], p, 0, now});
        }
        std::vector<Track> held;
        for (size_t j = 0; j < tracks.size(); j++)
            if (!used[j] && !r.frozen && now - tracks[j].seen < SOURCE_HELD) held.push_back(tracks[j]);
        for (size_t i = 0; i < next.size(); i++) {
            if (!next[i].id) {                    // a new one: the smallest free number
                int id = 1;
                auto taken = [&](const Track& t) { return t.id == id; };
                while (std::any_of(next.begin(), next.end(), taken) || std::any_of(held.begin(), held.end(), taken)) id++;
                next[i].id = id;
            }
        }
        for (auto& t : next)
            if (t.p.echo_of >= 0 && t.p.echo_of < int(r.sources.size())) t.echo_id = next[t.p.echo_of].id;
        next.insert(next.end(), held.begin(), held.end());
        tracks = std::move(next);
    }
    Msg sources_msg() const {
        Msg m{"sources"};
        for (const auto& t : tracks)
            m.words.push_back(std::to_string(t.id) + "," + fmt(t.p.ux, 4) + "," + fmt(t.p.uy, 4) + "," +
                              fmt(t.p.level, 4) + "," + fmt(t.p.focus, 3) + "," + fmt(t.p.doubt, 3) + "," +
                              (t.p.outside ? "1" : "0") +
                              "," + std::to_string(t.echo_id ? t.echo_id : -1));
        return m;
    }

    // --- sound ---
    const Track* selected_track() const {
        for (const auto& t : tracks)
            if (t.id == selected) return &t;
        return nullptr;
    }
    // Point the engine's beam at the selected source; straight ahead if sound is wanted without one.
    // The beam costs about a tenth of a core, so it runs only for sound, or for the spectrum of a source
    // that is not the loudest (the array's spectrum is mostly the loudest one's).
    void follow() {
        if (!engine) return;
        const Track* t = selected_track();
        const bool other = t && std::any_of(tracks.begin(), tracks.end(),
                                            [&](const Track& x) { return x.p.level > t->p.level; });
        if (!other && !audio_on) {
            if (listening) {
                engine->stop_listening();
                listening = false;
                broadcast({"spectrum", "beam", "0", "0"});       // none any more
            }
            return;
        }
        Listen l;
        if (t) l.ux = t->p.ux, l.uy = t->p.uy, l.distance = t->p.focus;
        l.band_lo = std::stof(settings.at("band_lo"));
        l.band_hi = std::stof(settings.at("band_hi"));
        const Listen& o = listening_to;
        auto curvature = [](float distance) { return distance > 0 ? 1 / distance : 0.f; };
        if (listening && std::hypot(l.ux - o.ux, l.uy - o.uy) < 0.01f &&
            std::fabs(curvature(l.distance) - curvature(o.distance)) < 0.1f &&
            l.band_lo == o.band_lo && l.band_hi == o.band_hi)
            return;
        engine->listen(l);
        listening_to = l;
        listening = true;
    }
    void take_audio() {
        if (!engine || !listening) return;
        float s[2048];
        double t = 0;
        const size_t n = engine->audio(s, std::size(s), 0, &t);
        if (!n || !audio_on) return;
        for (size_t i = 0; i < n; i++)
            for (double c : clicks)
                if (t && t + double(i) / AUDIO_RATE > c - 0.01 && t + double(i) / AUDIO_RATE < c + CLICK_AFTER) s[i] = 0;
        // a clip has what is listened to, as loud as it was heard by the array, not by the volume
        if (clip && (!t || t >= clip->start())) {
            std::string pcm(n * 2, 0);
            for (size_t i = 0; i < n; i++) {
                const int16_t x = int16_t(std::lround(std::clamp(s[i], -1.f, 1.f) * 32767));
                std::memcpy(&pcm[i * 2], &x, 2);
            }
            clip->audio(t ? t : now_s(), pcm);
        }
        if (!play_run) speak(s, n, 0.2);             // a playing clip has the sound card
    }
    // `most`: s of sound that may wait in the sound card; more is dropped.
    void speak(float* s, size_t n, double most) {
        if (!speaker) return;
        const float v = std::strtof(settings.at("volume").c_str(), nullptr) / 10;
        for (size_t i = 0; i < n; i++) s[i] *= v * v;
        if (SDL_GetQueuedAudioSize(speaker) < AUDIO_RATE * most * sizeof(float))
            SDL_QueueAudio(speaker, s, Uint32(n * sizeof(float)));
    }

    // --- playing a clip ---
    Client* player_client() {
        for (auto& c : clients)
            if (c.fd == play_fd && !c.dead) return &c;
        return nullptr;
    }
    void stop_play() {
        if (play_run && speaker) SDL_ClearQueuedAudio(speaker);
        player.reset();
        play_id.clear();
        play_run = false;
    }
    // id "": stop. Else the clip at `pos`, running or standing.
    void play(Client& c, const std::string& id, double pos, bool run) {
        if (id.empty() || !store.has(id) || (clip && id == clip_id)) return stop_play();
        if (id != play_id) {
            stop_play();
            Pairs p = read_pairs(store.path(id) + "/meta");
            if (p["kind"] != "clip") return;
            player = std::make_unique<Player>(store.path(id));
            play_id = id;
            play_meta = std::move(p);
        }
        if (speaker && (play_run || run)) SDL_ClearQueuedAudio(speaker);
        play_fd = c.fd;
        play_pos = std::clamp(pos, 0.0, player->length());
        play_run = run && play_pos < player->length();
        play_wall = now_s();
        player->seek(play_pos);
        give(c);
        tell_position(c);
    }
    void tell_position(Client& c) {
        play_told = now_s();
        c.out += encode({"playing", play_id, fmt(play_pos), fmt(player->length()), play_run ? "1" : "0"});
    }
    // The picture and map of the position, as the gallery's preview.
    void give(Client& c) {
        if (c.out.size() >= BACKLOG) return;         // a slow one misses pictures
        Msg picture{"preview", play_id};
        if (player->frame(play_pos, picture.blob)) c.out += encode(picture);
        std::string floats;
        double threshold = 0;
        if (player->map(play_pos, floats, threshold)) {
            Msg map{"previewmap", play_id, play_meta["nx"], play_meta["ny"], play_meta["span_x"], play_meta["span_y"],
                    threshold < 0 ? play_meta["threshold"] : fmt(threshold)};
            map.blob = std::move(floats);
            c.out += encode(map);
        }
        std::string words;
        if (player->sources(play_pos, words)) {
            Msg heard{"previewsources", play_id};
            std::istringstream in(words);
            for (std::string w; in >> w;) heard.words.push_back(w);
            c.out += encode(heard);
        }
    }

    // --- exporting a clip ---
    void start_export(const std::string& id) {
        if (job.pid > 0) return tell("caution", "AN EXPORT IS RUNNING");
        if (halt_since) return tell("caution", "SHUTTING DOWN");
        if (clip && id == clip_id) return tell("caution", "STILL RECORDING");
        const std::string from = store.path(id), to = opt.export_dir, cannot = "error cannot run " + opt.exporter + "\n";
        const char* argv[] = {opt.exporter.c_str(), "--export-clip", from.c_str(), to.c_str(), nullptr};
        int out[2];
        if (pipe2(out, O_CLOEXEC | O_NONBLOCK)) return tell("warning", "EXPORT FAILED: " + id);
        const pid_t pid = fork();
        if (pid == 0) {                             // only system calls until exec: we have threads
            prctl(PR_SET_PDEATHSIG, SIGKILL);
            setpgid(0, 0);
            dup2(out[1], 1);                        // clears close-on-exec
            fcntl(1, F_SETFL, 0);
            close_range(3, ~0u, 0);                 // not our clients' sockets
            if (nice(10) == -1) {}
            execvp(argv[0], const_cast<char**>(argv));
            if (write(1, cannot.data(), cannot.size())) {}
            _exit(127);
        }
        close(out[1]);
        if (pid < 0) {
            close(out[0]);
            return tell("warning", "EXPORT FAILED: " + id);
        }
        setpgid(pid, pid);
        job = {pid, out[0], 0, id, export_tmp(from, to), "", "", ""};
    }
    // Its words: "progress PERCENT", "exported NAME", "error WHY".
    void read_export() {
        char b[512];
        for (ssize_t n; (n = read(job.fd, b, sizeof b)) > 0;) job.said.append(b, size_t(n));
        for (size_t end; (end = job.said.find('\n')) != std::string::npos; job.said.erase(0, end + 1)) {
            const std::string line = job.said.substr(0, end);
            if (line.rfind("progress ", 0) == 0) job.percent = std::atoi(line.c_str() + 9);
            else if (line.rfind("exported ", 0) == 0) job.name = line.substr(9);
            else if (line.rfind("error ", 0) == 0) job.error = line.substr(6);
        }
    }
    void watch_export() {
        if (job.pid < 0) return;
        read_export();
        int status = 0;
        if (waitpid(job.pid, &status, WNOHANG) != job.pid) return;
        read_export();
        if (WIFEXITED(status) && !WEXITSTATUS(status)) tell("advisory", "EXPORTED " + job.name);
        else {
            fprintf(stderr, "wcamd: export of %s: %s\n", job.id.c_str(), job.error.empty() ? "died" : job.error.c_str());
            tell("warning", "EXPORT FAILED: " + (job.error.empty() ? job.id : job.error));
            remove_unfinished();
        }
        close(job.fd);
        job = Export();
    }
    void stop_export() {
        if (job.pid < 0) return;
        kill(-job.pid, SIGKILL);
        waitpid(job.pid, nullptr, 0);
        remove_unfinished();
        close(job.fd);
        job = Export();
    }
    void remove_unfinished() {
        std::error_code gone;                       // so may the drive be
        std::filesystem::remove_all(job.tmp, gone);
    }
    void play_on(double now) {
        if (!player) return;
        Client* c = player_client();
        if (!c) return stop_play();
        if (!play_run) return;
        play_pos = std::min(play_pos + now - play_wall, player->length());
        play_wall = now;
        give(*c);
        std::string pcm;
        double at = 0;
        while (player->audio(play_pos + SOUND_AHEAD, pcm, at)) {
            std::vector<float> s(pcm.size() / 2);
            for (size_t i = 0; i < s.size(); i++) {
                int16_t x;
                std::memcpy(&x, &pcm[i * 2], 2);
                s[i] = x / 32767.f;
            }
            speak(s.data(), s.size(), SOUND_AHEAD + 0.3);
        }
        const bool end = play_pos >= player->length();
        if (end) play_run = false;                   // what is queued plays out
        if (end || now - play_told >= 0.1) tell_position(*c);
    }

    // --- the owner's phrases ---
    void load_phrases() {
        struct stat st {};
        const std::string seen = stat(store.phrases_path().c_str(), &st)
                                     ? std::to_string(errno)
                                     : std::to_string(st.st_mtim.tv_sec) + " " + std::to_string(st.st_mtim.tv_nsec) + " " +
                                           std::to_string(st.st_size) + " " + std::to_string(st.st_mode);
        if (seen == phrases_seen) return;
        phrases_seen = seen;
        phrases = read_phrases(store.phrases_path());
        if (!phrases.error.empty()) fprintf(stderr, "wcamd: %s: %s\n", store.phrases_path().c_str(), phrases.error.c_str());
        broadcast(phrases_msg());
    }
    Msg phrases_msg() const {
        Msg m{"phrases"};
        m.words.insert(m.words.end(), phrases.list.begin(), phrases.list.end());
        return m;
    }
    void send_spectrum() {
        auto send = [&](const char* which, const std::vector<float>& linear, float bin0, float bin) {
            std::vector<float> d(linear.size());
            std::transform(linear.begin(), linear.end(), d.begin(), db);
            Msg m{"spectrum", which, fmt(bin0), fmt(bin)};
            m.blob = floats(d);
            for (auto& c : clients)
                if (c.spectrum && c.out.size() < BACKLOG) c.out += encode(m);
        };
        if (!result.number) return;
        send("all", result.spectrum, result.bin0_hz, result.bin_hz);
        if (engine && listening && selected_track()) send("beam", engine->heard().spectrum, result.bin0_hz, result.bin_hz);
    }

    // --- state ---
    Msg state_msg(double now) {
        auto kv = [](const char* k, const std::string& v) { return std::string(k) + "=" + v; };
        const bool camera_ok = !sim_camera_off && !frames.empty() && now - frames.back().time < 2;
        Msg m{"state",
              kv("frozen", frozen ? "1" : "0"),
              kv("rec", clip ? fmt(now - clip->start(), 4) : "-1"),
              kv("audio", audio_on ? "1" : "0"),
              kv("disk", fmt(std::floor(store.free_mb()), 9)),
              kv("camera", camera_ok ? "1" : "0"),
              kv("nomap", !frozen && now - last_map_at > 1 ? "1" : "0"),
              kv("lost", now < lost_until ? "1" : "0"),
              kv("bad", std::to_string(engine ? engine->status().bad.size() : 0)),
              kv("error", engine_error),
              kv("phrases", phrases.error),
              kv("link", link_fault),
              kv("export", job.pid < 0 ? "" : job.id + ":" + std::to_string(job.percent))};
        if (sim_batt >= 0) m.words.push_back(kv("batt", std::to_string(sim_batt)));
        if (power_at && now - power_at < MCU_STALE) {
            auto pass = [&](const char* from, const char* to) {
                if (power.count(from)) m.words.push_back(kv(to, power.at(from)));
            };
            if (sim_batt < 0) pass("batt", "batt");
            pass("min", "batt_min");
            pass("temp", "pack_temp");
            pass("warn", "power_warn");
            if (power["src"] == "usb") m.words.push_back(kv("usb", "1"));
            if (power["state"] == "halt") {
                pass("left", "halt_left");
                m.words.push_back(kv("halt", power["why"]));
            }
        }
        return m;
    }
    void broadcast(const Msg& m) {
        const std::string wire = encode(m);
        for (auto& c : clients)
            if (c.out.size() < 2 * BACKLOG) c.out += wire;
    }
    void tell(const std::string& level, const std::string& text) { broadcast({"msg", level, text}); }

    // Not told back to its author: a turning knob would be set back by its own echo.
    void set(const std::string& k, const std::string& v, const Client& from) {
        if (!settings.count(k) || settings[k] == v) return;
        if (k == "phone" && v != "on" && v != "off") return;
        const std::string old = settings[k];
        if (k == "phone" && v == "on") make_credentials();        // may throw: then it stays off
        settings[k] = v;
        if (clip && (k == "band_lo" || k == "band_hi" || k == "focus" || k == "range" || k == "floor"))
            clip->line("set " + fmt_time(now_s() - clip->start()) + " " + k + " " + v);
        try {
            if (engine && (k == "band_lo" || k == "band_hi" || k == "focus" || k == "check")) {
                // while one end of the band moves past the other, wait for the second message
                if (std::stof(settings["band_hi"]) > std::stof(settings["band_lo"]))
                    engine->configure(engine_settings());
            }
        } catch (const std::logic_error&) {      // not a number
            settings[k] = old;
            return;
        }
        settings_due = now_s() + 0.5;            // a turning knob does not wear the flash
        for (auto& c : clients)
            if (&c != &from) c.out += encode({"set", k, v});
        if (k == "phone") broadcast(phone_msg());                 // the author too: what the codes say
    }
    void flush_settings() {
        if (!settings_due) return;
        settings_due = 0;
        try { store.settings(settings); }
        catch (const std::exception& e) {
            fprintf(stderr, "wcamd: %s\n", e.what());
            tell("caution", "SETTINGS NOT SAVED");
        }
    }

    // --- captures ---
    Pairs meta(const char* kind) const {
        char when[32];
        const std::time_t t = std::time(nullptr);
        std::strftime(when, sizeof when, "%Y-%m-%d %H:%M:%S", std::localtime(&t));
        Pairs p{{"kind", kind}, {"when", when}, {"note", ""}};
        for (const char* k : {"band_lo", "band_hi", "focus", "range", "floor", "map"}) p[k] = settings.at(k);
        std::string s;
        for (const auto& w : sources_msg().words) s += s.empty() ? "" : " ", s += w;
        p["sources"] = s.substr(std::min<size_t>(s.size(), 8));      // after "sources "
        p["selected"] = std::to_string(selected);
        return p;
    }
    static void add_grid(Pairs& p, const Msg& map) {
        p["nx"] = map.str(4), p["ny"] = map.str(5), p["span_x"] = map.str(6), p["span_y"] = map.str(7);
        p["threshold"] = map.str(8);
    }
    void freeze(double t) {
        if (!engine || frozen) return;
        try {
            engine->freeze(std::max(0.0, now_s() - t + FREEZE_GUARD));
        } catch (const std::exception&) {
            tell("caution", "NOTHING TO FREEZE YET");
            return;
        }
        frozen = true;
        frozen_at = t;
        const Frame* f = frame_at(t - FREEZE_GUARD);
        frozen_frame = f ? *f : Frame();
        if (f) send_frame(frozen_frame);
    }
    void unfreeze() {
        if (!engine || !frozen) return;
        engine->unfreeze();
        frozen = false;
        tracks.clear();
    }
    // The picture and the map as they were when the key went down (t), or as frozen.
    void capture(double t) {
        const double until = (frozen ? frozen_at : t) - FREEZE_GUARD;
        const Map* map = nullptr;
        for (const auto& m : maps)
            if (m.frozen == frozen &&
                (frozen || !m.host_time || (m.host_time + WINDOW_S <= until && m.host_time > until - 1.5)))
                map = &m;
        const Frame* frame = frozen ? &frozen_frame : frame_at(until);
        if (!map) {
            tell("caution", "NOTHING TO CAPTURE YET");
            return;
        }
        Pairs p = meta("picture");
        add_grid(p, map->msg);
        p["frozen"] = frozen ? "1" : "0";
        p["map_time"] = fmt_time(map->host_time);
        Pairs files{{"map.bin", map->msg.blob}};
        if (frame && !frame->jpeg.empty()) files["picture.jpg"] = frame->jpeg;
        const std::string id = store.picture(p, files);
        broadcast({"saved", id});
        if (settings.at("raw") == "on" && engine) {
            if (!raw_path.empty() || (saver.valid() && saver.wait_for(std::chrono::seconds(0)) != std::future_status::ready))
                tell("caution", "NO RAW AUDIO: STILL WRITING");
            else {
                engine->record(frozen ? 0 : 0.2, std::max(0.0, now_s() - t) + 0.8);
                raw_path = store.path(id) + "/raw.wcr";
            }
        }
    }
    void finish_raw() {
        if (raw_path.empty() || !engine || engine->recording()) return;
        const std::string path = raw_path;
        raw_path.clear();
        saver = std::async(std::launch::async, [this, path] {
            try {
                engine->save(path + ".tmp");
                std::rename((path + ".tmp").c_str(), path.c_str());
            } catch (const std::exception& e) { fprintf(stderr, "wcamd: %s\n", e.what()); }
        });
    }
    void start_clip() {
        if (clip) return;
        if (halt_since) return tell("caution", "SHUTTING DOWN");
        if (store.free_mb() < 100) {
            tell("warning", "STORAGE FULL");
            return;
        }
        Pairs p = meta("clip");
        if (!maps.empty()) add_grid(p, maps.back().msg);
        stop_play();
        clip_id = store.new_clip(p);
        clip = std::make_unique<Clip>(store.path(clip_id), now_s());
    }
    void stop_clip() {
        if (!clip) return;
        const double seconds = now_s() - clip->start();
        clip.reset();
        try {
            Pairs p = read_pairs(store.path(clip_id) + "/meta");
            p["seconds"] = fmt(seconds, 4);
            if (!p.count("nx") && !maps.empty()) add_grid(p, maps.back().msg);   // started before the first map
            write_pairs(store.path(clip_id) + "/meta", p);
        } catch (const std::exception& e) { fprintf(stderr, "wcamd: %s\n", e.what()); }
        broadcast({"saved", clip_id});
    }
    void send_items(Client& c) {
        c.out += encode({"items"});
        for (const auto& id : store.ids()) {
            Pairs p = read_pairs(store.path(id) + "/meta");
            c.out += encode({"item", id, p["kind"], p["when"].size() > 16 ? p["when"].substr(11, 5) : p["when"], p["note"]});
        }
        c.out += encode({"itemsend"});
    }
    void show(Client& c, const std::string& id) {
        if (!store.has(id)) return;
        Pairs p = read_pairs(store.path(id) + "/meta");
        if (p["kind"] == "clip") return play(c, id, 0, false);        // standing at its start
        stop_play();
        const size_t cells = size_t(std::atoi(p["nx"].c_str())) * std::atoi(p["ny"].c_str());
        Msg picture{"preview", id};
        picture.blob = read_file(store.path(id) + "/picture.jpg");
        c.out += encode(picture);
        Msg map{"previewmap", id, p["nx"], p["ny"], p["span_x"], p["span_y"], p["threshold"]};
        map.blob = read_file(store.path(id) + "/map.bin", cells * 8);
        c.out += encode(map);
        Msg still{"previewstill", id};                                // empty: the client is to draw it
        still.blob = read_file(store.path(id) + "/report.jpg", PAYLOAD_MOST);
        c.out += encode(still);
    }

    // --- clients ---
    void listen_on(const std::string& path) {
        sockaddr_un a{};
        a.sun_family = AF_UNIX;
        if (path.size() >= sizeof a.sun_path) throw std::runtime_error("socket path too long: " + path);
        std::strcpy(a.sun_path, path.c_str());
        const int probe = socket(AF_UNIX, SOCK_STREAM, 0);
        if (connect(probe, reinterpret_cast<sockaddr*>(&a), sizeof a) == 0) {
            close(probe);
            throw std::runtime_error("another wcamd listens on " + path);
        }
        close(probe);
        unlink(path.c_str());
        server = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK, 0);
        if (server < 0 || bind(server, reinterpret_cast<sockaddr*>(&a), sizeof a) || chmod(path.c_str(), 0660) ||
            ::listen(server, 8))
            throw std::runtime_error("cannot listen on " + path);
    }
    void poll_clients() {
        std::vector<pollfd> p{{server, POLLIN, 0}};
        for (const auto& c : clients) p.push_back({c.fd, short(POLLIN | (c.out.empty() ? 0 : POLLOUT)), 0});
        poll(p.data(), p.size(), 5);
        for (size_t i = 0; i < clients.size(); i++) {
            Client& c = clients[i];
            if (p[i + 1].revents & (POLLIN | POLLHUP | POLLERR)) {
                char b[65536];
                const ssize_t n = recv(c.fd, b, sizeof b, MSG_DONTWAIT);
                if (n > 0) c.in.append(b, size_t(n));
                else c.dead = true;
                Msg m;
                while (decode(c.in, m)) handle(c, m);
                if (c.in.size() > PAYLOAD_MOST) c.dead = true;
            }
            if (!c.out.empty()) {
                const ssize_t n = send(c.fd, c.out.data(), c.out.size(), MSG_DONTWAIT | MSG_NOSIGNAL);
                if (n > 0) c.out.erase(0, size_t(n));
                else if (errno != EAGAIN && errno != EWOULDBLOCK) c.dead = true;
            }
        }
        for (const auto& c : clients)
            if (c.dead) close(c.fd);
        clients.erase(std::remove_if(clients.begin(), clients.end(), [](const Client& c) { return c.dead; }),
                      clients.end());
        if (clients.empty() && audio_on) audio_on = false, follow();   // nobody to switch it off; clips go on
        if (p[0].revents & POLLIN) {
            const int fd = accept(server, nullptr, nullptr);
            if (fd < 0) return;
            clients.push_back({fd, "", ""});
            Client& c = clients.back();
            c.out += encode({"hello", "1"});
            for (const auto& [k, v] : settings) c.out += encode({"set", k, v});
            c.out += encode(state_msg(now_s()));
            c.out += encode(sources_msg());
            c.out += encode(phrases_msg());
            c.out += encode(phone_msg());
        }
    }
    void handle(Client& c, const Msg& m) {
        const std::string& v = m.verb();
        const double now = now_s();
        // a key's time, not from the future and not stale; 0 or none: now
        const double t = m.num(1) > now - 10 && m.num(1) <= now ? m.num(1) : now;
        try {
            if (v == "sub") {
                for (const auto& w : m.words) {
                    c.maps |= w == "maps";
                    c.frames |= w == "frames";
                    c.spectrum |= w == "spectrum";
                }
                if (c.frames && frozen && !frozen_frame.jpeg.empty()) send_frame(frozen_frame);
                if (c.maps && !maps.empty()) c.out += encode(maps.back().msg);
            } else if (v == "set") set(m.str(1), m.str(2), c);
            else if (v == "select") selected = int(m.num(1)), follow();
            else if (v == "audio") {
                audio_on = m.str(1) == "1";
                if (speaker && !audio_on) SDL_ClearQueuedAudio(speaker);
                follow();
            } else if (v == "click") {
                clicks.push_back(t);
                if (clip) clip->line("key " + fmt_time(t - clip->start()));
                if (clicks.size() > 200) clicks.pop_front();
            } else if (v == "freeze") freeze(t);
            else if (v == "unfreeze") unfreeze();
            else if (v == "capture") capture(t);
            else if (v == "rec") m.str(1) == "1" ? start_clip() : stop_clip();
            else if (v == "items") send_items(c);
            else if (v == "show") show(c, m.str(1));
            else if (v == "note" && store.has(m.str(1))) {
                Pairs p = read_pairs(store.path(m.str(1)) + "/meta");
                if (p["note"] != m.str(2)) {
                    p["note"] = m.str(2);
                    unlink((store.path(m.str(1)) + "/report.jpg").c_str());        // it has the old note
                    write_pairs(store.path(m.str(1)) + "/meta", p);
                    if (p["kind"] == "picture") broadcast({"changed", m.str(1)});
                }
            } else if (v == "annotate" && store.has(m.str(1)) && !m.blob.empty()) {
                Pairs p = read_pairs(store.path(m.str(1)) + "/meta");
                if (p["kind"] == "picture" && p["note"] == m.str(2))     // drawn from what is still so
                    write_file(store.path(m.str(1)) + "/report.jpg", m.blob);
            } else if (v == "play") play(c, m.str(1), m.num(2), m.str(3) == "1");
            else if (v == "delete" && !(clip && m.str(1) == clip_id)) {
                if (m.str(1) == play_id) stop_play();
                if (m.str(1) == job.id) stop_export();
                store.erase(m.str(1));
            } else if (v == "export_stop") {
                if (job.pid > 0) tell("advisory", "EXPORT STOPPED");
                stop_export();
            }
            else if (v == "export" && store.has(m.str(1))) {
                if (opt.export_dir.empty()) tell("caution", "NO DRIVE TO EXPORT TO");
                else if (read_pairs(store.path(m.str(1)) + "/meta")["kind"] == "clip") start_export(m.str(1));
                else {
                    tell("advisory", "EXPORTED " + store.export_to(m.str(1), opt.export_dir));
                }
            } else if (v == "get" && store.has(m.str(1))) {      // a whole file, for downloads
                const std::string name = m.str(2);
                for (const char* known : CAPTURE_FILES)
                    if (name == known) {
                        Msg f{"file", m.str(1), name};
                        f.blob = read_file(store.path(m.str(1)) + "/" + name);
                        c.out += encode(f);
                    }
            } else if (opt.sim && v == "sim") {
                if (m.str(1) == "batt") sim_batt = int(m.num(2));
                if (m.str(1) == "camera") sim_camera_off = m.str(2) == "0";
            } else if (opt.sim && v == "quit") stopping = 1;
        } catch (const std::exception& e) {          // the files
            fprintf(stderr, "wcamd: %s: %s\n", v.c_str(), e.what());
            tell("warning", "FAILED: " + v);
        }
    }
};

Options parse(int argc, char** argv) {
    Options o;
    o.engine.array_csv = WCAM_ARRAY;
    o.engine.port = 5005;
    o.engine.settings.history = 5;
    const char* run = std::getenv("XDG_RUNTIME_DIR");
    o.socket = std::string(run ? run : "/tmp") + "/wcamd.sock";
    int i = 1;
    auto value = [&]() -> std::string {
        if (i + 1 >= argc) throw std::runtime_error(std::string("missing value after ") + argv[i]);
        return argv[++i];
    };
    for (; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--socket") o.socket = value();
        else if (a == "--data") o.data = value();
        else if (a == "--export") o.export_dir = value();
        else if (a == "--exporter") o.exporter = value();
        else if (a == "--link") o.link = value();
        else if (a == "--file") o.engine.file = value();
        else if (a == "--port") o.engine.port = std::stoi(value());
        else if (a == "--fpga") o.engine.fpga = value();
        else if (a == "--array") o.engine.array_csv = value();
        else if (a == "--mics") o.engine.mics = std::stoi(value());
        else if (a == "--cal") o.engine.calibration = value();
        else if (a == "--camera") o.camera = value();
        else if (a == "--mcu") o.mcu = value();
        else if (a == "--on-halt") o.on_halt = value();
        else if (a == "--hotspot") o.hotspot = value();
        else if (a == "--page") o.page = value();
        else if (a == "--history") o.engine.settings.history = std::stof(value());
        else if (a == "--threads") o.engine.settings.threads = std::stoi(value());
        else if (a == "--device") o.engine.settings.device = value();
        else if (a == "--no-audio") o.audio = false;
        else if (a == "--sim") o.sim = true;
        else {
            fputs(USAGE, a == "--help" || a == "-h" ? stdout : stderr);
            std::exit(a == "--help" || a == "-h" ? 0 : 2);
        }
    }
    return o;
}

}

int main(int argc, char** argv) {
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);
    try {
        Service(parse(argc, argv)).run();
    } catch (const std::exception& e) {
        fprintf(stderr, "wcamd: %s\n", e.what());
        return 1;
    }
}
