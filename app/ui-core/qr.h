// SPDX-License-Identifier: MIT
// QR codes (ISO/IEC 18004), as far as the camera needs them: byte mode, error correction M,
// versions 1 to 6, which hold up to QR_MOST bytes.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

namespace ui {

constexpr size_t QR_MOST = 106;

struct Qr {
    int size = 0;                        // modules a side, without the quiet zone; 0: no code
    std::vector<uint8_t> dark;           // size * size, by rows from the top: 1 or 0
};
Qr qr_encode(const std::string& text);   // none if the text is over QR_MOST

}
