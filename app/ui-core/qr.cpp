// SPDX-License-Identifier: MIT
#include "qr.h"
#include <algorithm>
#include <cstdlib>

namespace ui {

namespace {

// Of versions 1..6 at level M: all blocks of one length.
struct Version { int blocks, data, ecc; };       // data and ecc: codewords a block
constexpr Version VERSIONS[] = {{1, 16, 10}, {1, 28, 16}, {1, 44, 26}, {2, 32, 18}, {2, 43, 24}, {4, 27, 16}};

uint8_t mul(uint8_t a, uint8_t b) {              // in GF(256) modulo x^8 + x^4 + x^3 + x^2 + 1
    int p = 0;
    for (int i = 7; i >= 0; i--) {
        p = (p << 1) ^ ((p >> 7) * 0x11d);
        p ^= ((b >> i) & 1) * a;
    }
    return uint8_t(p);
}

// Reed-Solomon check codewords: the remainder of data * x^n by (x - 1)(x - 2)..(x - 2^(n-1)).
std::vector<uint8_t> check_words(const std::vector<uint8_t>& data, int n) {
    std::vector<uint8_t> divisor(n, 0);
    divisor[n - 1] = 1;
    uint8_t root = 1;
    for (int i = 0; i < n; i++, root = mul(root, 2))
        for (int j = 0; j < n; j++) {
            divisor[j] = mul(divisor[j], root);
            if (j + 1 < n) divisor[j] ^= divisor[j + 1];
        }
    std::vector<uint8_t> rest(n, 0);
    for (uint8_t byte : data) {
        const uint8_t f = byte ^ rest[0];
        rest.erase(rest.begin());
        rest.push_back(0);
        for (int j = 0; j < n; j++) rest[j] ^= mul(divisor[j], f);
    }
    return rest;
}

struct Grid {
    int size;
    std::vector<uint8_t> dark, fixed;            // fixed: not for data, not masked
    explicit Grid(int size) : size(size), dark(size * size, 0), fixed(size * size, 0) {}
    void set(int x, int y, bool d) {
        if (x < 0 || y < 0 || x >= size || y >= size) return;
        dark[y * size + x] = d;
        fixed[y * size + x] = 1;
    }
    void square(int cx, int cy, int r) {         // rings around cx,cy: finder (r 4) or alignment (r 2)
        for (int j = -r; j <= r; j++)
            for (int i = -r; i <= r; i++) {
                const int d = std::max(std::abs(i), std::abs(j));
                set(cx + i, cy + j, r == 4 ? d != 2 && d != 4 : d != 1);
            }
    }
    void format(int mask) {                      // level M (bits 00) and the mask, BCH(15,5)
        int rest = mask;
        for (int i = 0; i < 10; i++) rest = (rest << 1) ^ ((rest >> 9) * 0x537);
        const int bits = (mask << 10 | rest) ^ 0x5412;
        auto bit = [&](int i) { return (bits >> i & 1) != 0; };
        for (int i = 0; i <= 5; i++) set(8, i, bit(i));
        set(8, 7, bit(6)), set(8, 8, bit(7)), set(7, 8, bit(8));
        for (int i = 9; i < 15; i++) set(14 - i, 8, bit(i));
        for (int i = 0; i < 8; i++) set(size - 1 - i, 8, bit(i));
        for (int i = 8; i < 15; i++) set(8, size - 15 + i, bit(i));
        set(8, size - 8, true);
    }
    void flip(int mask) {
        for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++) {
                const bool m = mask == 0 ? (x + y) % 2 == 0 : mask == 1 ? y % 2 == 0 : mask == 2 ? x % 3 == 0
                               : mask == 3 ? (x + y) % 3 == 0 : mask == 4 ? (x / 3 + y / 2) % 2 == 0
                               : mask == 5 ? x * y % 2 + x * y % 3 == 0 : mask == 6 ? (x * y % 2 + x * y % 3) % 2 == 0
                                                                                    : ((x + y) % 2 + x * y % 3) % 2 == 0;
                if (m && !fixed[y * size + x]) dark[y * size + x] ^= 1;
            }
    }
    // The standard's measure of what a reader may trip over: the less the better.
    int penalty() const {
        int sum = 0, darks = 0;
        for (int across = 0; across < 2; across++)
            for (int a = 0; a < size; a++) {
                auto at = [&](int b) { return b >= 0 && b < size && dark[across ? a * size + b : b * size + a]; };
                for (int b = 0, run = 0; b < size; b++) {
                    run = b && at(b) == at(b - 1) ? run + 1 : 1;
                    sum += run == 5 ? 3 : run > 5 ? 1 : 0;
                }
                for (int b = -4; b + 6 < size + 4; b++) {            // like a finder, light beside it
                    bool like = true;
                    for (int i = 0; i < 7; i++) like &= at(b + i) == (i != 1 && i != 5);
                    bool before = true, after = true;
                    for (int i = 1; i <= 4; i++) before &= !at(b - i), after &= !at(b + 6 + i);
                    if (like && (before || after)) sum += 40;
                }
            }
        for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++) {
                const int here = dark[y * size + x];
                darks += here;
                if (x + 1 < size && y + 1 < size && here == dark[y * size + x + 1] && here == dark[(y + 1) * size + x] &&
                    here == dark[(y + 1) * size + x + 1])
                    sum += 3;
            }
        return sum + std::abs(darks * 100 / (size * size) - 50) / 5 * 10;
    }
};

}

Qr qr_encode(const std::string& text) {
    int v = 0;
    while (v < 6 && text.size() + 2 > size_t(VERSIONS[v].blocks * VERSIONS[v].data)) v++;
    if (v == 6) return {};
    const Version& ver = VERSIONS[v];

    // mode 0100, the length in 8 bits, the bytes, mode 0000: all shifted by half a byte
    std::vector<uint8_t> data = {uint8_t(0x40 | text.size() >> 4)};
    uint8_t carry = uint8_t(text.size() << 4);
    for (unsigned char c : text) data.push_back(carry | c >> 4), carry = uint8_t(c << 4);
    data.push_back(carry);
    for (int i = 0; data.size() < size_t(ver.blocks * ver.data); i++) data.push_back(i % 2 ? 0x11 : 0xec);

    // the blocks' codewords interleaved: data, then check words
    std::vector<std::vector<uint8_t>> blocks, checks;
    for (int b = 0; b < ver.blocks; b++) {
        blocks.emplace_back(data.begin() + b * ver.data, data.begin() + (b + 1) * ver.data);
        checks.push_back(check_words(blocks.back(), ver.ecc));
    }
    std::vector<uint8_t> words;
    for (int i = 0; i < ver.data; i++)
        for (const auto& b : blocks) words.push_back(b[i]);
    for (int i = 0; i < ver.ecc; i++)
        for (const auto& b : checks) words.push_back(b[i]);

    const int size = 21 + 4 * v;
    Grid g(size);
    for (int i = 0; i < size; i++) g.set(6, i, i % 2 == 0), g.set(i, 6, i % 2 == 0);       // timing
    g.square(3, 3, 4), g.square(size - 4, 3, 4), g.square(3, size - 4, 4);
    if (v) g.square(size - 7, size - 7, 2);
    g.format(0);                                                 // its place; the value follows

    // two columns at a time from the right, up and down in turn, past the timing column
    size_t bit = 0;
    for (int right = size - 1, up = 1; right > 0; right -= 2, up ^= 1) {
        if (right == 6) right = 5;
        for (int j = 0; j < size; j++)
            for (int x = right; x > right - 2; x--) {
                const int y = up ? size - 1 - j : j;
                if (g.fixed[y * size + x]) continue;
                if (bit < words.size() * 8) g.dark[y * size + x] = words[bit / 8] >> (7 - bit % 8) & 1;
                bit++;
            }
    }

    int best = 0, least = -1;
    for (int mask = 0; mask < 8; mask++) {
        g.flip(mask), g.format(mask);
        const int p = g.penalty();
        if (least < 0 || p < least) best = mask, least = p;
        g.flip(mask);                                            // back
    }
    g.flip(best), g.format(best);
    return {size, std::move(g.dark)};
}

}
