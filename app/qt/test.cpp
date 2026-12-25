// SPDX-License-Identifier: MIT
// The screen without a screen: the real View and QML, rendered into a framebuffer through
// QQuickRenderControl, with real key and mouse events; screenshots against what ui-core says.
//   ui_qt_test OUT_DIR              against a fake service in this process: the edges
//   ui_qt_test OUT_DIR --captures   the same: report pictures, playing a clip, the phrase file
//   ui_qt_test OUT_DIR --soak S     the same stream for S seconds, watching memory and CPU
//   ui_qt_test OUT_DIR --real SOCK  against a running wcamd on a scene with two leaks (./test)
// Needs eglfs without a display (./test sets it): Qt's software renderer draws no video.
#include <QCoreApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QGuiApplication>
#include <QKeyEvent>
#include <QLocalServer>
#include <QMouseEvent>
#include <QOffscreenSurface>
#include <QOpenGLContext>
#include <QOpenGLFramebufferObject>
#include <QOpenGLFunctions>
#include <QDir>
#include <QProcess>
#include <QQmlEngine>
#include <QQuickGraphicsDevice>
#include <QQuickRenderControl>
#include <QQuickRenderTarget>
#include <QQuickWindow>
#include <turbojpeg.h>
#include <unistd.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <functional>
#include <memory>
#include "store.h"
#include "view.h"

using namespace ui;

static int checks = 0, failed = 0;
static void check(bool ok, const QString& what) {
    checks++;
    if (ok) return;
    failed++;
    printf("FAILED: %s\n", qPrintable(what));
}

static double cpu_s(clockid_t clock) {
    timespec t;
    clock_gettime(clock, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}
static double rss_mb() {
    QFile f("/proc/self/statm");
    return f.open(QIODevice::ReadOnly) ? f.readAll().split(' ').at(1).toDouble() * sysconf(_SC_PAGESIZE) / 1e6 : 0;
}

// --- the scene in a framebuffer ---

class Stage {
public:
    Stage(const QString& socket, const QString& out, bool bezel = false) : out(out), view(socket, bezel) {
        surface.create();
        if (!gl.create() || !gl.makeCurrent(&surface)) qFatal("no OpenGL");
        window.setGraphicsDevice(QQuickGraphicsDevice::fromOpenGLContext(&gl));
        scene.reset(view.create(engine));
        if (!scene) qFatal("no scene");
        const QSize size = bezel ? QSize(view.layout()["bezelWidth"].toInt(), view.layout()["bezelHeight"].toInt())
                                 : QSize(WIDTH, HEIGHT);
        scene->setParentItem(window.contentItem());
        scene->setSize(size);
        window.setGeometry(0, 0, size.width(), size.height());
        window.installEventFilter(&view);
        if (!control.initialize()) qFatal("no render control");
        fbo = std::make_unique<QOpenGLFramebufferObject>(size, QOpenGLFramebufferObject::CombinedDepthStencil);
        window.setRenderTarget(QQuickRenderTarget::fromOpenGLTexture(fbo->texture(), fbo->size()));
        QObject::connect(&control, &QQuickRenderControl::renderRequested, &view, [this] { changed(); });
        QObject::connect(&control, &QQuickRenderControl::sceneChanged, &view, [this] { changed(); });
        changed();
        wait(100);
    }
    ~Stage() {
        gl.makeCurrent(&surface);
        scene.reset();
        fbo.reset();
    }

    void wait(int ms) {
        QEventLoop loop;
        QTimer::singleShot(ms, &loop, &QEventLoop::quit);
        loop.exec();
    }
    // false after `ms`
    bool until(const std::function<bool()>& what, int ms = 10000) {
        QElapsedTimer t;
        t.start();
        while (!what()) {
            if (t.elapsed() > ms) return false;
            wait(10);
        }
        return true;
    }
    Screen screen() { return view.interface().screen(View::now()); }
    bool says(const std::string& text) { return describe(screen()).find(text) != std::string::npos; }

    QImage image() {
        dirty = true;
        render();
        return fbo->toImage();
    }
    QImage shot(const QString& name) {
        const QImage i = image();
        if (!i.save(out + "/" + name + ".png")) check(false, "cannot write " + name);
        return i;
    }

    // as the device's key board and X11 give them: scan code = input code + 8
    void key_event(int evdev, bool down, Qt::KeyboardModifiers mods = {}, int qt_key = 0, const QString& text = {}) {
        QKeyEvent e(down ? QEvent::KeyPress : QEvent::KeyRelease, qt_key, mods, quint32(evdev + 8), 0, 0, text);
        QCoreApplication::sendEvent(&window, &e);
    }
    void down(Key k) {
        const Code c = key_code(k);
        Qt::KeyboardModifiers m;
        if (c.shift) m |= Qt::ShiftModifier;
        if (c.ctrl) m |= Qt::ControlModifier;
        key_event(c.evdev, true, m);
    }
    void up(Key k) { key_event(key_code(k).evdev, false); }      // the modifier has gone first
    void tap(Key k, int hold_ms = 30) {
        down(k);
        wait(hold_ms);
        up(k);
        wait(60);
    }
    void mouse(QEvent::Type type, QPointF at) {
        QMouseEvent e(type, at, at, Qt::LeftButton, type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton,
                      Qt::NoModifier);
        QCoreApplication::sendEvent(&window, &e);
    }
    void click(QPointF at) {
        mouse(QEvent::MouseButtonPress, at);
        wait(30);
        mouse(QEvent::MouseButtonRelease, at);
        wait(60);
    }

    struct Words { QString text; QRectF box; bool truncated; };
    std::vector<Words> words() {
        std::vector<Words> o;
        std::function<void(QQuickItem*)> walk = [&](QQuickItem* i) {
            if (!i->isVisible() || i->opacity() == 0) return;
            if (i->inherits("QQuickText") && !i->property("text").toString().isEmpty()) {
                const double w = i->property("contentWidth").toDouble(), h = i->property("contentHeight").toDouble();
                const int ha = i->property("effectiveHorizontalAlignment").toInt();
                const int va = i->property("verticalAlignment").toInt();
                const double x = ha & Qt::AlignRight ? i->width() - w : ha & Qt::AlignHCenter ? (i->width() - w) / 2 : 0;
                const double y = va & Qt::AlignBottom ? i->height() - h : va & Qt::AlignVCenter ? (i->height() - h) / 2 : 0;
                o.push_back({i->property("text").toString(), i->mapRectToScene(QRectF(x, y, w, h)),
                             i->property("truncated").toBool()});
            }
            for (auto* c : i->childItems()) walk(c);
        };
        walk(scene.get());
        return o;
    }

    QString out;
    View view;
    int rendered = 0;

private:
    void changed() {
        dirty = true;
        if (!queued) queued = QMetaObject::invokeMethod(&view, [this] { render(); }, Qt::QueuedConnection);
    }
    void render() {
        queued = false;
        if (!dirty || !fbo) return;
        dirty = false;
        gl.makeCurrent(&surface);
        control.polishItems();
        control.beginFrame();
        control.sync();
        control.render();
        control.endFrame();
        gl.functions()->glFinish();          // so that the times include the drawing
        rendered++;
    }
    QOpenGLContext gl;
    QOffscreenSurface surface;
    QQuickRenderControl control;
    QQuickWindow window{&control};
    QQmlEngine engine;
    std::unique_ptr<QQuickItem> scene;
    std::unique_ptr<QOpenGLFramebufferObject> fbo;
    bool dirty = true, queued = false;
};

// --- what every screenshot must satisfy ---

static QRectF qr(Rect r) { return QRectF(r.x, r.y, r.w, r.h); }

static bool drawn(const QImage& image, const QRectF& box) {
    int lo = 255, hi = 0;
    const QRect r = box.toAlignedRect().intersected(image.rect());
    for (int y = r.top(); y <= r.bottom(); y++)
        for (int x = r.left(); x <= r.right(); x++) {
            const int g = qGray(image.pixel(x, y));
            lo = std::min(lo, g), hi = std::max(hi, g);
        }
    return hi - lo > 50;
}

// Every word ui-core wants shown is there, whole, on the screen, apart from the others, and each soft
// key has its own words beside it and no other's.
static QImage page(Stage& s, const QString& name) {
    s.wait(80);
    const QImage image = s.shot(name);
    const Screen want = s.screen();
    const auto words = s.words();
    auto has = [&](const std::string& t) {
        const QString q = QString::fromStdString(t);
        if (q.isEmpty()) return;
        check(std::any_of(words.begin(), words.end(), [&](const auto& w) { return w.text == q; }),
              name + ": '" + q + "' is not on the screen");
    };
    for (const auto& t : want.status) has(t.text);
    for (size_t i = 0; i < std::min<size_t>(want.alerts.size(), 3); i++) has(want.alerts[i].text);
    for (size_t i = 0; i < std::min<size_t>(want.list.size(), 5); i++) has(want.list[i]);
    for (const auto& r : want.rows) has(r.text), has(r.value);
    for (const auto& c : want.codes) {
        has(c.title);
        for (const auto& t : c.lines) has(t);
        // the code: black where ui-core says, white everywhere else in its square, four pixels in from edges
        int wrong = 0, black = 0;
        for (int y = c.light.y + 4; y < c.light.y + c.light.h; y += 8)
            for (int x = c.light.x + 4; x < c.light.x + c.light.w; x += 8) {
                const bool dark = std::any_of(c.dark.begin(), c.dark.end(), [&](Rect r) {
                    return x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h; });
                const int g = qGray(image.pixel(x, y));
                black += dark;
                wrong += dark ? g > 40 : g < 215;
            }
        check(!wrong && black > 100, name + ": the code of " + QString::fromStdString(c.title) + " has " +
                                     QString::number(wrong) + " wrong pixels of its " + QString::number(black) + " black ones");
    }
    for (const auto& k : want.knob) has(k.text), has(k.value);
    for (const auto& m : want.markers)
        if (m.selected) has(m.text);
    has(want.title), has(want.entry), has(want.hints), has(want.clip_time);
    if (want.picture) has(want.blank);

    for (int k = 0; k < SOFT_KEYS; k++) {
        QStringList there, expected;
        for (const auto& w : words)
            if (qr(soft_rect(Key(k))).contains(w.box.center())) there << w.text;
        for (const auto& t : {want.soft[k].text, want.soft[k].value})
            if (!t.empty()) expected << QString::fromStdString(t);
        there.sort(), expected.sort();
        check(there == expected, QString("%1: beside %2 stands '%3', ui-core says '%4'")
                                     .arg(name, key_name(Key(k)), there.join("|"), expected.join("|")));
    }
    for (size_t i = 0; i < words.size(); i++) {
        const auto& a = words[i];
        check(!a.truncated, name + ": '" + a.text + "' is cut off");
        check(QRectF(-1, -1, WIDTH + 2, HEIGHT + 2).contains(a.box), name + ": '" + a.text + "' leaves the screen");
        check(drawn(image, a.box), name + ": '" + a.text + "' cannot be seen");
        for (size_t j = i + 1; j < words.size(); j++)
            check(!a.box.adjusted(2, 3, -2, -3).intersects(words[j].box.adjusted(2, 3, -2, -3)),
                  name + ": '" + a.text + "' and '" + words[j].text + "' overlap");
    }
    return image;
}

// The middle of the map's colour in the picture (the camera picture must be grey there).
static QPointF hot_spot(const QImage& image) {
    double sx = 0, sy = 0, sum = 0;
    for (int y = PICTURE.y; y < PICTURE.y + PICTURE.h - 145; y++)          // above the alerts' colours
        for (int x = PICTURE.x; x < PICTURE.x + PICTURE.w; x++) {
            const QColor c = image.pixelColor(x, y);
            const int colour = std::max({c.red(), c.green(), c.blue()}) - std::min({c.red(), c.green(), c.blue()});
            if (colour > 60) sx += colour * (x + 0.5), sy += colour * (y + 0.5), sum += colour;
        }
    return sum ? QPointF(sx / sum, sy / sum) : QPointF(-1, -1);
}
static QPointF pixel(float ux, float uy) {
    float x, y;
    project(ux, uy, x, y);
    return {x, y};
}
static double distance(QPointF a, QPointF b) { return std::hypot(a.x() - b.x(), a.y() - b.y()); }

// --- a service that does as it is told ---

static std::string jpeg(int sub, bool patches, int w = 1280, int h = 720) {
    std::vector<uint8_t> rgb(size_t(w) * h * 3, 50);
    const uint8_t colours[4][3] = {{220, 30, 30}, {30, 200, 30}, {30, 60, 220}, {200, 200, 200}};
    if (patches)                                    // one in each corner: top left, top right, bottom left, right
        for (int k = 0; k < 4; k++)
            for (int y = 0; y < h / 4; y++)
                for (int x = 0; x < w / 4; x++)
                    memcpy(&rgb[(size_t(k / 2 ? h * 3 / 4 : 0) + y) * w * 3 + ((k % 2 ? w * 3 / 4 : 0) + x) * 3],
                           colours[k], 3);
    unsigned char* o = nullptr;
    unsigned long n = 0;
    tjhandle tj = tjInitCompress();
    if (tjCompress2(tj, rgb.data(), w, 0, h, TJPF_RGB, &o, &n, sub, 85, 0)) qFatal("no JPEG");
    tjDestroy(tj);
    std::string out(reinterpret_cast<char*>(o), n);
    tjFree(o);
    return out;
}

class Fake : public QObject {
public:
    explicit Fake(const QString& path) : path(path) {
        connect(&server, &QLocalServer::newConnection, this, [this] {
            client = server.nextPendingConnection();
            connect(client, &QLocalSocket::readyRead, this, &Fake::receive);
            send({"hello", "1"});
            Msg words{"phrases"};
            words.words.insert(words.words.end(), phrases.begin(), phrases.end());
            send(words);
            for (const auto& [k, v] : settings) send({"set", k, v});
            tick(true);
        });
        connect(&timer, &QTimer::timeout, this, [this] { tick(false); });
        picture = jpeg(TJSAMP_420, false);
    }
    void start() {
        QLocalServer::removeServer(path);
        if (!server.listen(path)) qFatal("cannot listen on %s", qPrintable(path));
        timer.start(33);
    }
    void stop() {                                   // as if killed
        timer.stop();
        server.close();
        if (client) client->abort(), client->deleteLater(), client = nullptr;
        in.clear();
    }
    void send(const Msg& m) {
        if (!client || client->bytesToWrite() > 4 << 20) return;
        const std::string s = encode(m);
        client->write(s.data(), qint64(s.size()));
    }
    void frame(const std::string& data) {
        Msg m{"frame", fmt_time(View::now())};
        m.blob = data + std::to_string(++sent_frames);      // as a camera's: no two alike
        send(m);
    }
    void map_at(float ux, float uy) { at = {ux, uy}; }
    Msg map_msg(Msg m) const {
        constexpr int NX = 49, NY = 41;
        constexpr float SX = 0.73f, SY = 0.62f;
        std::vector<float> v(2 * NX * NY);
        for (int j = 0; j < NY; j++)
            for (int i = 0; i < NX; i++) {
                const float x = (i / float(NX - 1) * 2 - 1) * SX - at.x(), y = (j / float(NY - 1) * 2 - 1) * SY - at.y();
                v[j * NX + i] = v[NX * NY + j * NX + i] = std::exp(-(x * x + y * y) / 0.004f);
            }
        for (const std::string& w : {std::to_string(NX), std::to_string(NY), fmt(SX), fmt(SY), std::string("1e-9")})
            m.words.push_back(w);
        m.blob.assign(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(float));
        return m;
    }
    // a capture's files, as `get` gives them
    std::string meta(const std::string& note) const {
        std::string o;
        const std::pair<const char*, std::string> lines[] = {
            {"kind", "picture"}, {"when", "2026-12-24 14:03:11"}, {"note", note}, {"band_lo", "20000"},
            {"band_hi", "30000"}, {"focus", "auto"}, {"range", "10"}, {"floor", "off"}, {"map", "sharp"},
            {"sources", "1,-0.33,0.12,-31,1,0.03,0,-1 2,0.27,-0.08,-38,0.5,0.03,0,-1"}, {"selected", "1"}, {"nx", "49"},
            {"ny", "41"}, {"span_x", "0.73"}, {"span_y", "0.62"}, {"threshold", "1e-9"}};
        for (const auto& [k, v] : lines) o += encode({k, v});
        return o;
    }
    void play_step(double dt) {
        if (playing.empty()) return;
        if (run) pos = std::min(pos + dt, LENGTH);
        if (pos >= LENGTH) run = false;
        Msg p{"preview", playing};
        p.blob = clip_frames.empty() ? picture : clip_frames[std::min(int(pos), 9)];
        send(p);
        send(map_msg({"previewmap", playing}));
        if (!clip_frames.empty())
            send({"previewsources", playing, "1", "1,-0.33,0.12,-31,1,0.03,0,-1", "2,0.27,-0.08,-38,0.5,0.03,0,-1"});
        send({"playing", playing, fmt(pos), fmt(LENGTH), run ? "1" : "0"});
    }
    void sources_now() {
        Msg m{"sources"};
        m.words.insert(m.words.end(), sources.begin(), sources.end());
        send(m);
    }
    int count(const std::string& start) const {
        return int(std::count_if(got.begin(), got.end(), [&](const std::string& s) { return s.rfind(start, 0) == 0; }));
    }

    std::map<std::string, std::string> settings = default_settings(), state = {
        {"frozen", "0"}, {"rec", "-1"}, {"audio", "0"}, {"disk", "52000"}, {"camera", "1"}, {"nomap", "0"},
        {"lost", "0"}, {"bad", "0"}, {"batt", "72"}};
    std::vector<std::string> sources = {"1,-0.33,0.12,-31,1,0.03,0,-1", "2,0.27,-0.08,-38,0,10,0,-1", "3,0.86,0.1,-35,0,10,1,-1"};
    std::vector<std::string> got;                   // messages from the view, as words
    std::vector<Msg> items = {{"item", "0006", "picture", "10:41", ""},
                              {"item", "0007", "picture", "10:44", "leak at flange"},
                              {"item", "0008", "clip", "11:02", "bearing noise, checked, ok"}};
    std::string picture;
    bool silent = false, maps = true, frames = true;
    static constexpr double LENGTH = 10;                        // of the clip 0008
    std::string playing, note = "leak at flange", camera_shot, report, annotated_note;
    std::vector<std::string> clip_frames, phrases;              // a frame for each second: its grey says which
    double pos = 0;
    bool run = false;

private:
    void receive() {
        const QByteArray b = client->readAll();
        in.append(b.constData(), size_t(b.size()));
        Msg m;
        while (decode(in, m)) {
            std::string s;
            for (const auto& w : m.words) s += (s.empty() ? "" : " ") + w;
            got.push_back(s);
            if (m.verb() == "set") settings[m.str(1)] = m.str(2), send(m);
            if (m.verb() == "set" && m.str(1) == "phone") {
                if (m.str(2) == "on") send({"phone", "wcam-abcd", "abcd-efgh-jkmn-pqrs", "http://10.42.0.1:8080/"});
                else send({"phone"});
            } else if (m.verb() == "freeze" || m.verb() == "unfreeze") state["frozen"] = m.verb() == "freeze" ? "1" : "0";
            else if (m.verb() == "items") {
                send({"items"});
                for (const auto& i : items) send(i);
                send({"itemsend"});
            } else if (m.verb() == "show" && m.str(1) == "0008") {
                playing = "0008", pos = 0, run = false;
                play_step(0);
            } else if (m.verb() == "show") {
                playing.clear();
                Msg p{"preview", m.str(1)};
                p.blob = picture;
                send(p);
                send(map_msg({"previewmap", m.str(1)}));
                Msg still{"previewstill", m.str(1)};
                if (m.str(1) == "0007") still.blob = report;
                send(still);
            } else if (m.verb() == "play") {
                playing = m.str(1), pos = m.num(2), run = m.str(3) == "1";
                play_step(0);
            } else if (m.verb() == "get") {
                Msg f{"file", m.str(1), m.str(2)};
                if (m.str(2) == "meta") f.blob = meta(note);
                if (m.str(2) == "picture.jpg") f.blob = camera_shot;
                if (m.str(2) == "map.bin") f.blob = map_msg({"x"}).blob;
                send(f);
            } else if (m.verb() == "annotate") {
                annotated_note = m.str(2);
                report = m.blob;
            } else if (m.verb() == "select") {
                send({"spectrum", "beam", "0", "0"});
            }
        }
    }
    void tick(bool all) {
        if (silent) return;                         // a hung service
        n++;
        if (frames && state["camera"] == "1") frame(picture);
        if (run) play_step(0.033);
        if (!all && n % 3) return;
        Msg st{"state"};
        for (const auto& [k, v] : state) st.words.push_back(k + "=" + v);
        send(st);
        if (maps && state["nomap"] == "0") {
            send(map_msg({"map", std::to_string(n), fmt_time(View::now() - 0.05), state["frozen"]}));
            sources_now();
        }
        Msg sp{"spectrum", "all", "0", "468.75"};
        std::vector<float> db(256);
        for (int i = 0; i < 256; i++) {
            const float f = i * 0.46875f;
            db[i] = -75 + 4 * std::sin(i * 1.7f + n) + 30 * std::exp(-(f - 24) * (f - 24) / 8) + 15 * std::exp(-f / 6);
        }
        sp.blob.assign(reinterpret_cast<const char*>(db.data()), db.size() * sizeof(float));
        send(sp);
    }

    QString path;
    QLocalServer server;
    QPointer<QLocalSocket> client;
    QTimer timer;
    std::string in;
    QPointF at{-0.33, 0.12};
    int n = 0, sent_frames = 0;
};

// --- the tests with the fake ---

static bool near(const QImage& i, int x, int y, int r, int g, int b) {
    const QColor c = i.pixelColor(x, y);
    const bool ok = std::abs(c.red() - r) < 16 && std::abs(c.green() - g) < 16 && std::abs(c.blue() - b) < 16;
    if (!ok) printf("  pixel %d,%d is %d %d %d\n", x, y, c.red(), c.green(), c.blue());
    return ok;
}

static void edges_and_pages(const QString& out) {
    const QString sock = out + "/fake.sock";
    Fake fake(sock);
    Stage s(sock, out);

    // --- no service yet
    s.wait(300);
    QImage i = page(s, "no-service");
    check(s.says("alert NO SERVICE") && s.screen().soft[L1].text.empty(), "without a service: the warning, dark keys");

    fake.start();
    check(s.until([&] { return s.screen().markers.size() == 3 && s.view.pictures() > 3; }), "the service is found");
    check(fake.count("sub maps frames spectrum") == 1 && fake.count("select 1") == 1, "subscribed, a source selected");
    s.wait(300);
    i = page(s, "live");
    check(s.screen().alerts.empty() || s.screen().alerts[0].text == "SOURCE OUT OF VIEW", "nothing to alert");

    // --- the map lies where the sound is
    const auto all = fake.sources;
    fake.sources.clear();
    for (const QPointF at : {QPointF(0.3, 0.2), QPointF(-0.42, -0.17), QPointF(0.05, -0.2)}) {
        fake.map_at(float(at.x()), float(at.y()));
        s.wait(350);
        const QPointF hot = hot_spot(s.image()), want = pixel(float(at.x()), float(at.y()));
        // within a few pixels: the projection stretches the blob outwards, which moves its middle
        check(distance(hot, want) < 6, QString("map at %1,%2, the sound is at %3,%4")
                                           .arg(hot.x()).arg(hot.y()).arg(want.x()).arg(want.y()));
    }
    fake.sources = all;
    fake.map_at(-0.33f, 0.12f);

    // --- the camera's picture: the right way round, the right colours, in each subsampling
    fake.maps = false;
    fake.settings["view"] = "2";
    fake.send({"set", "view", "2"});
    for (int sub : {TJSAMP_420, TJSAMP_422, TJSAMP_GRAY}) {
        fake.picture = jpeg(sub, true);
        s.wait(400);
        i = s.shot(QString("video-%1").arg(sub));
        const Rect p = PICTURE;
        const int l = p.x + 100, r = p.x + p.w - 100, t = p.y + 60, b = p.y + p.h - 60;
        if (sub == TJSAMP_GRAY)
            check(near(i, l, t, 87, 87, 87) && near(i, r, b, 200, 200, 200) && near(i, p.x + 490, p.y + 275, 50, 50, 50),
                  "grey picture");
        else
            check(near(i, l, t, 220, 30, 30) && near(i, r, t, 30, 200, 30) && near(i, l, b, 30, 60, 220) &&
                      near(i, r, b, 200, 200, 200) && near(i, p.x + 490, p.y + 275, 50, 50, 50),
                  QString("colour picture, subsampling %1").arg(sub));
    }
    // the newest wins: a burst is not worked off one by one
    s.wait(100);
    fake.frames = false;
    s.wait(100);
    const unsigned before = s.view.pictures();
    const std::string small = jpeg(TJSAMP_420, false, 640, 360);
    for (int n = 0; n < 60; n++) fake.frame(small);
    // then at a camera's pace until the burst is out of ui-core's half second, which holds the picture back
    for (int n = 0; n < 14; n++) s.wait(50), fake.frame(jpeg(TJSAMP_420, true));
    s.wait(300);
    check(s.view.pictures() - before < 30, QString("a burst of 60 frames gave %1 pictures").arg(s.view.pictures() - before));
    check(near(s.image(), PICTURE.x + 100, PICTURE.y + 60, 220, 30, 30), "after the burst the last frame is shown");
    // a broken one is passed over
    fake.frame("not a picture");
    s.wait(100);
    check(near(s.image(), PICTURE.x + 100, PICTURE.y + 60, 220, 30, 30), "a broken frame changes nothing");
    fake.frames = fake.maps = true;
    fake.picture = jpeg(TJSAMP_420, false);
    fake.send({"set", "view", "0"});
    s.wait(300);

    // --- a key lights its label at once
    auto pixel_of = [&](Key k) {
        const Rect r = soft_rect(k);
        return s.image().pixelColor(r.x + r.w / 2, r.y + 10);
    };
    const QColor dark = pixel_of(R5);
    s.tap(R4), s.tap(R4);                                       // so that nothing is built during the timing
    std::vector<double> ms;
    for (int n = 0; n < 20; n++) {
        const int drawn_before = s.rendered;
        QElapsedTimer t;
        t.start();
        s.down(R4);
        while (s.rendered == drawn_before && t.elapsed() < 1000) QCoreApplication::processEvents();
        ms.push_back(t.nsecsElapsed() / 1e6);
        s.up(R4);
        s.wait(40);
    }
    s.down(R5);
    s.wait(40);
    check(pixel_of(R5) != dark, "the pressed key's label lights");
    s.shot("pressed");
    s.up(R5);
    s.wait(60);
    s.tap(R5), s.tap(R5);                                       // OVERLAY round to ALL again
    std::sort(ms.begin(), ms.end());
    printf("key event to the changed frame: median %.1f ms, worst %.1f ms\n", ms[ms.size() / 2], ms.back());

    // --- pages, by real key events
    s.tap(B5);
    check(s.view.interface().page() == Page::setup, "Shift+F17 is B5: setup");
    page(s, "setup");
    s.tap(TD);
    check(s.screen().rows[1].cursor, "stick down");
    for (int k = 0; k < 12; k++) s.tap(TD);                 // to the last row: PHONE ACCESS
    s.tap(TR);
    check(s.until([&] { return s.screen().codes.size() == 2; }), "phone access on: two codes");
    page(s, "setup-phone");
    s.tap(TL);
    check(s.until([&] { return s.screen().codes.empty(); }), "off: the list again");
    for (int k = 0; k < 12; k++) s.tap(TU);                 // the next visit starts at the top
    s.tap(TD);
    s.tap(B3);
    check(s.view.interface().page() == Page::live, "B3 back, its Shift released first");

    s.tap(B1);
    check(s.until([&] { return s.screen().rows.size() == 3 && !s.view.interface().model().preview.empty(); }), "gallery");
    s.wait(300);
    i = page(s, "gallery");
    check(distance(hot_spot(i), pixel(-0.33f, 0.12f)) < 6, "the gallery's map");
    s.tap(R4);
    page(s, "delete");
    s.tap(B3);
    check(s.view.interface().page() == Page::gallery && fake.count("delete") == 0, "kept");
    s.tap(L3);
    s.tap(TP);
    check(s.view.interface().page() == Page::note, "note");
    s.wait(100);
    page(s, "note");
    // an ordinary keyboard types into it
    s.key_event(22, true, {}, Qt::Key_U, "u"), s.key_event(22, false);
    s.key_event(2, true, {}, Qt::Key_1, "1"), s.key_event(2, false);
    s.key_event(14, true, {}, Qt::Key_Backspace, "\b"), s.key_event(14, false);
    check(s.screen().entry == "bearing noise, checked, ok leaku_", "typed: " + QString::fromStdString(s.screen().entry));
    s.tap(L1);
    page(s, "note-spell");
    s.tap(L3);
    check(fake.count("note 0008") == 1, "the note is sent");
    s.tap(B3);
    check(s.view.interface().page() == Page::live, "live");

    // the same with an ordinary keyboard: 1 is L1, X is B2, Space the trigger
    s.key_event(2, true, {}, Qt::Key_1, "1"), s.wait(30), s.key_event(2, false), s.wait(60);
    check(fake.count("freeze ") == 1, "key 1 freezes");
    auto agreed = [&] { s.wait(500); };                         // until the service's state says the same
    agreed();
    s.key_event(57, true, {}, Qt::Key_Space, " "), s.wait(30), s.key_event(57, false), s.wait(60);
    check(fake.count("unfreeze") == 1, "Space: live again");
    agreed();
    s.key_event(183, true);                                     // F13 held, the key board repeating
    for (int n = 0; n < 5; n++) {
        QKeyEvent e(QEvent::KeyPress, Qt::Key_F13, {}, 191, 0, 0, {}, true);
        s.view.eventFilter(nullptr, &e);
    }
    s.key_event(183, false);
    s.wait(300);
    check(fake.count("freeze ") == 2, "a repeated key acts once");
    s.tap(L1);

    // every key of an ordinary keyboard, by its place; each on a fresh view, so that no page is in the way
    const std::pair<int, Key> places[] = {
        {2, L1}, {3, L2}, {4, L3}, {5, L4}, {6, L5}, {7, R1}, {8, R2}, {9, R3}, {10, R4}, {11, R5},
        {59, L1}, {60, L2}, {61, L3}, {62, L4}, {63, L5}, {64, R1}, {65, R2}, {66, R3}, {67, R4}, {68, R5},
        {44, B1}, {45, B2}, {46, B3}, {47, B4}, {48, B5}, {1, B3},          // Z X C V B, Esc
        {30, KL_CCW}, {31, KL_PUSH}, {32, KL_CW}, {36, KR_CCW}, {37, KR_PUSH}, {38, KR_CW},     // A S D, J K L
        {57, T1}, {33, T2}, {103, TU}, {108, TD}, {105, TL}, {106, TR}, {28, TP}, {14, TL}};
    for (const auto& [evdev, k] : places) {
        View v("none", false);
        auto held = [&](QEvent::Type type) {
            QKeyEvent e(type, 0, {}, quint32(evdev + 8), 0, 0);
            v.eventFilter(nullptr, &e);
            return v.screen()["held"].toStringList();
        };
        check(held(QEvent::KeyPress) == QStringList{key_name(k)} && held(QEvent::KeyRelease).isEmpty(),
              QString("PC key %1 is %2").arg(evdev).arg(key_name(k)));
    }

    // --- the fullest screen: everything on, the other hand, all alerts
    fake.state["rec"] = "299", fake.state["audio"] = "1", fake.state["frozen"] = "1", fake.state["batt"] = "3";
    fake.state["bad"] = "12", fake.state["lost"] = "1", fake.state["disk"] = "500";
    for (const auto& [k, v] : std::map<std::string, std::string>{{"floor", "-100"}, {"band_lo", "34800"},
                                                                {"band_hi", "44800"}, {"range", "30"}, {"hand", "left"}})
        fake.send({"set", k, v});
    fake.sources = {"1,-0.33,0.12,-31,1,0.03,0,-1", "2,0.27,-0.08,-38,0.33,0.03,0,-1", "3,0.86,0.1,-35,0,10,1,-1",
                    "4,0.7,-0.3,-41,5,0.03,0,0", "5,-0.6,-0.25,-44,3,0.03,0,-1", "6,-0.1,0.45,-47,0,10,0,-1"};
    s.wait(400);
    page(s, "full");
    fake.sources = all;
    fake.state["rec"] = "-1", fake.state["audio"] = "0", fake.state["frozen"] = "0", fake.state["batt"] = "72";
    fake.state["bad"] = "0", fake.state["lost"] = "0", fake.state["disk"] = "52000";
    for (const char* k : {"floor", "band_lo", "band_hi", "range", "hand"}) fake.send({"set", k, default_settings().at(k)});
    s.wait(300);

    // --- touch
    const size_t sent = fake.got.size();
    s.click(pixel(0.27f, -0.08f) + QPointF(25, 10));
    check(s.view.interface().selected() == 2, "a tap selects the marker");
    const int y = SPECTRUM.y + 40;
    s.mouse(QEvent::MouseButtonPress, {double(SPECTRUM.x + SPECTRUM.w / 5), double(y)});
    s.mouse(QEvent::MouseMove, {double(SPECTRUM.x + SPECTRUM.w * 2 / 5), double(y)});
    s.mouse(QEvent::MouseButtonRelease, {double(SPECTRUM.x + SPECTRUM.w * 2 / 5), double(y)});
    s.wait(150);
    check(fake.got.size() > sent && fake.count("set band_lo 20000") >= 1 && fake.count("set band_hi 40000") >= 1,
          "a drag on the spectrum sets the band");
    page(s, "band");
    s.click(qr(soft_rect(B5)).center());
    check(s.view.interface().page() == Page::setup, "a tap on a label");
    s.click(qr(row_rect(Page::setup, 4)).center());
    check(s.screen().rows[4].cursor, "a tap on a line");
    s.click(qr(soft_rect(B3)).center());

    // --- no camera, no map
    fake.state["camera"] = "0";
    s.wait(300);
    i = page(s, "no-camera");
    check(s.says("alert NO CAMERA") && near(i, PICTURE.x + 100, PICTURE.y + 450, 27, 33, 39), "no camera: no stale picture");
    check(distance(hot_spot(i), pixel(-0.33f, 0.12f)) < 40, "no camera: the map stays");
    fake.state["camera"] = "1", fake.state["nomap"] = "1";
    s.wait(300);
    i = page(s, "no-map");
    check(hot_spot(i).x() < 0 && s.screen().markers.empty(), "no sound data: no stale map");
    fake.state["link"] = "down";                                // the longest of the reasons
    check(s.until([&] { return s.says("alert NO SOUND: NO LINK TO ARRAY, CHECK CABLE [warning]"); }), "and why");
    page(s, "no-link");
    fake.state["link"] = "";
    fake.state["nomap"] = "0";
    check(s.until([&] { return s.screen().markers.size() == 3; }), "the map comes back");

    // --- a slow service
    fake.silent = true;
    s.wait(2400);
    i = page(s, "hung");
    check(s.says("alert NO SERVICE") && hot_spot(i).x() < 0, "hung: the warning, no map");
    check(s.says("status BATT --") && !s.says("BATT 72"), "hung: the battery's last value is not shown");
    s.tap(B5);
    check(s.view.interface().page() == Page::setup, "hung: the keys still work");
    s.tap(B3);
    fake.silent = false;
    check(s.until([&] { return !s.says("NO SERVICE") && s.screen().markers.size() == 3; }), "it speaks again");

    // --- killed while in use, and started again
    s.tap(B1);
    s.wait(200);
    fake.stop();
    check(s.until([&] { return s.says("NO SERVICE"); }, 500), "killed: the warning at once");
    s.wait(200);
    page(s, "killed-gallery");
    s.tap(B3);
    page(s, "killed");
    check(s.screen().blank == "NO PICTURE", "killed: no stale picture");
    s.tap(B1);
    const int selects = fake.count("select"), lists = fake.count("items"), freezes = fake.count("freeze");
    s.tap(L1);
    s.wait(1200);
    fake.start();
    check(s.until([&] { return fake.count("items") > lists && s.screen().rows.size() == 3; }), "back: the gallery again");
    s.tap(B3);
    check(s.until([&] { return fake.count("select") > selects && s.screen().markers.size() == 3; }), "back: live");
    check(fake.count("freeze") == freezes, "nothing pressed without a service is sent later");

    // --- what it costs (software rendering: says little about the device)
    s.wait(500);
    const int r0 = s.rendered;
    const unsigned p0 = s.view.pictures();
    const double w0 = View::now(), c0 = cpu_s(CLOCK_PROCESS_CPUTIME_ID), m0 = cpu_s(CLOCK_THREAD_CPUTIME_ID);
    s.wait(5000);
    const double wall = View::now() - w0, cpu = cpu_s(CLOCK_PROCESS_CPUTIME_ID) - c0,
                 own = cpu_s(CLOCK_THREAD_CPUTIME_ID) - m0;
    const int frames = s.rendered - r0;
    printf("1280x720 frames at 30/s, maps and spectra at 10/s, %s: %.1f drawn/s, %.1f pictures/s, "
           "CPU %.1f ms a drawn frame (GUI thread with the fake service %.1f), %.0f %% of a core\n",
           "llvmpipe 2 threads", frames / wall, (s.view.pictures() - p0) / wall, 1000 * cpu / std::max(frames, 1),
           1000 * own / std::max(frames, 1), 100 * cpu / wall);
    // software rendering on a busy machine sets the pace: most frames drawn must show a new picture
    check(s.view.pictures() - p0 > unsigned(frames) / 2, "the video keeps up");

    // --- the bezel: its caps press the keys
    fake.stop();
    Fake other(out + "/bezel.sock");                           // the first screen still looks for `sock`
    Stage b(out + "/bezel.sock", out, true);
    other.start();
    check(b.until([&] { return b.screen().markers.size() == 3 && b.view.pictures() > 3; }, 20000), "bezel: connected");
    b.wait(300);
    const QVariantMap layout = b.view.layout();
    QStringList names;
    for (const QVariant& v : layout["keys"].toList()) {
        const QVariantMap k = v.toMap();
        names << k["key"].toString();
    }
    for (int k = 0; k < NKEYS; k++) check(names.contains(key_name(Key(k))), QString("no cap for ") + key_name(Key(k)));
    auto cap = [&](const QString& name) {
        for (const QVariant& v : layout["keys"].toList()) {
            const QVariantMap k = v.toMap();
            if (k["key"] == name)
                return QPointF(k["x"].toInt() + k["w"].toInt() / 2, k["y"].toInt() + k["h"].toInt() / 2);
        }
        return QPointF();
    };
    b.click(cap("B5"));
    check(b.view.interface().page() == Page::setup, "bezel: B5");
    b.click(cap("B3"));
    b.mouse(QEvent::MouseButtonPress, cap("L1"));
    b.wait(100);
    b.shot("bezel");
    b.mouse(QEvent::MouseButtonRelease, cap("L1"));
    b.wait(100);
    check(other.count("freeze ") == 1, "bezel: L1 freezes");
    b.click(QPointF(layout["screenX"].toInt(), layout["screenY"].toInt()) + qr(soft_rect(B1)).center());
    check(b.view.interface().page() == Page::gallery, "bezel: touch on the screen");
    other.stop();
}

// --- report pictures, playing a clip, the phrase file ---

static void captures(const QString& out) {
    const QString sock = out + "/captures.sock";
    Fake fake(sock);
    fake.picture = jpeg(TJSAMP_420, false);
    fake.camera_shot = jpeg(TJSAMP_422, true, 1920, 1080);
    fake.map_at(-0.33f, 0.12f);
    for (int n = 0; n < 10; n++) {                            // grey 40 + 20 n
        std::vector<uint8_t> grey(640 * 360, uint8_t(40 + 20 * n));
        unsigned char* o = nullptr;
        unsigned long size = 0;
        tjhandle tj = tjInitCompress();
        if (tjCompress2(tj, grey.data(), 640, 0, 360, TJPF_GRAY, &o, &size, TJSAMP_GRAY, 90, 0)) qFatal("no JPEG");
        fake.clip_frames.emplace_back(reinterpret_cast<char*>(o), size);
        tjFree(o);
        tjDestroy(tj);
    }
    Stage s(sock, out);
    fake.start();
    check(s.until([&] { return s.screen().markers.size() == 3; }), "connected");

    // --- a saved capture gets its report picture
    fake.send({"saved", "0007"});
    check(s.until([&] { return !fake.report.empty(); }), "a report picture is sent");
    check(fake.annotated_note == "leak at flange", "with the note it shows");
    QImage r;
    check(r.loadFromData(reinterpret_cast<const uchar*>(fake.report.data()), int(fake.report.size()), "JPEG"),
          "it is a JPEG");
    r = r.convertToFormat(QImage::Format_RGB32);
    r.save(out + "/report.png");
    const double k = 1920.0 / PICTURE.w;                     // its pixels to a screen pixel
    const int h = 1080;
    check(r.width() == 1920 && r.height() > h + 100 && r.height() < h + 300,
          QString("the camera's size, with lines under it: %1 x %2").arg(r.width()).arg(r.height()));
    auto at = [&](float ux, float uy) { return (pixel(ux, uy) - QPointF(PICTURE.x, PICTURE.y)) * k; };
    check(near(r, 100, 100, 220, 30, 30) && near(r, 1820, 100, 30, 200, 30) && near(r, 100, h - 100, 30, 60, 220),
          "the camera picture, the right way round");
    // the map's colour, around the loud source and nowhere in its mirror places
    auto colour = [&](QPointF c, int reach) {
        double sx = 0, sy = 0, n = 0;
        for (int y = int(c.y()) - reach; y < c.y() + reach; y++)
            for (int x = int(c.x()) - reach; x < c.x() + reach; x++) {
                const QColor q = r.pixelColor(x, y);
                if (q.red() > 150 && q.green() < 120 && q.blue() < 120) sx += x, sy += y, n++;
            }
        return n > 100 ? QPointF(sx / n, sy / n) : QPointF(-1, -1);
    };
    const QPointF loud = at(-0.33f, 0.12f), hot = colour(loud, 120);
    check(distance(hot, loud) < 12, QString("the map at %1,%2, the sound at %3,%4").arg(hot.x()).arg(hot.y())
                                        .arg(loud.x()).arg(loud.y()));
    check(colour(at(0.33f, 0.12f), 80).x() < 0 && colour(at(-0.33f, -0.12f), 80).x() < 0, "no map elsewhere");
    for (const auto& [ux, uy, radius] : {std::tuple(-0.33f, 0.12f, 28), std::tuple(0.27f, -0.08f, 17)}) {
        const QPointF c = at(ux, uy) + QPointF(0, radius * k);         // the bottom of its ring
        const QColor q = r.pixelColor(int(c.x()), int(c.y()));
        check(q.red() > 200 && q.green() > 200 && q.blue() > 200, QString("a ring at %1,%2").arg(c.x()).arg(c.y()));
        check(drawn(r, QRectF(at(ux, uy) + QPointF((radius + 12) * k, -10), QSizeF(120, 20))), "with its level");
    }
    check(drawn(r, QRectF(20, h + 10, 600, r.height() - h - 20)), "lines under the picture");
    int cyan = 0;
    for (int y = h; y < r.height(); y++)
        for (int x = 0; x < 600; x++) {
            const QColor q = r.pixelColor(x, y);
            cyan += q.green() > 150 && q.blue() > 150 && q.red() < 130;
        }
    check(cyan > 200, "the note among them");

    // --- the gallery shows it; the range knob the map itself; a new note, a new picture
    s.tap(B1);
    s.wait(200);
    s.tap(TU);                                                // from the clip to 0007
    check(s.until([&] { return s.screen().still; }), "the gallery shows the report picture");
    s.wait(500);
    QImage i = page(s, "report-gallery");
    const double scale = double(PICTURE.h - 46) / r.height();            // fitted under the title
    const int left = PICTURE.x + int((PICTURE.w - r.width() * scale) / 2);
    check(near(i, left + int(100 * scale), PICTURE.y + 46 + int(200 * scale), 220, 30, 30), "its camera picture there");
    s.tap(KR_CW);
    s.wait(300);
    check(!s.screen().still && s.screen().map, "range: the map itself");
    page(s, "report-range");
    s.tap(KR_PUSH);
    check(s.screen().still, "push: the report picture again");
    fake.note = "other";
    fake.report.clear();
    fake.send({"changed", "0007"});
    check(s.until([&] { return !fake.report.empty() && fake.annotated_note == "other"; }), "drawn again with the new note");

    // --- a clip
    s.tap(TD);
    check(s.until([&] { return s.screen().clip_len > 0; }), "the clip is open");
    s.wait(300);
    i = page(s, "clip");
    auto grey = [&] { return s.image().pixelColor(PICTURE.x + 100, PICTURE.y + 300).red(); };
    check(std::abs(grey() - 40) < 8 && s.says("key L1 PLAY") && s.says("clip 0:00 / 0:10"), "standing at its start");
    check(distance(hot_spot(i), pixel(-0.33f, 0.12f)) < 6, "with its map");
    for (const auto& [text, ux, uy, radius] : {std::tuple("-31 dB  ~1 m", -0.33f, 0.12f, 28),
                                               std::tuple("-38 dB  ~0.5 m", 0.27f, -0.08f, 17)}) {
        const auto words = s.words();
        check(std::any_of(words.begin(), words.end(), [&](const auto& w) { return w.text == text; }),
              QString("the clip's source: %1").arg(text));
        const QPointF c = pixel(ux, uy) + QPointF(0, radius - 1);
        const QColor q = i.pixelColor(int(c.x()), int(c.y()));
        check(q.red() > 200 && q.green() > 200 && q.blue() > 200, QString("its ring at %1,%2").arg(c.x()).arg(c.y()));
    }

    // --- on its way to the drive
    s.tap(R1);
    check(fake.count("export 0008") == 1, "EXPORT asks for it");
    fake.state["export"] = "0008:40";
    check(s.until([&] { return s.says("key R1 STOP EXPORT") && s.says("status EXPORT 40 % [advisory]"); }),
          "how far it is, and a key to stop");
    page(s, "exporting");
    s.tap(R1);
    check(fake.count("export_stop") == 1, "which stops it");
    fake.state["export"] = "";
    check(s.until([&] { return s.says("key R1 EXPORT"); }), "EXPORT again");
    s.tap(L1);
    check(fake.count("play 0008 0 1") == 1, "L1 plays");
    check(s.until([&] { return s.view.interface().model().clip_pos > 2.2; }), "the position runs");
    s.wait(100);
    check(grey() > 70, "and the picture changes");
    page(s, "clip-playing");
    check(s.says("key L1 PAUSE"), "L1 pauses");
    s.tap(TP);
    s.wait(200);
    check(!fake.run && s.says("key L1 PLAY"), "SELECT pauses");
    const double was = fake.pos;
    s.tap(TR);
    s.tap(TR);
    check(std::abs(fake.pos - was - 2) < 0.01, "stick right: on");
    s.tap(TL);
    check(std::abs(fake.pos - was - 1) < 0.01, "stick left: back");
    s.click({CLIP_BAR.x + CLIP_BAR.w * 0.75, CLIP_BAR.y + CLIP_BAR.h / 2.0});
    s.wait(400);
    check(std::abs(fake.pos - 7.5) < 0.05 && std::abs(grey() - 180) < 10,
          QString("a touch on the bar: %1 s, grey %2").arg(fake.pos).arg(grey()));
    i = s.shot("clip-75");
    const int y = CLIP_BAR.y + CLIP_BAR.h / 2;
    check(near(i, CLIP_BAR.x + CLIP_BAR.w * 7 / 10, y, 27, 127, 146) && near(i, CLIP_BAR.x + CLIP_BAR.w * 9 / 10, y, 27, 33, 39),
          "the bar is filled to there");
    s.tap(B3);
    check(fake.playing.empty(), "leaving the gallery stops it");

    // --- the owner's phrases, and a file that cannot be used
    const std::string longest = "compressed air leak at the flange, unit7";          // 40 characters
    fake.phrases = {longest, "W\xc3\xbc" "rmetauscher", "ok"};
    Msg words{"phrases"};
    words.words.insert(words.words.end(), fake.phrases.begin(), fake.phrases.end());
    fake.send(words);
    fake.send({"saved", "0007"});
    s.wait(200);
    s.tap(L3);
    s.tap(TP);
    check(s.screen().rows.size() == 3 && s.screen().entry == "leak at flange " + longest + "_", "the file's phrases");
    page(s, "phrases");
    s.tap(B3);
    fake.state["phrases"] = "line 3 is over 40 characters";
    check(s.until([&] { return s.says("alert PHRASE FILE NOT USED: line 3 is over 40 characters [caution]"); }),
          "a caution says why");
    page(s, "phrases-bad");
    fake.stop();
}

// --- a clip exported by wcam-ui: the files here, the video for check_video.py ---

// A clip of 4 s in `dir`, as wcamd writes one: a grey for each second, a source that moves at 2 s,
// sound from 0.5 to 1.5 and 2.5 to 3.5 s. `old`: as before sources and sound were logged, and cut off.
static void make_clip(const QString& dir, Fake& fake, bool old) {
    QDir().mkpath(dir);
    Clip clip(dir.toStdString(), 0);
    Pairs meta = {{"kind", "clip"}, {"when", "2026-12-24 14:03:11"}, {"note", "on the drive"}, {"band_lo", "20000"},
                  {"band_hi", "30000"}, {"focus", "auto"}, {"range", "10"}, {"floor", "off"}, {"map", "sharp"},
                  {"nx", "49"}, {"ny", "41"}, {"span_x", "0.73"}, {"span_y", "0.62"}, {"threshold", "1e-9"}};
    meta["uid"] = old ? "0010abcd" : "0009abcd";      // any mark of its own
    if (!old) meta["seconds"] = "4";
    write_pairs(dir.toStdString() + "/meta", meta);
    for (int k = 0; k < 40; k++) {
        const double t = k / 10.0;
        std::vector<uint8_t> grey(640 * 360, uint8_t(40 + 40 * (k / 10)));
        unsigned char* o = nullptr;
        unsigned long size = 0;
        tjhandle tj = tjInitCompress();
        if (tjCompress2(tj, grey.data(), 640, 0, 360, TJPF_GRAY, &o, &size, TJSAMP_GRAY, 90, 0)) qFatal("no JPEG");
        clip.frame(t, std::string(reinterpret_cast<char*>(o), size));
        tjFree(o);
        tjDestroy(tj);
        fake.map_at(k < 20 ? -0.33f : 0.27f, k < 20 ? 0.12f : -0.08f);
        clip.map(t, fake.map_msg({"x"}).blob, 1e-9);
        if (old) continue;
        clip.line("sources " + fmt_time(t) + (k < 20 ? " 1 1,-0.33,0.12,-31,1,0.03,0,-1" : " 2 2,0.27,-0.08,-38,0.5,0.03,0,-1"));
        if (k == 20) clip.line("set " + fmt_time(t) + " range 20");
        for (int c = k * 10; c < k * 10 + 10; c++) {            // pieces of 10 ms
            if (!((c >= 50 && c < 150) || (c >= 250 && c < 350))) continue;
            std::vector<int16_t> x(480);
            for (int i = 0; i < 480; i++) x[i] = int16_t((c * 480 + i) % 200 * 100 - 10000);
            clip.audio(c / 100.0, std::string(reinterpret_cast<const char*>(x.data()), 960));
        }
    }
}

struct Ran {
    int status;
    QStringList said;
};
static Ran exporter(const QStringList& args, const QString& shell = "") {
    QProcess p;
    const QString program = QCoreApplication::applicationDirPath() + "/wcam-ui";
    QStringList a = QStringList{"--export-clip"} + args;
    if (shell.isEmpty()) p.start(program, a);
    else p.start("sh", QStringList{"-c", shell + " exec \"$0\" \"$@\"", program} + a);
    if (!p.waitForFinished(60000)) qFatal("the exporter hangs");
    return {p.exitStatus() == QProcess::NormalExit ? p.exitCode() : -1,
            QString::fromUtf8(p.readAllStandardOutput()).split('\n', Qt::SkipEmptyParts)};
}

static QByteArray contents(const QString& path) {
    QFile f(path);
    return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray("(none)");
}

static void videos(const QString& out) {
    const QString work = out + "/video", clip = work + "/0009", old = work + "/0010", usb = work + "/usb";
    QDir(work).removeRecursively();
    QDir().mkpath(usb);
    Fake maps(work + ".sock");
    make_clip(clip, maps, false);
    make_clip(old, maps, true);

    // the drive holds another camera's captures of the same number, and of the very same name
    const QString name = "2026-12-24_140311_0009", mine = usb + "/" + name + "_2";
    const QStringList theirs = {usb + "/0009", usb + "/" + name};
    for (const QString& folder : theirs) {
        QDir().mkpath(folder);
        write_file(folder.toStdString() + "/meta", "kind clip\nuid 0123\n");
        write_file(folder.toStdString() + "/clip.avi", folder.toStdString());
    }
    auto untouched = [&] {
        for (const QString& folder : theirs)
            if (QDir(folder).entryList(QDir::Files, QDir::Name) != QStringList{"clip.avi", "meta"} ||
                contents(folder + "/clip.avi") != folder.toUtf8() || contents(folder + "/meta") != "kind clip\nuid 0123\n")
                return false;
        return true;
    };
    auto unfinished = [&] { return QDir(usb).entryList({name + ".*.tmp"}, QDir::Dirs); };

    const Ran ok = exporter({clip, usb});
    check(ok.status == 0, "the exporter: " + ok.said.join(" | "));
    check(ok.said.value(ok.said.size() - 1) == "exported " + name + "_2", "it says where: " + ok.said.join(" | "));
    int last = -1;
    bool rising = true;
    for (const QString& line : ok.said.mid(0, ok.said.size() - 1)) {
        rising &= line.startsWith("progress ") && line.mid(9).toInt() > last;
        last = line.mid(9).toInt();
    }
    check(rising && last == 100 && ok.said.size() > 20, QString("progress up to %1 in %2 steps").arg(last).arg(ok.said.size()));
    QStringList raw = QDir(clip).entryList(QDir::Files, QDir::Name);
    QStringList there = QDir(mine).entryList(QDir::Files, QDir::Name);
    for (const QString& name : raw)
        check(contents(clip + "/" + name) == contents(mine + "/" + name), "raw file as it was: " + name);
    raw << "clip.avi";
    raw.sort();
    check(there == raw, "on the drive: " + there.join(" "));
    check(QDir(usb).entryList(QDir::AllEntries | QDir::NoDotAndDotDot, QDir::Name) ==
              (QStringList{"0009", name, name + "_2"}), "and nothing else");
    check(untouched(), "nothing of the others' is changed or gone");
    check(exporter({old, usb}).status == 0, "an old clip, cut off");

    // --- no room for the files, none for the video; no drive: what was there stays, nothing new
    const QByteArray before = contents(mine + "/clip.avi");
    for (const auto& [limit, what] : {std::pair("100", "no room for the files"), std::pair("2000", "none for the video")}) {
        const Ran full = exporter({clip, usb}, QString("trap '' XFSZ; ulimit -f %1;").arg(limit));
        check(full.status == 1 && full.said.value(full.said.size() - 1) == "error DRIVE FULL",
              QString("%1: %2").arg(what, full.said.join(" | ")));
        check(contents(mine + "/clip.avi") == before && unfinished().isEmpty() && untouched(),
              QString("%1: the export before is untouched").arg(what));
    }
    const Ran gone = exporter({clip, work + "/no-drive"});
    check(gone.status == 1 && gone.said.value(gone.said.size() - 1) == "error CANNOT WRITE", "no drive: " + gone.said.join(" | "));

    // --- killed in the middle of the video
    QDir(mine).removeRecursively();
    QProcess p;
    p.start(QCoreApplication::applicationDirPath() + "/wcam-ui", {"--export-clip", clip, usb});
    QByteArray said;
    while (!said.contains("progress 6") && p.waitForReadyRead(30000)) said += p.readAllStandardOutput();
    p.kill();
    p.waitForFinished();
    const QString left = usb + "/" + unfinished().value(0);
    check(!QDir(mine).exists() && !QFile::exists(left + "/clip.avi") && QFile::exists(left + "/clip.avi.part"),
          "killed: nothing that looks whole");
    check(exporter({clip, usb}).status == 0 && unfinished().isEmpty(), "and again, over what was left");
    check(exporter({clip, usb}).status == 0 && !QDir(usb + "/" + name + "_3").exists() && untouched(),
          "once more: its own folder again, the others' still whole");
}

static void soak(const QString& out, int seconds) {
    const QString sock = out + "/fake.sock";
    Fake fake(sock);
    Stage s(sock, out);
    fake.start();
    check(s.until([&] { return s.view.pictures() > 3; }), "connected");
    std::vector<double> rss;
    const double start = View::now(), c0 = cpu_s(CLOCK_PROCESS_CPUTIME_ID);
    const Key walk[] = {B5, B3, B1, TU, L3, TP, B3, B3, L1, L1, R5, R5, R5, TR, TD, TU};
    size_t at = 0;
    for (double next = start; View::now() - start < seconds;) {
        s.tap(walk[at++ % std::size(walk)], 30);
        s.wait(200);
        if (at % 100 == 0) fake.stop(), s.wait(200), fake.start();     // reconnects too
        if (View::now() >= next) {
            next += 10;
            rss.push_back(rss_mb());
            printf("%4.0f s  RSS %.1f MB\n", View::now() - start, rss.back());
            fflush(stdout);
        }
    }
    const double wall = View::now() - start, cpu = cpu_s(CLOCK_PROCESS_CPUTIME_ID) - c0;
    // after half a minute of warming up
    const size_t from = std::min<size_t>(3, rss.size() - 1);
    const double grown = rss.back() - rss[from];
    printf("%.0f s: %zu key taps, %u pictures, CPU %.0f %% of a core, RSS %.1f -> %.1f MB after warm-up\n", wall, at,
           s.view.pictures(), 100 * cpu / wall, rss[from], rss.back());
    check(grown < 8, QString("memory grew by %1 MB").arg(grown));
}

// --- the real service: two leaks, as in ../test_e2e.py ---

static void real(const QString& out, const QString& sock) {
    Stage s(sock, out);
    const float deg = 3.14159265f / 180;
    const QPointF loud(std::sin(-18 * deg), std::sin(8 * deg)), weak(std::sin(15 * deg), std::sin(-10 * deg));
    check(s.until([&] { return s.screen().markers.size() == 2 && s.view.pictures() > 3; }, 20000), "two sources");
    s.wait(1500);
    QImage i = page(s, "real-live");
    Screen now = s.screen();
    if (now.markers.size() == 2) {
        for (const auto& m : now.markers) {
            const QPointF want = pixel(float((m.selected ? loud : weak).x()), float((m.selected ? loud : weak).y()));
            check(distance({m.x, m.y}, want) < 25, QString("marker at %1,%2 for %3,%4").arg(m.x).arg(m.y)
                                                       .arg(want.x()).arg(want.y()));
        }
    }
    // the map's strongest colour (red to white) is at the loud leak
    double sx = 0, sy = 0, n = 0;
    const QPointF want = pixel(float(loud.x()), float(loud.y()));
    for (int y = int(want.y()) - 80; y < want.y() + 80; y++)
        for (int x = int(want.x()) - 80; x < want.x() + 80; x++) {
            const QColor c = i.pixelColor(x, y);
            if (c.red() > 150 && c.green() < 110 && c.blue() < 110) sx += x, sy += y, n++;
        }
    check(n > 20 && distance({sx / n, sy / n}, want) < 20,
          QString("the map's peak is at %1,%2, the leak at %3,%4").arg(sx / n).arg(sy / n).arg(want.x()).arg(want.y()));

    s.tap(TR);
    check(s.until([&] { return s.view.interface().selected() == 2; }), "the second source");
    s.tap(TD), s.wait(800), s.tap(TD), s.tap(TD);
    s.wait(1500);
    page(s, "real-narrow");
    s.down(T1), s.wait(30), s.up(T1);
    check(s.until([&] { return s.says("status FROZEN"); }), "frozen");
    s.wait(500);
    page(s, "real-frozen");
    s.tap(L2);
    check(s.until([&] { return s.says("SAVED "); }), "captured");
    s.tap(L3), s.tap(TP), s.tap(TD), s.tap(TP);
    page(s, "real-note");
    s.tap(L3);
    s.tap(B1);
    check(s.until([&] { return s.says("leak at flange") && s.screen().still; }), "gallery: the report picture");
    s.wait(500);
    page(s, "real-gallery");
    s.tap(R4);
    page(s, "real-delete");
    s.tap(B3), s.tap(B3);
    s.tap(B5);
    page(s, "real-setup");
    s.tap(B3);
    s.tap(B3);                                          // out of the freeze
    check(s.until([&] { return s.says("status LIVE"); }), "live");

    // --- a clip with what is listened to, and its playing
    s.tap(TP), s.wait(500);                            // listen
    s.tap(L4), s.wait(2500), s.tap(L4);
    s.tap(TP);
    s.tap(B1);
    check(s.until([&] { return s.screen().clip_len > 1.5 && !s.screen().markers.empty(); }),
          "the clip is open, its sources marked");
    s.tap(L1);
    check(s.until([&] { return s.view.interface().model().clip_pos > 1; }), "it plays");
    s.wait(200);
    i = page(s, "real-clip");
    check(hot_spot(i).x() > 0, "with its map");
    check(s.until([&] { return !s.view.interface().model().clip_run; }, 15000) && s.says("key L1 PLAY"), "to its end");
    s.tap(R1);                                          // wcam-ui makes the video, run by wcamd
    check(s.until([&] { return s.says("key R1 STOP EXPORT"); }), "exporting");
    check(s.until([&] {
              for (const auto& a : s.screen().alerts)
                  if (a.text.rfind("EXPORTED 2", 0) == 0 && a.text.substr(a.text.size() - 5) == "_0002") return true;
              return false;
          }, 45000), "exported, and said where");
    page(s, "real-exported");
}

int main(int argc, char** argv) {
    setvbuf(stdout, nullptr, _IOLBF, 0);
    QGuiApplication app(argc, argv);
    const QStringList args = app.arguments();
    if (args.size() < 2) {
        fputs("ui_qt_test OUT_DIR [--soak S | --real SOCKET]\n", stderr);
        return 2;
    }
    const QString out = args[1];
    if (args.value(2) == "--soak") soak(out, args.value(3).toInt());
    else if (args.value(2) == "--real") real(out, args.value(3));
    else if (args.value(2) == "--captures") captures(out), videos(out);
    else edges_and_pages(out);
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
