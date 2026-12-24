// SPDX-License-Identifier: MIT
#include "view.h"
#include "report.h"
#include <QCoreApplication>
#include <QKeyEvent>
#include <QPainter>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickWindow>
#include <QSGSimpleTextureNode>
#include <QVideoFrameFormat>
#include <turbojpeg.h>
#include <algorithm>
#include <chrono>
#include <cstring>

using namespace ui;

namespace {

// An ordinary keyboard, by the keys' places (Linux input codes), so that the layout does not matter.
// The key board's own codes (ui::key_code: F13.., the arrows, Enter) work as well.
struct Pc { int evdev; Key key; const char* name; };
constexpr Pc PC[] = {
    {2, L1, "1"}, {3, L2, "2"}, {4, L3, "3"}, {5, L4, "4"}, {6, L5, "5"},
    {7, R1, "6"}, {8, R2, "7"}, {9, R3, "8"}, {10, R4, "9"}, {11, R5, "0"},
    {44, B1, "Z"}, {45, B2, "X"}, {46, B3, "C"}, {47, B4, "V"}, {48, B5, "B"},
    {30, KL_CCW, "A"}, {31, KL_PUSH, "S"}, {32, KL_CW, "D"},
    {36, KR_CCW, "J"}, {37, KR_PUSH, "K"}, {38, KR_CW, "L"},
    {57, T1, "Space"}, {33, T2, "F"},
    // further ways, not on the bezel's caps; F1.. still work while a note is typed
    {59, L1, "F1"}, {60, L2, "F2"}, {61, L3, "F3"}, {62, L4, "F4"}, {63, L5, "F5"},
    {64, R1, "F6"}, {65, R2, "F7"}, {66, R3, "F8"}, {67, R4, "F9"}, {68, R5, "F10"},
    {1, B3, "Esc"}, {14, TL, "Backspace"},
};
// X11, Wayland and libinput give scan codes 8 above the input codes.
constexpr int SCAN_OFFSET = 8;

QString str(const std::string& s) { return QString::fromStdString(s); }
QVariantMap rect(Rect r) { return {{"x", r.x}, {"y", r.y}, {"w", r.w}, {"h", r.h}}; }

QVariantMap convert(const Screen& s) {
    auto label = [](const Label& l) {
        return QVariantMap{{"text", str(l.text)}, {"value", str(l.value)}, {"lit", l.lit}, {"down", l.down}};
    };
    auto texts = [](const std::vector<Text>& v) {
        QVariantList o;
        for (const auto& t : v) o << QVariantMap{{"text", str(t.text)}, {"level", int(t.level)}};
        return o;
    };
    QVariantList soft, knob, markers, rows;
    QStringList list;
    for (const auto& l : s.soft) soft << label(l);
    for (const auto& l : s.knob) knob << label(l);
    for (const auto& m : s.markers)
        markers << QVariantMap{{"id", m.id}, {"x", m.x}, {"y", m.y}, {"text", str(m.text)},
                               {"selected", m.selected}, {"echo", m.echo}, {"in", m.in}};
    for (size_t i = 0; i < s.rows.size(); i++) {
        QVariantMap r = rect(row_rect(s.page, int(i)));
        r.insert("text", str(s.rows[i].text));
        r.insert("value", str(s.rows[i].value));
        r.insert("cursor", s.rows[i].cursor);
        rows << r;
    }
    for (const auto& x : s.list) list << str(x);
    QVariantList codes;
    for (size_t i = 0; i < s.codes.size(); i++) {
        const QrPanel& c = s.codes[i];
        QVariantList dark;
        for (const auto& r : c.dark) dark << rect(r);
        QStringList lines;
        for (const auto& x : c.lines) lines << str(x);
        codes << QVariantMap{{"title", str(c.title)}, {"box", rect(CODE_BOX[i])}, {"light", rect(c.light)},
                             {"dark", dark}, {"lines", lines}};
    }
    return {{"codes", codes}, {"page", page_name(s.page)}, {"soft", soft}, {"knob", knob}, {"status", texts(s.status)},
            {"alerts", texts(s.alerts)}, {"markers", markers}, {"list", list}, {"rows", rows},
            {"title", str(s.title)}, {"entry", str(s.entry)}, {"hints", str(s.hints)},
            {"picture", s.picture}, {"spectrum", s.spectrum}, {"blank", str(s.blank)},
            {"spectrumOf", str(s.spectrum_of)}, {"bandLo", s.band_lo}, {"bandHi", s.band_hi},
            {"still", s.still}, {"clipPos", s.clip_pos}, {"clipLen", s.clip_len}, {"clipTime", str(s.clip_time)}};
}

}

double View::now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

// --- map and spectrum ---

void MapItem::show(const std::vector<uint8_t>& rgba) {
    if (rgba.size() != size_t(W) * H * 4) image = QImage();
    else image = QImage(rgba.data(), W, H, W * 4, QImage::Format_RGBA8888).copy();
    fresh = true;
    update();
}

QSGNode* MapItem::updatePaintNode(QSGNode* old, UpdatePaintNodeData*) {
    auto* node = static_cast<QSGSimpleTextureNode*>(old);
    if (image.isNull()) {
        delete node;
        return nullptr;
    }
    if (!node) {
        node = new QSGSimpleTextureNode;
        node->setOwnsTexture(true);
        node->setFiltering(QSGTexture::Linear);
        fresh = true;
    }
    if (fresh) node->setTexture(window()->createTextureFromImage(image, QQuickWindow::TextureHasAlphaChannel));
    fresh = false;
    node->setRect(boundingRect());
    return node;
}

void SpectrumItem::show(const Spectrum& s, float band_lo, float band_hi) {
    if (s.db == spectrum.db && s.bin == spectrum.bin && band_lo == lo && band_hi == hi) return;
    spectrum = s, lo = band_lo, hi = band_hi;
    update();
}

void SpectrumItem::paint(QPainter* p) {
    const double w = width(), h = height() - 18;            // below: the ticks' words
    auto x_of = [&](float f) { return w * std::clamp(f / TOP_HZ, 0.f, 1.f); };
    p->fillRect(QRectF(0, 0, w, height()), QColor("#0b1016"));
    p->fillRect(QRectF(x_of(lo), 0, std::max(x_of(hi) - x_of(lo), 3.0), height()), QColor("#1f3d63"));
    p->fillRect(QRectF(x_of(lo), 0, std::max(x_of(hi) - x_of(lo), 3.0), 3), QColor("#e8edf2"));
    if (spectrum.db.empty()) return;
    const float top = *std::max_element(spectrum.db.begin(), spectrum.db.end());
    QPolygonF line;
    for (size_t i = 0; i < spectrum.db.size(); i++)
        line << QPointF(x_of(spectrum.bin0 + i * spectrum.bin),
                        h - (h - 4) * std::clamp((spectrum.db[i] - top + 50) / 50, 0.f, 1.f));
    p->setRenderHint(QPainter::Antialiasing);
    p->setPen(QPen(QColor("#b8dcff"), 2));
    p->drawPolyline(line);
}

// --- camera frames ---

Decoder::Decoder() : thread([this] { run(); }) {}
Decoder::~Decoder() {
    {
        std::lock_guard<std::mutex> g(lock);
        quit = true;
    }
    wake.notify_one();
    thread.join();
}
void Decoder::decode(std::string jpeg) {
    {
        std::lock_guard<std::mutex> g(lock);
        waiting = std::move(jpeg);
    }
    wake.notify_one();
}
void Decoder::clear() {
    std::lock_guard<std::mutex> g(lock);
    waiting.clear();
    done = QVideoFrame();
    generation++;
}
void Decoder::run() {
    std::unique_lock<std::mutex> g(lock);
    for (;;) {
        wake.wait(g, [this] { return quit || !waiting.empty(); });
        if (quit) return;
        std::string jpeg;
        jpeg.swap(waiting);
        const unsigned of = generation;
        g.unlock();
        QVideoFrame f = frame(jpeg);
        g.lock();
        if (of != generation || !f.isValid()) continue;
        const bool told = done.isValid();                   // a call is on its way already
        done = std::move(f);
        done_generation = of;
        if (!told) QMetaObject::invokeMethod(this, &Decoder::deliver, Qt::QueuedConnection);
    }
}
void Decoder::deliver() {
    QVideoFrame f;
    {
        std::lock_guard<std::mutex> g(lock);
        if (done_generation == generation) f = std::move(done);
        done = QVideoFrame();
    }
    if (f.isValid()) emit decoded(f);
}

// The camera's planes as they are in the JPEG: the GPU makes the colours.
QVideoFrame Decoder::frame(const std::string& jpeg) {
    static thread_local struct Handle {
        tjhandle h = tjInitDecompress();
        ~Handle() { tjDestroy(h); }
    } tj;
    auto* data = reinterpret_cast<const unsigned char*>(jpeg.data());
    int w = 0, h = 0, sub = 0, colours = 0;
    if (tjDecompressHeader3(tj.h, data, jpeg.size(), &w, &h, &sub, &colours)) return {};
    const auto pixels = sub == TJSAMP_420 ? QVideoFrameFormat::Format_YUV420P
                        : sub == TJSAMP_422 ? QVideoFrameFormat::Format_YUV422P
                        : sub == TJSAMP_GRAY ? QVideoFrameFormat::Format_Y8 : QVideoFrameFormat::Format_Invalid;
    if (pixels == QVideoFrameFormat::Format_Invalid || w < 2 || h < 2 || w % 2 || h % 2 || w > 4096 || h > 4096) {
        qWarning("camera picture: %d x %d, subsampling %d is not supported", w, h, sub);
        return {};
    }
    QVideoFrameFormat format({w, h}, pixels);
    // JPEG's colours are BT.601 over the full range. Qt 6.8's BT601 matrix is for video range whatever
    // the range says; the matrix it files under AdobeRgb is the JPEG one. ui_qt_test checks the colours.
    format.setColorRange(QVideoFrameFormat::ColorRange_Full);
    format.setColorSpace(QVideoFrameFormat::ColorSpace_AdobeRgb);
    QVideoFrame f(format);
    if (!f.map(QVideoFrame::WriteOnly)) return {};
    unsigned char* planes[3] = {f.bits(0), f.planeCount() > 1 ? f.bits(1) : nullptr,
                                f.planeCount() > 2 ? f.bits(2) : nullptr};
    int strides[3] = {f.bytesPerLine(0), f.planeCount() > 1 ? f.bytesPerLine(1) : 0,
                      f.planeCount() > 2 ? f.bytesPerLine(2) : 0};
    // a camera's truncated or padded JPEG is a warning, and shows as far as it goes
    const bool bad = tjDecompressToYUVPlanes(tj.h, data, jpeg.size(), planes, w, strides, h, 0) &&
                     tjGetErrorCode(tj.h) == TJERR_FATAL;
    f.unmap();
    return bad ? QVideoFrame() : f;
}

// --- the view ---

View::View(const QString& socket_path, bool bezel) : path(socket_path), bezel_(bezel) {
    connect(&socket, &QLocalSocket::connected, this, [this] {
        connected = true;
        socket.write("sub maps frames spectrum\n");
        flush();
    });
    connect(&socket, &QLocalSocket::disconnected, this, &View::lost);
    connect(&socket, &QLocalSocket::errorOccurred, this, &View::lost);
    connect(&socket, &QLocalSocket::readyRead, this, &View::receive);
    connect(&decoder, &Decoder::decoded, this, [this](const QVideoFrame& f) {
        if (!sink) return;
        sink->setVideoFrame(f);
        pictures_++;
    });
    connect(&retry, &QTimer::timeout, this, &View::connect_service);
    connect(&ticker, &QTimer::timeout, this, [this] {
        u.tick(now());
        flush();
        refresh();
    });
}

QQuickItem* View::create(QQmlEngine& engine) {
    engine.rootContext()->setContextProperty("view", this);
    refresh();                                       // so that the QML starts with a screen to read
    QQmlComponent component(&engine);
    component.loadFromModule("Wcam", "Scene");
    auto* scene = qobject_cast<QQuickItem*>(component.create());
    if (!scene) {
        qCritical().noquote() << component.errorString();
        return nullptr;
    }
    map = scene->findChild<MapItem*>();
    spectrum = scene->findChild<SpectrumItem*>();
    auto* video = scene->findChild<QObject*>("video");
    sink = video ? video->property("videoSink").value<QVideoSink*>() : nullptr;
    if (!map || !spectrum || !sink) qFatal("Panel.qml: map, spectrum or video is missing");
    refresh();
    ticker.start(20);
    retry.start(500);
    connect_service();
    return scene;
}

void View::connect_service() {
    if (socket.state() == QLocalSocket::UnconnectedState) socket.connectToServer(path);
}
void View::lost() {
    in.clear();
    if (!connected) return;
    connected = false;
    socket.abort();
    u.disconnected();
    refresh();
}
void View::receive() {
    const QByteArray b = socket.readAll();
    in.append(b.constData(), size_t(b.size()));
    Msg m;
    while (decode(in, m)) u.message(m, now());
    draw_reports();
    flush();
    refresh();
}
void View::draw_reports() {
    ui::Still still;
    if (!u.take_still(still)) return;
    // off the GUI thread: a picture of 1920 x 1080 takes tens of ms
    drawing.start([this, still = std::move(still)] {
        std::string jpeg = draw_report(still);
        QMetaObject::invokeMethod(this, [this, still, jpeg = std::move(jpeg)] {
            u.still_done(still, jpeg);
            flush();
            refresh();
        });
    });
}
void View::flush() {
    for (const auto& m : u.take())
        if (connected) {
            const std::string s = encode(m);
            socket.write(s.data(), qint64(s.size()));
        }
    if (connected) socket.flush();
}

void View::refresh() {
    const Screen s = u.screen(now());
    QVariantMap v = convert(s);
    QStringList held;
    for (const auto& [scan, k] : pressed) held << key_name(k);
    v.insert("held", held);
    if (v != shown) {
        shown = std::move(v);
        emit screenChanged();
    }
    if (!sink) return;
    const Model& m = u.model();
    const bool live = s.page == Page::live, video = s.picture && s.blank.empty();
    const QString picture = !video ? "" : QString("%1 %2 %3").arg(live).arg(s.still).arg(live ? m.frame_serial : m.preview_serial);
    if (picture != picture_of) {
        picture_of = picture;
        if (video) decoder.decode(live ? m.frame : s.still ? m.still : m.preview);
        else {
            decoder.clear();
            sink->setVideoFrame(QVideoFrame());
        }
    }
    const QString map_key = !s.map ? "" : QString("%1 %2 %3 %4 %5").arg(live).arg(live ? m.map_serial : m.preview_map_serial)
                                              .arg(s.range_db).arg(s.floor_db).arg(str(m.settings.at("map")));
    if (map_key != map_of) {
        map_of = map_key;
        map->show(map_image(s, m, MapItem::W, MapItem::H));
    }
    if (s.spectrum) spectrum->show(m.beam.db.empty() ? m.all : m.beam, s.band_lo, s.band_hi);
}

// --- input ---

void View::press(Key k, bool down) {
    u.key(k, down, now());
    flush();
    refresh();                                       // the label lights now, not at the next tick
}

bool View::key(QKeyEvent& e, bool down) {
    if (e.isAutoRepeat()) return true;               // ui-core repeats what is to repeat
    const quint32 scan = e.nativeScanCode();
    if (!down) {
        auto it = pressed.find(scan);
        if (it == pressed.end()) return false;
        const Key k = it->second;
        pressed.erase(it);
        press(k, false);
        return true;
    }
    const Qt::KeyboardModifiers mods = e.modifiers();
    const bool ctrl = mods & Qt::ControlModifier;
    if (ctrl && e.key() == Qt::Key_Q) {
        QCoreApplication::quit();
        return true;
    }
    const int evdev = int(scan) - SCAN_OFFSET;
    int k = key_from_code({evdev, bool(mods & Qt::ShiftModifier), ctrl});
    if (k < 0 && u.typing() && !ctrl && !e.text().isEmpty() && e.text().at(0).isPrint()) {
        u.type(e.text().toStdString());              // a USB keyboard types into the note
        refresh();
        return true;
    }
    if (k < 0 && !(mods & (Qt::ControlModifier | Qt::AltModifier | Qt::MetaModifier)))
        for (const Pc& p : PC)
            if (p.evdev == evdev) k = p.key;
    if (k < 0) return false;
    pressed[scan] = Key(k);
    press(Key(k), true);
    return true;
}

void View::press(const QString& name, bool down) {
    const int k = key_from_name(name.toStdString());
    if (k < 0) return;
    const quint32 scan = 0x10000u + k;               // no keyboard has these
    if (down) pressed[scan] = Key(k);
    else pressed.erase(scan);
    press(Key(k), down);
}

void View::pointer(int x, int y, bool down, bool lifted) {
    if (down) from_x = x, from_y = y;
    u.stroke(from_x, from_y, x, y, lifted, now());
    flush();
    refresh();
}

bool View::eventFilter(QObject* o, QEvent* e) {
    if (e->type() == QEvent::KeyPress || e->type() == QEvent::KeyRelease) {
        if (key(*static_cast<QKeyEvent*>(e), e->type() == QEvent::KeyPress)) return true;
    } else if (e->type() == QEvent::FocusOut) {      // the releases will not come
        pressed.clear();
        u.release_all();
        refresh();
    }
    return QObject::eventFilter(o, e);
}

QString View::keyboard_help() {
    return "Keys of an ordinary keyboard, by their places on a US layout (the key board's own codes work too):\n"
           "  soft keys    left, top to bottom   1 2 3 4 5      (also F1..F5)\n"
           "               right                 6 7 8 9 0      (also F6..F10)\n"
           "               bottom, left to right Z X C V B      (C: also Esc)\n"
           "  left knob    turn A / D, push S\n"
           "  right knob   turn J / L, push K\n"
           "  trigger      half: Space (hold: capture), full: F\n"
           "  thumb stick  arrows, select: Enter\n"
           "  in a note    letters and digits are typed; Backspace deletes; F1..F10 are the soft keys\n"
           "  Ctrl+Q       quit\n";
}

QVariantMap View::layout() const {
    QVariantList soft, knob, keys;
    for (int k = 0; k < SOFT_KEYS; k++) soft << rect(soft_rect(Key(k)));
    for (int i = 0; i < 2; i++) knob << rect(knob_rect(i));
    // The bezel: a frame round the screen with its keys where the device has them.
    constexpr int LEFT = 160, TOP = 40, W = 1600, H = 1064;
    auto cap = [&](Key k, const QString& text, int x, int y, int w, int h) {
        QString pc;
        for (const Pc& p : PC)
            if (p.key == k && pc.isEmpty()) pc = p.name;
        if (k == TU) pc = "↑";
        if (k == TD) pc = "↓";
        if (k == TL) pc = "←";
        if (k == TR) pc = "→";
        if (k == TP) pc = "Enter";
        keys << QVariantMap{{"key", key_name(k)}, {"text", text}, {"pc", pc}, {"x", x}, {"y", y}, {"w", w}, {"h", h}};
    };
    for (int k = L1; k <= B5; k++) {
        const Rect r = soft_rect(Key(k));
        if (k >= B1) cap(Key(k), key_name(Key(k)), LEFT + r.x + r.w / 2 - 50, TOP + HEIGHT + 16, 100, 58);
        else cap(Key(k), key_name(Key(k)), k >= R1 ? LEFT + WIDTH + 40 : 40, TOP + r.y + r.h / 2 - 30, 80, 60);
    }
    for (int i = 0; i < 2; i++) {
        const int x = i ? W - 156 : 4;
        cap(i ? KR_CCW : KL_CCW, "⟲", x, TOP + HEIGHT + 16, 44, 58);
        cap(i ? KR_PUSH : KL_PUSH, i ? "KR" : "KL", x + 48, TOP + HEIGHT + 16, 58, 58);
        cap(i ? KR_CW : KL_CW, "⟳", x + 110, TOP + HEIGHT + 16, 44, 58);
    }
    cap(T1, "HALF", 420, 976, 130, 58);
    cap(T2, "FULL", 560, 976, 130, 58);
    cap(TU, "▲", 955, 928, 90, 42);
    cap(TL, "◀", 861, 974, 90, 42);
    cap(TP, "SEL", 955, 974, 90, 42);
    cap(TR, "▶", 1049, 974, 90, 42);
    cap(TD, "▼", 955, 1020, 90, 42);
    return {{"width", WIDTH}, {"height", HEIGHT}, {"picture", rect(PICTURE)}, {"spectrum", rect(SPECTRUM)},
            {"clipBar", rect(CLIP_BAR)},
            {"hints", rect(HINTS)}, {"status", rect(STATUS_BAR)}, {"soft", soft}, {"knob", knob},
            {"spectrumTop", SpectrumItem::TOP_HZ},
            {"bezelWidth", W}, {"bezelHeight", H}, {"screenX", LEFT}, {"screenY", TOP}, {"keys", keys}};
}
