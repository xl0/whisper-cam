// SPDX-License-Identifier: MIT
#pragma once
#include <QImage>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSGSimpleTextureNode>
#include <vector>

// A float map (0..1, row major) drawn over the item's area, semi-transparent. Coloured on the CPU:
// a shader of our own needs Qt's shader baker, which the tree does not have.
class MapItem : public QQuickItem {
    Q_OBJECT
    QML_ELEMENT
public:
    static constexpr int W = 320, H = 200;

    MapItem() { setFlag(ItemHasContents); }

    void setMap(std::vector<float> values) {
        map = std::move(values);
        update();
    }

protected:
    QSGNode *updatePaintNode(QSGNode *old, UpdatePaintNodeData *) override {
        if (map.size() != W * H) return old;
        QImage image(W, H, QImage::Format_RGBA8888_Premultiplied);
        for (int y = 0; y < H; y++) {
            uchar *p = image.scanLine(y);
            for (int x = 0; x < W; x++, p += 4) {
                const float v = qBound(0.f, map[y * W + x], 1.f);
                const float a = 0.6f * v; // premultiplied
                p[0] = uchar(255 * a);
                p[1] = uchar(255 * a * (1 - v));
                p[2] = 0;
                p[3] = uchar(255 * a);
            }
        }
        auto *node = static_cast<QSGSimpleTextureNode *>(old);
        if (!node) {
            node = new QSGSimpleTextureNode;
            node->setOwnsTexture(true);
            node->setFiltering(QSGTexture::Linear);
        }
        node->setTexture(window()->createTextureFromImage(image, QQuickWindow::TextureHasAlphaChannel));
        node->setRect(boundingRect());
        return node;
    }

private:
    std::vector<float> map;
};
