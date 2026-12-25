// SPDX-License-Identifier: MIT
// wcamctl: the screen's logic without a screen. Presses keys by name, talks to wcamd as the Qt app
// will, and writes what would be shown.
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include "render.h"

using namespace ui;

static const char* USAGE = R"(wcamctl [--socket PATH] STEP... | -      (-: steps from standard input, one a line)
  L1..L5 R1..R5 B1..B5 KL KR T1 T2 TU TD TL TR TP   tap a key    T1:800  hold for 800 ms
  KL+3 KR-2                                  turn a knob      down:T1 up:T1
  wait:S           until:TEXT   (the screen's text contains TEXT; fails after 10 s)
  show             print the screen as text                   shot:FILE.svg
  touch:X,Y        type:TEXT    drag:X0,X1 (a band on the spectrum)
  send:verb,arg..  a message to the service as it is
wcamctl mock PAGE FILE.svg    a page with made-up content, no service: live, setup, gallery, note
)";

static double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

static void save(const Ui& u, const std::string& path, double t) {
    std::ofstream f(path, std::ios::binary);
    f << render(u.screen(t), u.model());
    if (!f.flush()) throw std::runtime_error("cannot write " + path);
}

class Link {
public:
    explicit Link(const std::string& path) {
        sockaddr_un a{};
        a.sun_family = AF_UNIX;
        std::strncpy(a.sun_path, path.c_str(), sizeof a.sun_path - 1);
        fd = socket(AF_UNIX, SOCK_STREAM, 0);
        if (connect(fd, reinterpret_cast<sockaddr*>(&a), sizeof a)) throw std::runtime_error("no wcamd at " + path);
        send({"sub", "maps", "frames", "spectrum"});
    }
    void send(const Msg& m) {
        const std::string s = encode(m);
        for (size_t at = 0; at < s.size();) {
            const ssize_t n = ::send(fd, s.data() + at, s.size() - at, MSG_NOSIGNAL);
            if (n <= 0) throw std::runtime_error("wcamd went away");
            at += size_t(n);
        }
    }
    // Move messages both ways for `seconds`, keeping the interface's time.
    void pump(Ui& u, double seconds) {
        const double end = now_s() + seconds;
        do {
            u.tick(now_s());
            for (const auto& m : u.take()) send(m);
            pollfd p{fd, POLLIN, 0};
            if (poll(&p, 1, 10) > 0) {
                char b[65536];
                const ssize_t n = recv(fd, b, sizeof b, 0);
                if (n <= 0) throw std::runtime_error("wcamd went away");
                in.append(b, size_t(n));
                Msg m;
                while (decode(in, m)) u.message(m, now_s());
            }
        } while (now_s() < end);
        for (const auto& m : u.take()) send(m);
    }
private:
    int fd;
    std::string in;
};

static Key key(const std::string& name) {
    const int k = key_from_name(name);
    if (k < 0) throw std::runtime_error("no such key: " + name);
    return Key(k);
}

static void step(Ui& u, Link& link, const std::string& s) {
    const size_t colon = s.find(':');
    const std::string what = s.substr(0, colon), arg = colon == std::string::npos ? "" : s.substr(colon + 1);
    auto press = [&](Key k, double hold) {
        u.key(k, true, now_s());
        link.pump(u, hold);
        u.key(k, false, now_s());
        link.pump(u, 0.05);
    };
    if (what == "wait") link.pump(u, std::stod(arg));
    else if (what == "show") std::cout << describe(u.screen(now_s())) << std::flush;
    else if (what == "shot") save(u, arg, now_s());
    else if (what == "until") {
        for (const double end = now_s() + 10; describe(u.screen(now_s())).find(arg) == std::string::npos;) {
            if (now_s() > end) {
                std::cout << describe(u.screen(now_s()));
                throw std::runtime_error("the screen never showed: " + arg);
            }
            link.pump(u, 0.05);
        }
    } else if (what == "down" || what == "up") {
        u.key(key(arg), what == "down", now_s());
        link.pump(u, 0.05);
    } else if (what == "touch" || what == "drag") {
        const size_t comma = arg.find(',');
        const int a = std::stoi(arg), b = std::stoi(arg.substr(comma + 1));
        if (what == "touch") u.touch(a, b, now_s());
        else u.drag_band(a, b, now_s());
        link.pump(u, 0.05);
    } else if (what == "type") {
        u.type(arg);
        link.pump(u, 0.05);
    } else if (what == "send") {
        Msg m;
        std::stringstream in(arg);
        for (std::string w; std::getline(in, w, ',');) m.words.push_back(w);
        link.send(m);
        link.pump(u, 0.1);
    } else if ((s.rfind("KL+", 0) == 0 || s.rfind("KL-", 0) == 0 || s.rfind("KR+", 0) == 0 || s.rfind("KR-", 0) == 0) &&
               s.size() > 3) {
        for (int i = std::stoi(s.substr(3)); i > 0; i--) press(key(s.substr(0, 3)), 0.01);
    } else
        press(key(what), arg.empty() ? 0.05 : std::stod(arg) / 1000);
}

// Made-up content, to draw the layout without a service or a camera.
static void mock(const std::string& page, const std::string& path) {
    Ui u;
    double t = 100;
    u.message({"state", "frozen=0", "rec=42", "audio=1", "disk=52000", "camera=1", "nomap=0", "lost=0", "bad=2", "batt=72"}, t);
    u.message({"set", "band_lo", "20000"}, t);
    u.message({"set", "band_hi", "30000"}, t);
    u.message({"sources", "1,-0.33,0.12,-31,1,0.03,0,-1", "2,0.27,-0.08,-38,0,10,0,-1", "3,0.86,0.1,-35,0,10,1,-1"}, t);
    Msg map{"map", "1", "0", "0", "49", "41", "0.73", "0.62", "1e-9"};
    std::vector<float> v(2 * 49 * 41);
    for (int j = 0; j < 41; j++)
        for (int i = 0; i < 49; i++) {
            const float x = (i / 24.f - 1) * 0.73f, y = (j / 20.f - 1) * 0.62f;
            auto blob = [&](float a, float b, float g) { return g * std::exp(-((x - a) * (x - a) + (y - b) * (y - b)) / 0.004f); };
            v[j * 49 + i] = v[49 * 41 + j * 49 + i] = blob(-0.33f, 0.12f, 8e-4f) + blob(0.27f, -0.08f, 1.6e-4f);
        }
    map.blob.assign(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(float));
    u.message(map, t);
    Msg sp{"spectrum", "all", "0", "468.75"};
    std::vector<float> db(256);
    for (int i = 0; i < 256; i++) {
        const float f = i * 0.46875f;
        db[i] = -75 + 4 * std::sin(i * 1.7f) + 30 * std::exp(-(f - 24) * (f - 24) / 8) + 15 * std::exp(-f / 6);
    }
    sp.blob.assign(reinterpret_cast<const char*>(db.data()), db.size() * sizeof(float));
    u.message(sp, t);
    u.message({"saved", "0007"}, t - 10);
    auto tap = [&](Key k) { u.key(k, true, t); u.key(k, false, t); };
    if (page == "setup") tap(B5);
    else if (page == "gallery") {
        tap(B1);
        u.message({"items"}, t);
        u.message({"item", "0006", "picture", "10:41", ""}, t);
        u.message({"item", "0007", "picture", "10:44", "leak at flange"}, t);
        u.message({"itemsend"}, t);
        u.message({"preview", "0007"}, t);
        Msg p{"previewmap", "0007", "49", "41", "0.73", "0.62", "1e-9"};
        p.blob = map.blob;
        u.message(p, t);
    } else if (page == "note") {
        tap(L3);
        tap(TP);
        tap(TD);
        tap(TP);
    } else if (page != "live")
        throw std::runtime_error("no such page: " + page);
    save(u, path, t);
}

int main(int argc, char** argv) {
    try {
        const char* run = std::getenv("XDG_RUNTIME_DIR");
        std::string socket = std::string(run ? run : "/tmp") + "/wcamd.sock";
        int i = 1;
        if (i + 1 < argc && std::string(argv[i]) == "--socket") socket = argv[i + 1], i += 2;
        if (i >= argc || std::string(argv[i]) == "--help") {
            fputs(USAGE, stdout);
            return i >= argc ? 2 : 0;
        }
        if (std::string(argv[i]) == "mock" && i + 2 < argc) {
            mock(argv[i + 1], argv[i + 2]);
            return 0;
        }
        Ui u;
        Link link(socket);
        link.pump(u, 0.3);                              // settings and state first
        if (std::string(argv[i]) == "-")
            for (std::string line; std::getline(std::cin, line);) {
                if (!line.empty() && line[0] != '#') step(u, link, line);
            }
        else
            for (; i < argc; i++) step(u, link, argv[i]);
        link.pump(u, 0.1);
    } catch (const std::exception& e) {
        fprintf(stderr, "wcamctl: %s\n", e.what());
        return 1;
    }
}
