// SPDX-License-Identifier: MIT
// A framebuffer (0x00RRGGBB) with rectangles, lines, circles and a 5 x 7 font (upper case).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

struct Canvas {
    int w, h;
    std::vector<uint32_t> px;
    Canvas(int w, int h) : w(w), h(h), px(size_t(w) * h) {}

    void dot(int x, int y, uint32_t c) {
        if (x >= 0 && y >= 0 && x < w && y < h) px[size_t(y) * w + x] = c;
    }
    static uint32_t mix(uint32_t a, uint32_t b, float t) {     // a towards b
        uint32_t out = 0;
        for (int s = 0; s < 24; s += 8)
            out |= uint32_t((a >> s & 255) * (1 - t) + (b >> s & 255) * t) << s;
        return out;
    }
    void rect(int x, int y, int rw, int rh, uint32_t c) {
        for (int j = std::max(y, 0); j < std::min(y + rh, h); j++)
            for (int i = std::max(x, 0); i < std::min(x + rw, w); i++) px[size_t(j) * w + i] = c;
    }
    void line(int x0, int y0, int x1, int y1, uint32_t c) {
        const int n = std::max({std::abs(x1 - x0), std::abs(y1 - y0), 1});
        for (int i = 0; i <= n; i++) dot(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, c);
    }
    void circle(int x, int y, int r, uint32_t c) {
        for (int i = 0; i < 8 * r; i++) {
            const float a = float(i) / (8 * r) * 6.2831853f;
            dot(x + int(std::lround(r * std::cos(a))), y + int(std::lround(r * std::sin(a))), c);
        }
    }
    void text(int x, int y, const std::string& s, uint32_t c, int scale = 2) {
        static const struct { char ch; uint8_t row[7]; } font[] = {
            {'0', {14, 17, 19, 21, 25, 17, 14}}, {'1', {4, 12, 4, 4, 4, 4, 14}},
            {'2', {14, 17, 1, 2, 4, 8, 31}},     {'3', {31, 2, 4, 2, 1, 17, 14}},
            {'4', {2, 6, 10, 18, 31, 2, 2}},     {'5', {31, 16, 30, 1, 1, 17, 14}},
            {'6', {6, 8, 16, 30, 17, 17, 14}},   {'7', {31, 1, 2, 4, 8, 8, 8}},
            {'8', {14, 17, 17, 14, 17, 17, 14}}, {'9', {14, 17, 17, 15, 1, 2, 12}},
            {'A', {14, 17, 17, 31, 17, 17, 17}}, {'B', {30, 17, 17, 30, 17, 17, 30}},
            {'C', {14, 17, 16, 16, 16, 17, 14}}, {'D', {28, 18, 17, 17, 17, 18, 28}},
            {'E', {31, 16, 16, 30, 16, 16, 31}}, {'F', {31, 16, 16, 30, 16, 16, 16}},
            {'G', {14, 17, 16, 23, 17, 17, 15}}, {'H', {17, 17, 17, 31, 17, 17, 17}},
            {'I', {14, 4, 4, 4, 4, 4, 14}},      {'J', {7, 2, 2, 2, 2, 18, 12}},
            {'K', {17, 18, 20, 24, 20, 18, 17}}, {'L', {16, 16, 16, 16, 16, 16, 31}},
            {'M', {17, 27, 21, 21, 17, 17, 17}}, {'N', {17, 17, 25, 21, 19, 17, 17}},
            {'O', {14, 17, 17, 17, 17, 17, 14}}, {'P', {30, 17, 17, 30, 16, 16, 16}},
            {'Q', {14, 17, 17, 17, 21, 18, 13}}, {'R', {30, 17, 17, 30, 20, 18, 17}},
            {'S', {15, 16, 16, 14, 1, 1, 30}},   {'T', {31, 4, 4, 4, 4, 4, 4}},
            {'U', {17, 17, 17, 17, 17, 17, 14}}, {'V', {17, 17, 17, 17, 17, 10, 4}},
            {'W', {17, 17, 17, 21, 21, 21, 10}}, {'X', {17, 17, 10, 4, 10, 17, 17}},
            {'Y', {17, 17, 17, 10, 4, 4, 4}},    {'Z', {31, 1, 2, 4, 8, 16, 31}},
            {'.', {0, 0, 0, 0, 0, 12, 12}},      {',', {0, 0, 0, 0, 12, 4, 8}},
            {'-', {0, 0, 0, 31, 0, 0, 0}},       {'+', {0, 4, 4, 31, 4, 4, 0}},
            {':', {0, 12, 12, 0, 12, 12, 0}},    {'/', {0, 1, 2, 4, 8, 16, 0}},
            {'%', {24, 25, 2, 4, 8, 19, 3}},     {'(', {2, 4, 8, 8, 8, 4, 2}},
            {')', {8, 4, 2, 2, 2, 4, 8}},        {'<', {2, 4, 8, 16, 8, 4, 2}},
            {'>', {8, 4, 2, 1, 2, 4, 8}},        {'=', {0, 0, 31, 0, 31, 0, 0}},
        };
        for (char ch : s) {
            const char up = char(std::toupper((unsigned char)ch));
            for (const auto& g : font)
                if (g.ch == up)
                    for (int j = 0; j < 7; j++)
                        for (int i = 0; i < 5; i++)
                            if (g.row[j] >> (4 - i) & 1) rect(x + i * scale, y + j * scale, scale, scale, c);
            x += 6 * scale;
        }
    }
};
