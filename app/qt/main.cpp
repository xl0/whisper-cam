// SPDX-License-Identifier: MIT
#include <QGuiApplication>
#include <QQmlEngine>
#include <QQuickWindow>
#include <QScreen>
#include <cstdio>
#include <memory>
#include "video.h"
#include "view.h"

static const char* USAGE =
    "wcam-ui [--socket PATH] [--bezel]\n"
    "  --socket PATH   of wcamd (default $XDG_RUNTIME_DIR/wcamd.sock); waits for it if it is not there\n"
    "  --bezel         in a window, with the device's keys drawn round the screen, clickable (the wheel\n"
    "                  turns the knobs); without: full screen, for the device\n"
    "wcam-ui --export-clip CLIP DIR\n"
    "  no screen: the clip's files and clip.avi into DIR (wcamd runs this to export a clip)\n";

int main(int argc, char** argv) {
    QString socket = qEnvironmentVariable("XDG_RUNTIME_DIR", "/tmp") + "/wcamd.sock";
    bool bezel = false;
    if (argc == 4 && QString(argv[1]) == "--export-clip") {
        qputenv("QT_QPA_PLATFORM", "offscreen");        // whatever the screen uses
        QGuiApplication app(argc, argv);
        return export_clip(argv[2], argv[3]);
    }
    for (int i = 1; i < argc; i++) {
        const QString a = argv[i];
        if (a == "--socket" && i + 1 < argc) socket = QString::fromLocal8Bit(argv[++i]);
        else if (a == "--bezel") bezel = true;
        else {
            fputs(USAGE, stdout);
            fputs(View::keyboard_help().toUtf8().constData(), stdout);
            return a == "--help" ? 0 : 2;
        }
    }
    QGuiApplication app(argc, argv);
    QQmlEngine engine;
    View view(socket, bezel);
    QQuickWindow window;
    window.setTitle("wcam-ui");
    window.setColor(Qt::black);
    std::unique_ptr<QQuickItem> scene(view.create(engine));
    if (!scene) return 1;
    scene->setParentItem(window.contentItem());
    auto fit = [&] { scene->setSize(window.size()); };
    QObject::connect(&window, &QWindow::widthChanged, &app, fit);
    QObject::connect(&window, &QWindow::heightChanged, &app, fit);
    window.installEventFilter(&view);
    if (bezel) {
        // as large as drawn, or as the desktop allows
        const QSize want(view.layout()["bezelWidth"].toInt(), view.layout()["bezelHeight"].toInt());
        const QSize room = app.primaryScreen()->availableSize() - QSize(0, 40);
        window.resize(want.width() <= room.width() && want.height() <= room.height()
                          ? want : want.scaled(room, Qt::KeepAspectRatio));
        window.show();
    } else {
        window.showFullScreen();
    }
    fit();
    return app.exec();
}
