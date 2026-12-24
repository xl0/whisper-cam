// SPDX-License-Identifier: MIT
// The protocol between wcamd and its clients: messages and the settings both sides know.
// A message is one line of words; if the last word is +N, N bytes of payload follow the line.
// Spaces, '%', '+' and control characters inside a word are sent as %XX. See ../README.md.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>

struct Msg {
    std::vector<std::string> words;
    std::string blob;

    Msg() = default;
    Msg(std::initializer_list<std::string> w) : words(w) {}
    const std::string& verb() const { static const std::string none; return words.empty() ? none : words[0]; }
    std::string str(size_t i) const { return i < words.size() ? words[i] : std::string(); }
    double num(size_t i, double otherwise = 0) const {
        return i < words.size() ? std::strtod(words[i].c_str(), nullptr) : otherwise;
    }
};

inline std::string fmt(double v, int digits = 6) {
    char b[40];
    std::snprintf(b, sizeof b, "%.*g", digits, v);
    return b;
}
inline std::string fmt_time(double t) {
    char b[40];
    std::snprintf(b, sizeof b, "%.4f", t);
    return b;
}

inline std::string encode(const Msg& m) {
    std::string out;
    for (const auto& w : m.words) {
        if (!out.empty()) out += ' ';
        if (w.empty()) out += "%00";
        for (unsigned char c : w)
            if (c <= ' ' || c == '%' || c == '+') {
                char b[4];
                std::snprintf(b, sizeof b, "%%%02X", c);
                out += b;
            } else
                out += char(c);
    }
    if (!m.blob.empty()) out += " +" + std::to_string(m.blob.size());
    out += '\n';
    out += m.blob;
    return out;
}

// Takes one whole message off the front of `in`; false if there is none yet.
inline bool decode(std::string& in, Msg& m) {
    const size_t end = in.find('\n');
    if (end == std::string::npos) return false;
    m = Msg();
    size_t payload = 0;
    for (size_t a = 0; a < end;) {
        size_t b = in.find(' ', a);
        if (b == std::string::npos || b > end) b = end;
        if (in[a] == '+')
            payload = std::strtoull(in.c_str() + a + 1, nullptr, 10);
        else {
            std::string w;
            for (size_t i = a; i < b; i++)
                if (in[i] == '%' && i + 2 < b) {
                    const char c = char(std::strtol(in.substr(i + 1, 2).c_str(), nullptr, 16));
                    if (c) w += c;
                    i += 2;
                } else
                    w += in[i];
            m.words.push_back(w);
        }
        a = b + 1;
    }
    if (in.size() < end + 1 + payload) return false;
    m.blob = in.substr(end + 1, payload);
    in.erase(0, end + 1 + payload);
    return true;
}

// Settings: owned and kept by the service, changed by clients with "set KEY VALUE".
inline const std::map<std::string, std::string>& default_settings() {
    static const std::map<std::string, std::string> d = {
        {"hand", "right"},      // the hand on the grip; "left" mirrors keys and knobs
        {"band_lo", "2000"},    // Hz
        {"band_hi", "100000"},
        {"focus", "auto"},      // or metres, 0 = far
        {"range", "10"},        // dB of the map shown below its maximum
        {"floor", "off"},       // or dB re full scale: nothing below it is shown
        {"volume", "5"},        // 0..10
        {"map", "sharp"},       // or "level"
        {"view", "0"},          // declutter: 0 all, 1 markers, 2 picture only
        {"raw", "off"},         // raw audio with a capture
        {"check", "off"},       // microphone self-check
        {"bright", "80"},       // screen, %
        {"phone", "off"},       // the hotspot and the page on it; off after every start
    };
    return d;
}
