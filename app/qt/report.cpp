// SPDX-License-Identifier: MIT
#include "report.h"
#include <QFontMetricsF>
#include <QImage>
#include <QPainter>
#include <turbojpeg.h>
#include <algorithm>
#include <cmath>

using namespace ui;

QImage decode_jpeg(const std::string& jpeg) {
    tjhandle tj = tjInitDecompress();
    auto* data = reinterpret_cast<const unsigned char*>(jpeg.data());
    QImage image;
    int w = 0, h = 0, sub = 0, colours = 0;
    if (!jpeg.empty() && !tjDecompressHeader3(tj, data, jpeg.size(), &w, &h, &sub, &colours) && w <= 4096 && h <= 4096) {
        image = QImage(w, h, QImage::Format_RGB32);
        if (tjDecompress2(tj, data, jpeg.size(), image.bits(), w, int(image.bytesPerLine()), h, TJPF_BGRX, 0) &&
            tjGetErrorCode(tj) == TJERR_FATAL)
            image = QImage();
    }
    tjDestroy(tj);
    return image;
}

std::string encode_jpeg(const QImage& image, int quality) {
    tjhandle tj = tjInitCompress();
    unsigned char* out = nullptr;
    unsigned long n = 0;
    std::string jpeg;
    if (!tjCompress2(tj, image.constBits(), image.width(), int(image.bytesPerLine()), image.height(), TJPF_BGRX,
                     &out, &n, TJSAMP_420, quality, 0))
        jpeg.assign(reinterpret_cast<char*>(out), n);
    tjFree(out);
    tjDestroy(tj);
    return jpeg;
}

namespace {

constexpr int NARROWEST = 1280;          // px; a larger camera picture keeps its size

QFont font(double px, bool bold) {
    QFont f("DejaVu Sans");
    f.setPixelSize(std::max(int(std::lround(px)), 1));
    f.setBold(bold);
    return f;
}

// Words on a dark box, its left or right end at x, centred on y.
void boxed(QPainter& p, const QString& text, double x, double y, bool leftwards, const QColor& ink, double px) {
    p.setFont(font(px, true));
    const QFontMetricsF m(p.font());
    const double w = m.horizontalAdvance(text) + 12, h = m.height() + 4;
    const QRectF box(leftwards ? x - w : x, y - h / 2, w, h);
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(0, 0, 0, 196));
    p.drawRoundedRect(box, 4, 4);
    p.setPen(ink);
    p.drawText(box, Qt::AlignCenter, text);
}

}

QImage draw_still(const Still& s, const QImage& picture, int width) {
    const int w = width & ~1;
    const double k = double(w) / PICTURE.w;                   // screen pixels to ours
    const int h = int(std::lround(PICTURE.h * k)) & ~1;       // the screen stretches the camera so
    const double unit = double(w) / NARROWEST;

    QStringList lines;
    for (const auto& l : s.lines) lines << QString::fromStdString(l);
    const QRectF room(16 * unit, 0, w - 32 * unit, 1000 * unit);
    QImage probe(1, 1, QImage::Format_RGB32);
    QPainter measure(&probe);
    std::vector<double> heights;
    double caption = 20 * unit;
    for (const auto& line : lines) {
        measure.setFont(font(26 * unit, false));
        heights.push_back(measure.boundingRect(room, Qt::TextWordWrap | Qt::TextWrapAnywhere, line).height());
        caption += heights.back();
    }
    measure.end();

    QImage image(w, (h + int(std::ceil(caption)) + 1) & ~1, QImage::Format_RGB32);
    image.fill(QColor("#05070a"));
    QPainter p(&image);
    p.setRenderHints(QPainter::Antialiasing | QPainter::SmoothPixmapTransform | QPainter::TextAntialiasing);
    const QRectF area(0, 0, w, h);
    if (picture.isNull()) {
        p.fillRect(area, QColor("#1b2127"));
        p.setFont(font(30 * unit, true));
        p.setPen(QColor("#a9b6c3"));
        p.drawText(area.adjusted(0, 24 * unit, 0, 0), Qt::AlignHCenter | Qt::AlignTop, "NO CAMERA PICTURE");
    } else
        p.drawImage(area, picture);

    constexpr int MW = PICTURE.w / 4, MH = PICTURE.h / 4;
    const std::vector<uint8_t> rgba = map_image(s.screen, s.model, MW, MH);
    if (!rgba.empty()) p.drawImage(area, QImage(rgba.data(), MW, MH, MW * 4, QImage::Format_RGBA8888));

    // the sources, as on the screen, but every one with its level
    p.save();
    p.scale(k, k);
    p.translate(-PICTURE.x, -PICTURE.y);
    for (const auto& m : s.screen.markers) {
        const double r = m.selected ? 28 : 17;
        const QColor ink(m.echo ? "#a9b6c3" : "#f2f6fa");
        const QRectF ring(m.x - r, m.y - r, 2 * r, 2 * r);
        p.setBrush(Qt::NoBrush);
        for (const auto& pen : {QPen(Qt::black, m.selected ? 9 : 6), QPen(ink, m.selected ? 5 : 2)}) {
            p.setPen(pen);
            if (m.in) p.drawEllipse(ring);
            else p.drawRect(ring);                              // outside the picture: at its edge
        }
        boxed(p, QString::number(m.id), m.x - r - 8, m.y - r + 2, false, ink, 19);
        const bool leftwards = m.x > PICTURE.x + PICTURE.w - 290;
        boxed(p, QString::fromStdString(m.text), leftwards ? m.x - r - 10 : m.x + r + 10, m.y, leftwards, ink, 22);
    }
    p.restore();

    double y = h + 10 * unit;
    for (int i = 0; i < lines.size(); i++) {
        const bool note = i == 2;
        p.setFont(font(26 * unit, note));
        p.setPen(QColor(note ? "#48e0f0" : "#f2f6fa"));
        p.drawText(QRectF(room.x(), y, room.width(), heights[i]), Qt::TextWordWrap | Qt::TextWrapAnywhere, lines[i]);
        y += heights[i];
    }
    p.end();
    return image;
}

std::string draw_report(const Still& s) {
    const QImage picture = decode_jpeg(s.picture);
    return encode_jpeg(draw_still(s, picture, std::max(picture.width(), NARROWEST)), 92);
}
