// SPDX-License-Identifier: MIT
// The thin layer between ui-core and the QML: the socket to wcamd, key and finger events, the clock,
// the camera's JPEGs, and ui::Screen as properties. What is shown and what a key does is ui-core's.
#pragma once
#include <QImage>
#include <QLocalSocket>
#include <QPointer>
#include <QQuickItem>
#include <QQuickPaintedItem>
#include <QThreadPool>
#include <QTimer>
#include <QVariant>
#include <QVideoFrame>
#include <QVideoSink>
#include <condition_variable>
#include <map>
#include <mutex>
#include <thread>
#include <QtQml/qqmlregistration.h>
#include "ui.h"

class QKeyEvent;
class QQmlEngine;

// The map over the picture, coloured on the CPU (ui::map_image), scaled smoothly by the GPU.
class MapItem : public QQuickItem {
    Q_OBJECT
    QML_ELEMENT
public:
    static constexpr int W = ui::PICTURE.w / 4, H = ui::PICTURE.h / 4;
    MapItem() { setFlag(ItemHasContents); }
    void show(const std::vector<uint8_t>& rgba);       // W x H, not premultiplied; empty: nothing
protected:
    QSGNode* updatePaintNode(QSGNode* old, UpdatePaintNodeData*) override;
private:
    QImage image;
    bool fresh = false;
};

class SpectrumItem : public QQuickPaintedItem {
    Q_OBJECT
    QML_ELEMENT
public:
    static constexpr float TOP_HZ = 100000;
    void show(const ui::Spectrum& s, float band_lo, float band_hi);
    void paint(QPainter* p) override;
private:
    ui::Spectrum spectrum;
    float lo = 0, hi = 0;
};

// JPEG to a YUV video frame on a thread of its own. One picture waits at most: the newest wins.
class Decoder : public QObject {
    Q_OBJECT
public:
    Decoder();
    ~Decoder() override;
    void decode(std::string jpeg);
    void clear();                                      // forget what waits and what is under way
    static QVideoFrame frame(const std::string& jpeg);  // invalid if it cannot be decoded
signals:
    void decoded(const QVideoFrame& frame);
private:
    void run();
    void deliver();
    std::mutex lock;
    std::condition_variable wake;
    std::string waiting;
    QVideoFrame done;
    unsigned generation = 0, done_generation = 0;
    bool quit = false;
    std::thread thread;                                // last: it uses the others
};

class View : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantMap screen READ screen NOTIFY screenChanged)
    Q_PROPERTY(QVariantMap layout READ layout CONSTANT)     // geometry from ui.h, and the bezel's
    Q_PROPERTY(bool bezel READ bezel CONSTANT)
public:
    View(const QString& socket, bool bezel);
    ~View() override {
        socket.disconnect(this);                       // closing it must not call back into what is gone
        drawing.waitForDone();
    }
    // The scene (Scene.qml), with this object as its `view`; the caller puts it in a window, sends the
    // window's events here (installEventFilter) and gives the item the window's size.
    QQuickItem* create(QQmlEngine& engine);
    static QString keyboard_help();                    // the keys of a PC keyboard
    static double now();                               // CLOCK_MONOTONIC, s

    ui::Ui& interface() { return u; }
    QVariantMap screen() const { return shown; }
    QVariantMap layout() const;
    bool bezel() const { return bezel_; }
    void refresh();                                    // ask ui-core again and show what changed
    unsigned pictures() const { return pictures_; }    // video frames handed to the screen so far

    // from the QML: a finger or the mouse on the screen (screen pixels), a key of the drawn bezel
    Q_INVOKABLE void pointer(int x, int y, bool down, bool lifted);
    Q_INVOKABLE void press(const QString& key, bool down);

    bool eventFilter(QObject* o, QEvent* e) override;
signals:
    void screenChanged();
private:
    bool key(QKeyEvent& e, bool down);
    void press(ui::Key k, bool down);
    void connect_service();
    void receive();
    void lost();
    void flush();                                      // ui-core's messages to the service
    void draw_reports();                               // the report pictures ui-core wants

    ui::Ui u;
    QString path;
    QLocalSocket socket;
    std::string in;
    bool connected = false, bezel_;
    QTimer ticker, retry;
    std::map<quint32, ui::Key> pressed;                // by scan code: modifiers may go before the key does
    int from_x = 0, from_y = 0;
    QVariantMap shown;
    Decoder decoder;
    QThreadPool drawing;
    QPointer<QVideoSink> sink;
    QPointer<MapItem> map;
    QPointer<SpectrumItem> spectrum;
    QString map_of, picture_of;                        // what is on the screen, to redo only what changed
    unsigned pictures_ = 0;
};
