// SPDX-License-Identifier: MIT
// Headless proof for the toolkit: a synthetic key, our own YUV420 frames through a QVideoSink with a
// float map over them, a screenshot, and the CPU time it all takes.
//   hello [--seconds N] [--shot FILE] [--no-video] [--no-map]
// No window system: QQuickRenderControl renders the scene with OpenGL into a framebuffer of ours.
// VideoOutput needs that; Qt's software renderer (all the offscreen platform has) draws no video.
#include "map.h"
#include <QAbstractVideoBuffer>
#include <QCommandLineParser>
#include <QGuiApplication>
#include <QOffscreenSurface>
#include <QOpenGLContext>
#include <QOpenGLFramebufferObject>
#include <QOpenGLFunctions>
#include <QQmlComponent>
#include <QQmlEngine>
#include <QQuickGraphicsDevice>
#include <QQuickRenderControl>
#include <QQuickRenderTarget>
#include <QTimer>
#include <QVideoFrame>
#include <QVideoSink>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <memory>

constexpr int FW = 1280, FH = 720, FPS = 30;

// Planes that are ours and stay where they are, as frames shared by another process would.
class Yuv420 : public QAbstractVideoBuffer {
public:
    using Planes = std::shared_ptr<std::vector<uchar>>;
    explicit Yuv420(Planes p) : planes(std::move(p)) {}

    QVideoFrameFormat format() const override {
        return QVideoFrameFormat({FW, FH}, QVideoFrameFormat::Format_YUV420P);
    }

    MapData map(QVideoFrame::MapMode) override {
        MapData m;
        m.planeCount = 3;
        uchar *p = planes->data();
        for (int i = 0; i < 3; i++) {
            const int w = i ? FW / 2 : FW, h = i ? FH / 2 : FH;
            m.data[i] = p;
            m.bytesPerLine[i] = w;
            m.dataSize[i] = w * h;
            p += w * h;
        }
        return m;
    }

private:
    Planes planes;
};

// Grey ramp, a white bar that moves with n, and four colour patches to show the conversion is right.
static Yuv420::Planes picture(int n) {
    auto p = std::make_shared<std::vector<uchar>>(FW * FH * 3 / 2, 128);
    uchar *y = p->data(), *u = y + FW * FH, *v = u + FW * FH / 4;
    for (int r = 0; r < FH; r++)
        for (int c = 0; c < FW; c++)
            y[r * FW + c] = (c >= n * 40 && c < n * 40 + 20) ? 235 : 16 + c * 180 / FW;
    const int uv[4][2] = {{90, 240}, {54, 34}, {240, 110}, {16, 146}}; // red, green, blue, yellow
    for (int k = 0; k < 4; k++)
        for (int r = 20; r < 70; r++)
            for (int c = 20 + k * 70; c < 70 + k * 70; c++) {
                u[r * FW / 2 + c] = uv[k][0];
                v[r * FW / 2 + c] = uv[k][1];
            }
    return p;
}

static std::vector<float> blob(int n) {
    std::vector<float> m(MapItem::W * MapItem::H);
    const float cx = 80 + 2 * (n % 80), cy = 100;
    for (int y = 0; y < MapItem::H; y++)
        for (int x = 0; x < MapItem::W; x++)
            m[y * MapItem::W + x] = std::exp(-((x - cx) * (x - cx) + (y - cy) * (y - cy)) / 900.f);
    return m;
}

static double seconds(clockid_t clock) {
    timespec t;
    clock_gettime(clock, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QCommandLineParser args;
    args.addOptions({{"seconds", "measure for N s", "N", "10"}, {"shot", "screenshot", "file"},
                     {"no-video", "send no frames"}, {"no-map", "send no maps"}});
    args.addHelpOption();
    args.process(app);

    QOpenGLContext gl;
    QOffscreenSurface surface;
    surface.create();
    if (!gl.create() || !gl.makeCurrent(&surface)) return 1;
    const auto renderer = reinterpret_cast<const char *>(gl.functions()->glGetString(GL_RENDERER));

    QQuickRenderControl control;
    QQuickWindow view(&control);
    QQuickWindow *window = &view;
    window->setGraphicsDevice(QQuickGraphicsDevice::fromOpenGLContext(&gl));
    QQmlEngine engine;
    QQmlComponent component(&engine);
    component.loadFromModule("Hello", "Main");
    std::unique_ptr<QQuickItem> screen(qobject_cast<QQuickItem *>(component.create()));
    if (!screen) { qCritical() << component.errors(); return 1; }
    screen->setParentItem(window->contentItem());
    window->setGeometry(0, 0, int(screen->width()), int(screen->height()));
    if (!control.initialize()) return 1;
    QOpenGLFramebufferObject fbo(window->size(), QOpenGLFramebufferObject::CombinedDepthStencil);
    window->setRenderTarget(QQuickRenderTarget::fromOpenGLTexture(fbo.texture(), fbo.size()));
    auto *sink = screen->property("sink").value<QVideoSink *>();
    auto *map = screen->property("map").value<MapItem *>();

    std::vector<Yuv420::Planes> pictures;
    for (int n = 0; n < 8; n++) pictures.push_back(picture(n + 8));
    std::vector<std::vector<float>> maps;
    for (int n = 0; n < 8; n++) maps.push_back(blob(n * 10));

    int sent = 0, rendered = 0;
    // Render when the scene says it changed, as a window would.
    bool dirty = true, queued = false;
    const auto render = [&] {
        queued = false;
        if (!dirty) return;
        dirty = false;
        control.polishItems();
        control.beginFrame();
        control.sync();
        control.render();
        control.endFrame();
        gl.functions()->glFinish(); // so that the CPU time includes llvmpipe's work
        rendered++;
    };
    const auto changed = [&] {
        dirty = true;
        if (!queued) queued = QMetaObject::invokeMethod(&app, render, Qt::QueuedConnection);
    };
    QObject::connect(&control, &QQuickRenderControl::renderRequested, &app, changed);
    QObject::connect(&control, &QQuickRenderControl::sceneChanged, &app, changed);
    const auto wait = [&](int ms) {
        QEventLoop loop;
        QTimer::singleShot(ms, &loop, &QEventLoop::quit);
        loop.exec();
    };
    QTimer tick;
    tick.setTimerType(Qt::PreciseTimer);
    QObject::connect(&tick, &QTimer::timeout, [&] {
        if (!args.isSet("no-video"))
            sink->setVideoFrame(QVideoFrame(std::make_unique<Yuv420>(pictures[sent % 8])));
        if (!args.isSet("no-map")) map->setMap(maps[sent % 8]);
        sent++;
    });
    tick.start(std::chrono::milliseconds(1000 / FPS)); // 33 ms
    changed();
    wait(2000); // pipelines, caches

    QFocusEvent focus(QEvent::FocusIn);
    QCoreApplication::sendEvent(window, &focus);
    for (auto type : {QEvent::KeyPress, QEvent::KeyRelease}) {
        QKeyEvent key(type, Qt::Key_Space, Qt::NoModifier, " ");
        QCoreApplication::sendEvent(window, &key);
    }
    const int captures = screen->property("captures").toInt();

    const int sent0 = sent, rendered0 = rendered;
    const double wall0 = seconds(CLOCK_MONOTONIC), cpu0 = seconds(CLOCK_PROCESS_CPUTIME_ID),
                 own0 = seconds(CLOCK_THREAD_CPUTIME_ID);
    wait(args.value("seconds").toInt() * 1000);
    const double wall = seconds(CLOCK_MONOTONIC) - wall0, cpu = seconds(CLOCK_PROCESS_CPUTIME_ID) - cpu0,
                 own = seconds(CLOCK_THREAD_CPUTIME_ID) - own0; // the thread that drives Qt and GL
    const int nsent = sent - sent0, nrendered = rendered - rendered0;
    tick.stop();

    printf("platform %s, renderer %s, key %s\n", qPrintable(app.platformName()), renderer,
           captures == 1 ? "handled" : "LOST");
    printf("%.1f s: %.1f ticks/s, %.1f renders/s, CPU %.1f %% of one core, %.2f ms per render (main thread %.2f)\n", wall,
           nsent / wall, nrendered / wall, 100 * cpu / wall, nrendered ? 1000 * cpu / nrendered : 0.,
           nrendered ? 1000 * own / nrendered : 0.);
    if (args.isSet("shot")) {
        dirty = true;
        render();
        if (!fbo.toImage().save(args.value("shot"))) return 1;
    }
    return captures == 1 ? 0 : 1;
}
