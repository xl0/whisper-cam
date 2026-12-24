// SPDX-License-Identifier: MIT
// wcam-web: the phone page. One more client of wcamd's socket, and a small HTTP/1.1 server of its own.
// What the phones show is made by ui-core, as the screen's: which camera picture goes with the map,
// the map's colours, where the sources are, the words. The page only draws it. See ../README.md.
//
// GET /  /page.js  /page.css      the page
// GET /api/live?after=SEQ         answered when there is something newer than SEQ (the last answer's
//                                 X-Seq), or after a second: 4 bytes of length (little-endian), that
//                                 many of JSON, the camera's JPEG, the map as PNG
// GET /api/items                  the captures, newest first, each with its files and their sizes
// GET /file/ID/NAME               a capture's file, NAME one of CAPTURE_FILES
// POST /api/capture               take a picture
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <sys/sendfile.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include "page.h"
#include "render.h"
#include "store.h"

using namespace ui;

static const char* USAGE = R"(wcam-web [options]
  --socket PATH      wcamd's (default $XDG_RUNTIME_DIR/wcamd.sock)
  --data DIR         wcamd's --data, read only (default ./wcam-data)
  --listen ADDR:PORT an IPv4 address, the only one served (10.42.0.1:8080); port 0: any free one
It listens only while wcamd says that phone access is on.
)";

namespace {

constexpr size_t HEADER_MOST = 8192;                      // bytes of a request
constexpr size_t CONNECTIONS_MOST = 48, PEER_MOST = 12;   // in all, and from one address
constexpr double REQUEST_WITHIN = 10;                     // s for a whole request, from the last answer
constexpr double STALLED = 20;                            // s without a byte of an answer taken
constexpr double COMPOSE_EVERY = 0.1, ANSWER_WITHIN = 1;  // s: of /api/live
constexpr double CAPTURE_APART = 1;                       // s between pictures asked for by phones

volatile sig_atomic_t stopping = 0;
void on_signal(int) { stopping = 1; }
double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

std::string json_string(const std::string& s) {
    std::string o = "\"";
    for (unsigned char c : s)
        if (c == '"' || c == '\\') o += '\\', o += char(c);
        else if (c < ' ') {
            char b[8];
            std::snprintf(b, sizeof b, "\\u%04x", c);
            o += b;
        } else
            o += char(c);
    return o + "\"";
}

struct Connection {
    int fd;
    uint32_t peer;
    double deadline;
    std::string in;
    // the answer on its way: head (with a short body), then `body` or `file`
    std::string head;
    std::shared_ptr<const std::string> body;
    int file = -1;
    off_t file_at = 0, file_end = 0;
    size_t sent = 0;                       // of head and body
    bool waiting = false;                  // for something newer than `after`
    uint64_t after = 0;
    double asked = 0;
    bool last = false, dead = false;       // last: closed once the answer is out
    bool answering() const { return !head.empty(); }
};

class Web {
public:
    Web(std::string socket, std::string data, const std::string& listen) : socket_path(std::move(socket)), data(std::move(data)) {
        const size_t colon = listen.rfind(':');
        address.sin_family = AF_INET;
        host = listen.substr(0, colon);
        if (colon == std::string::npos || inet_pton(AF_INET, host.c_str(), &address.sin_addr) != 1)
            throw std::runtime_error("not an IPv4 address and port: " + listen);
        address.sin_port = htons(uint16_t(std::stoi(listen.substr(colon + 1))));
    }

    void run() {
        while (!stopping) {
            const double now = now_s();
            if (upstream < 0 && now >= next_connect) connect_service(now);
            // before the first state after a (re)connection nothing is known: as it was
            if (!u.model().state.empty()) on = u.model().settings.at("phone") == "on";
            if (on && server < 0 && now >= next_listen) start_listening(now);
            if (!on && server >= 0) stop_listening();
            follow();
            wait();
            u.tick(now_s());
            u.take();                      // nothing the logic would say is sent: the phone only watches
            answer_waiting(now_s());
        }
    }

private:
    const std::string socket_path, data;
    std::string host;
    sockaddr_in address{};

    Ui u;
    int upstream = -1;
    std::string up_in, up_out;
    bool subscribed = false;
    double next_connect = 0, next_listen = 0, composed = 0, captured = 0;

    bool on = false;                       // phone access, as wcamd last said
    int server = -1;
    std::string allowed;                   // the Host a request must name
    std::vector<Connection> connections;
    uint64_t seq = 0;
    std::shared_ptr<const std::string> view = std::make_shared<const std::string>();

    // --- wcamd ---
    void connect_service(double now) {
        next_connect = now + 0.5;
        sockaddr_un a{};
        a.sun_family = AF_UNIX;
        std::strncpy(a.sun_path, socket_path.c_str(), sizeof a.sun_path - 1);
        const int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
        if (fd < 0 || connect(fd, reinterpret_cast<sockaddr*>(&a), sizeof a)) {
            if (fd >= 0) close(fd);
            return;
        }
        fcntl(fd, F_SETFL, O_NONBLOCK);
        upstream = fd;
        subscribed = false;
    }
    void drop_service() {
        close(upstream);
        upstream = -1;
        up_in.clear(), up_out.clear();
        u.disconnected();
    }
    // Pictures and maps only while phones may see them; a subscription ends with its connection.
    void follow() {
        if (upstream < 0) return;
        if (on && !subscribed && !u.model().state.empty()) up_out += encode({"sub", "maps", "frames"}), subscribed = true;
        if (!on && subscribed) drop_service();
    }
    void receive() {
        char b[65536];
        const ssize_t n = recv(upstream, b, sizeof b, 0);
        if (n <= 0) {
            if (n == 0 || (errno != EAGAIN && errno != EINTR)) drop_service();
            return;
        }
        up_in.append(b, size_t(n));
        for (Msg m; decode(up_in, m);) u.message(m, now_s());
    }

    // --- the network ---
    void start_listening(double now) {
        next_listen = now + 0.5;           // the hotspot's address takes a while to be there
        const int fd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0), yes = 1;
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
        sockaddr_in a = address;
        socklen_t size = sizeof a;
        if (bind(fd, reinterpret_cast<sockaddr*>(&a), sizeof a) || ::listen(fd, 16) ||
            getsockname(fd, reinterpret_cast<sockaddr*>(&a), &size)) {
            close(fd);
            return;
        }
        server = fd;
        const int port = ntohs(a.sin_port);
        allowed = port == 80 ? host : host + ":" + std::to_string(port);
        fprintf(stderr, "wcam-web: listening on http://%s/\n", allowed.c_str());
    }
    void stop_listening() {
        close(server);
        server = -1;
        for (auto& c : connections) c.dead = true;
        sweep();
        fprintf(stderr, "wcam-web: phone access is off\n");
    }
    void accept_one() {
        sockaddr_in a{};
        socklen_t size = sizeof a;
        const int fd = accept4(server, reinterpret_cast<sockaddr*>(&a), &size, SOCK_NONBLOCK | SOCK_CLOEXEC);
        if (fd < 0) return;
        const uint32_t peer = a.sin_addr.s_addr;
        const size_t same = size_t(std::count_if(connections.begin(), connections.end(),
                                                 [&](const Connection& c) { return c.peer == peer; }));
        if (connections.size() >= CONNECTIONS_MOST || same >= PEER_MOST) {
            close(fd);
            return;
        }
        connections.push_back({fd, peer, now_s() + REQUEST_WITHIN});
    }
    void sweep() {
        for (auto& c : connections)
            if (c.dead) {
                close(c.fd);
                if (c.file >= 0) close(c.file);
            }
        connections.erase(std::remove_if(connections.begin(), connections.end(), [](const Connection& c) { return c.dead; }),
                          connections.end());
    }
    void wait() {
        std::vector<pollfd> p{{server, POLLIN, 0}, {upstream, short(POLLIN | (up_out.empty() ? 0 : POLLOUT)), 0}};
        for (const auto& c : connections) p.push_back({c.fd, short(POLLIN | (c.answering() ? POLLOUT : 0)), 0});
        poll(p.data(), p.size(), 20);      // a negative fd is passed over
        if (upstream >= 0 && !up_out.empty()) {
            const ssize_t n = send(upstream, up_out.data(), up_out.size(), MSG_NOSIGNAL);
            if (n > 0) up_out.erase(0, size_t(n));
        }
        if (upstream >= 0 && (p[1].revents & (POLLIN | POLLHUP | POLLERR))) receive();
        const double now = now_s();
        for (size_t i = 0; i < connections.size(); i++) {
            Connection& c = connections[i];
            if (p[i + 2].revents & (POLLIN | POLLHUP | POLLERR)) read_from(c);
            if (!c.dead && !c.answering() && !c.waiting) take_request(c);
            if (!c.dead && c.answering()) write_to(c);
            if (!c.waiting && now > c.deadline) c.dead = true;
        }
        sweep();
        if (server >= 0 && (p[0].revents & POLLIN)) accept_one();
    }
    void read_from(Connection& c) {
        char b[4096];
        const ssize_t n = recv(c.fd, b, sizeof b, 0);
        if (n > 0) c.in.append(b, size_t(n));
        else if (n == 0 || (errno != EAGAIN && errno != EINTR)) c.dead = true;
        // sent ahead of the answers: a request at most may wait
        if (c.in.size() > 2 * HEADER_MOST) c.dead = true;
    }
    void write_to(Connection& c) {
        const size_t short_part = c.head.size(), long_part = c.body ? c.body->size() : 0;
        ssize_t n = 0;
        if (c.sent < short_part)
            n = send(c.fd, c.head.data() + c.sent, short_part - c.sent, MSG_NOSIGNAL | (long_part || c.file >= 0 ? MSG_MORE : 0));
        else if (c.sent < short_part + long_part)
            n = send(c.fd, c.body->data() + (c.sent - short_part), short_part + long_part - c.sent, MSG_NOSIGNAL);
        else if (c.file >= 0 && c.file_at < c.file_end) {
            n = sendfile(c.fd, c.file, &c.file_at, size_t(c.file_end - c.file_at));
            if (n == 0) c.dead = true;             // the file is shorter than it was
        }
        if (n < 0 && errno != EAGAIN && errno != EINTR) c.dead = true;
        if (n <= 0) return;
        if (c.sent < short_part + long_part) c.sent += size_t(n);
        c.deadline = now_s() + STALLED;
        if (c.sent < short_part + long_part || (c.file >= 0 && c.file_at < c.file_end)) return;
        if (c.file >= 0) close(c.file), c.file = -1;
        c.head.clear(), c.body.reset(), c.sent = 0;
        c.deadline = now_s() + REQUEST_WITHIN;
        if (c.last) c.dead = true;
    }

    // --- requests ---
    static void respond(Connection& c, const char* status, const char* type, size_t length, const std::string& more = "") {
        c.head = std::string("HTTP/1.1 ") + status + "\r\nContent-Type: " + type + "\r\nContent-Length: " + std::to_string(length) +
                 "\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer"
                 "\r\nCross-Origin-Resource-Policy: same-origin"
                 "\r\nContent-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                 "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\r\n" +
                 more + (c.last ? "Connection: close\r\n" : "") + "\r\n";
        c.deadline = now_s() + STALLED;
    }
    static void reply(Connection& c, const char* status, const std::string& text, const char* type = "text/plain") {
        respond(c, status, type, text.size());
        c.head += text;
    }
    static void refuse(Connection& c, const char* status) {
        c.last = true;
        c.in.clear();
        reply(c, status, std::string(status) + "\n");
    }

    // One whole request off the front of c.in, if there is one.
    void take_request(Connection& c) {
        const size_t end = c.in.find("\r\n\r\n");
        if (end == std::string::npos || end + 4 > HEADER_MOST) {
            if (c.in.size() > HEADER_MOST) refuse(c, "431 Request Header Fields Too Large");
            return;
        }
        const std::string request = c.in.substr(0, end + 2);
        c.in.erase(0, end + 4);
        if (request.find('\0') != std::string::npos) return refuse(c, "400 Bad Request");

        size_t at = request.find("\r\n");
        const std::string line = request.substr(0, at);
        const size_t a = line.find(' '), b = line.rfind(' ');
        if (a == std::string::npos || b <= a + 1 || line.compare(b + 1, 7, "HTTP/1.")) return refuse(c, "400 Bad Request");
        const std::string method = line.substr(0, a), target = line.substr(a + 1, b - a - 1);
        c.last = line.substr(b + 1) != "HTTP/1.1";

        std::map<std::string, std::string> header;
        for (at += 2; at < request.size();) {
            const size_t eol = request.find("\r\n", at), colon = request.find(':', at);
            if (colon >= eol || colon == at) return refuse(c, "400 Bad Request");
            std::string name = request.substr(at, colon - at);
            std::transform(name.begin(), name.end(), name.begin(), [](unsigned char x) { return char(std::tolower(x)); });
            const size_t from = request.find_first_not_of(" \t", colon + 1), to = request.find_last_not_of(" \t", eol - 1);
            const std::string value = from < eol ? request.substr(from, to + 1 - from) : "";
            if (!header.emplace(name, value).second && (name == "host" || name == "origin" || name == "content-length"))
                return refuse(c, "400 Bad Request");
            at = eol + 2;
        }
        if (header["connection"] == "close") c.last = true;
        // no request has a body
        if (header.count("transfer-encoding") || (header.count("content-length") && header["content-length"] != "0"))
            return refuse(c, "413 Content Too Large");
        // a name that resolves to us is not ours (DNS rebinding), nor is another page in the phone's browser
        if (header["host"] != allowed) return refuse(c, "421 Misdirected Request");
        const bool post = method == "POST";
        if ((post || header.count("origin")) && header["origin"] != "http://" + allowed) return refuse(c, "403 Forbidden");
        if (post && target == "/api/capture") return capture(c);
        if (method != "GET") return refuse(c, "405 Method Not Allowed");
        route(c, target);
    }

    void route(Connection& c, const std::string& target) {
        if (target == "/") return reply(c, "200 OK", index_html, "text/html; charset=utf-8");
        if (target == "/page.js") return reply(c, "200 OK", page_js, "text/javascript; charset=utf-8");
        if (target == "/page.css") return reply(c, "200 OK", page_css, "text/css; charset=utf-8");
        if (target == "/api/items") return items(c);
        if (target.rfind("/api/live?after=", 0) == 0) {
            c.waiting = true;
            c.after = std::strtoull(target.c_str() + 16, nullptr, 10);
            c.asked = now_s();
            return;
        }
        if (target.rfind("/file/", 0) == 0) return file(c, target.substr(6));
        reply(c, "404 Not Found", "404 Not Found\n");
    }

    void capture(Connection& c) {
        const double now = now_s();
        if (upstream < 0 || u.model().state.empty()) return reply(c, "503 Service Unavailable", "no service\n");
        if (now - captured < CAPTURE_APART) return reply(c, "429 Too Many Requests", "one a second\n");
        captured = now;
        up_out += encode({"capture"});     // what comes of it, the live view says
        reply(c, "202 Accepted", "asked\n");
    }

    // --- captures, from the data directory: a file may be gigabytes, and wcamd is not to be kept by it ---
    void items(Connection& c) {
        std::string json = "[";
        try {
            std::vector<std::string> ids = capture_ids(data);
            std::reverse(ids.begin(), ids.end());
            for (const auto& id : ids) {
                const std::string dir = data + "/captures/" + id;
                Pairs meta = read_pairs(dir + "/meta");
                json += std::string(json.size() > 1 ? "," : "") + "{\"id\":" + json_string(id) + ",\"kind\":" + json_string(meta["kind"]) +
                        ",\"when\":" + json_string(meta["when"]) + ",\"note\":" + json_string(meta["note"]) +
                        ",\"seconds\":" + json_string(meta["seconds"]) + ",\"files\":{";
                std::string files;
                for (const char* name : CAPTURE_FILES) {
                    std::error_code none;
                    const auto size = std::filesystem::file_size(dir + "/" + name, none);
                    if (!none) files += (files.empty() ? "" : ",") + json_string(name) + ":" + std::to_string(size);
                }
                json += files + "}}";
            }
        } catch (const std::filesystem::filesystem_error& e) {
            fprintf(stderr, "wcam-web: %s\n", e.what());
            return reply(c, "503 Service Unavailable", "cannot read the captures\n");
        }
        reply(c, "200 OK", json + "]", "application/json");
    }
    // "ID/NAME": the path is made of digits and one of our own names, nothing of the request's besides.
    void file(Connection& c, const std::string& what) {
        const size_t slash = what.find('/');
        const std::string id = what.substr(0, slash), asked = slash == std::string::npos ? "" : what.substr(slash + 1);
        const char* name = nullptr;
        for (const char* known : CAPTURE_FILES)
            if (asked == known) name = known;
        if (!name || id.size() < 4 || id.size() > 9 || id.find_first_not_of("0123456789") != std::string::npos)
            return reply(c, "404 Not Found", "404 Not Found\n");
        const int fd = open((data + "/captures/" + id + "/" + name).c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
        struct stat st {};
        if (fd < 0 || fstat(fd, &st) || !S_ISREG(st.st_mode)) {
            if (fd >= 0) close(fd);
            return reply(c, "404 Not Found", "404 Not Found\n");
        }
        const bool jpeg = std::strstr(name, ".jpg");
        respond(c, "200 OK", jpeg ? "image/jpeg" : "application/octet-stream", size_t(st.st_size),
                "Content-Disposition: attachment; filename=\"wcam-" + id + "-" + name + "\"\r\n");
        c.file = fd;
        c.file_at = 0, c.file_end = st.st_size;
    }

    // --- the live view ---
    // What the screen's logic shows now, as the phones get it.
    void compose(double now) {
        composed = now;
        const Screen s = u.screen(now);
        const Model& m = u.model();
        const std::string jpeg = s.picture && s.blank.empty() ? m.frame : std::string();
        const std::string map = s.picture ? map_png(s, m) : std::string();
        auto texts = [](const std::vector<Text>& v) {
            std::string o = "[";
            for (const auto& t : v)
                o += std::string(o.size() > 1 ? "," : "") + "{\"text\":" + json_string(t.text) + ",\"level\":" + std::to_string(int(t.level)) + "}";
            return o + "]";
        };
        // marks in the picture's own units, w x h
        std::string markers;
        for (const auto& k : s.markers)
            markers += std::string(markers.empty() ? "" : ",") + "{\"id\":" + std::to_string(k.id) + ",\"x\":" + fmt(k.x - PICTURE.x) +
                       ",\"y\":" + fmt(k.y - PICTURE.y) + ",\"text\":" + json_string(k.text) + ",\"echo\":" + (k.echo ? "true" : "false") +
                       ",\"in\":" + (k.in ? "true" : "false") + "}";
        const std::string json = "{\"w\":" + std::to_string(PICTURE.w) + ",\"h\":" + std::to_string(PICTURE.h) +
                                 ",\"served\":" + (m.state.empty() ? "false" : "true") + ",\"blank\":" + json_string(s.blank) +
                                 ",\"status\":" + texts(s.status) + ",\"alerts\":" + texts(s.alerts) + ",\"markers\":[" + markers +
                                 "],\"jpeg\":" + std::to_string(jpeg.size()) + ",\"map\":" + std::to_string(map.size()) + "}";
        std::string body(4, 0);
        for (int i = 0; i < 4; i++) body[i] = char(json.size() >> (8 * i));
        body += json + jpeg + map;
        if (body == *view) return;
        view = std::make_shared<const std::string>(std::move(body));
        seq++;
    }
    // Each connection is sent one view at a time and asks again when it has it: a slow one gets fewer,
    // always the newest, and holds no more than that one.
    void answer_waiting(double now) {
        if (now - composed >= COMPOSE_EVERY &&
            std::any_of(connections.begin(), connections.end(), [](const Connection& c) { return c.waiting; }))
            compose(now);
        for (auto& c : connections) {
            if (!c.waiting || (c.after == seq && now - c.asked < ANSWER_WITHIN)) continue;
            c.waiting = false;
            respond(c, "200 OK", "application/octet-stream", view->size(), "X-Seq: " + std::to_string(seq) + "\r\n");
            c.body = view;
        }
    }
};

}

int main(int argc, char** argv) {
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);
    signal(SIGPIPE, SIG_IGN);                  // sendfile has no flag for it
    const char* run = std::getenv("XDG_RUNTIME_DIR");
    std::string socket = std::string(run ? run : "/tmp") + "/wcamd.sock", data = "wcam-data", listen = "10.42.0.1:8080";
    try {
        for (int i = 1; i < argc; i++) {
            const std::string a = argv[i];
            auto value = [&]() -> std::string {
                if (i + 1 >= argc) throw std::runtime_error("missing value after " + a);
                return argv[++i];
            };
            if (a == "--socket") socket = value();
            else if (a == "--data") data = value();
            else if (a == "--listen") listen = value();
            else {
                const bool asked = a == "--help" || a == "-h";
                fputs(USAGE, asked ? stdout : stderr);
                return asked ? 0 : 2;
            }
        }
        Web(socket, data, listen).run();
    } catch (const std::exception& e) {
        fprintf(stderr, "wcam-web: %s\n", e.what());
        return 1;
    }
}
