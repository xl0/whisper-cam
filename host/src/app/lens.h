// SPDX-License-Identifier: MIT
// From a direction to the camera's pixel and back. Directions: +x right, +y up, +z ahead, unit length.
// Pixels as in OpenCV: +y down, whole numbers are pixel centres.
#pragma once
#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>

struct Direction { double x = 0, y = 0, z = 0; };      // all zero: none

struct Lens {
    bool   fisheye = false;
    double w = 0, h = 0;                               // size of the picture that the rest holds for
    double fx = 0, fy = 0, cx = 0, cy = 0;
    // Fisheye, as OpenCV's: an angle t off the axis lands at f t (1 + k1 t^2 + k2 t^4 + k3 t^6 + k4 t^8).
    double k[4] = {};
    double most = M_PI;                                // angle up to which that grows

    // A lens without errors for a picture of w x h, hfov degrees over its width; the fisheye equidistant.
    static Lens ideal(bool fisheye, double hfov, double w, double h) {
        Lens l;
        l.fisheye = fisheye;
        l.w = w;
        l.h = h;
        const double half = hfov * M_PI / 360;
        if (!(half > 0 && half < (fisheye ? M_PI : M_PI / 2))) throw std::runtime_error("no lens has this --hfov");
        l.fx = l.fy = l.w / 2 / (fisheye ? half : std::tan(half));
        l.cx = (l.w - 1) / 2;
        l.cy = (l.h - 1) / 2;
        return l;
    }
    // Lines "model fisheye|pinhole", "size W H", "focal FX FY", "centre CX CY", "k K1 K2 K3 K4" (fisheye).
    static Lens load(const std::string& path) {
        std::ifstream f(path);
        if (!f) throw std::runtime_error("cannot open " + path);
        Lens l;
        int given = 0;
        for (std::string line; std::getline(f, line);) {
            std::istringstream s(line);
            std::string name, model;
            if (!(s >> name) || name[0] == '#') continue;
            if (name == "model") s >> model, l.fisheye = model == "fisheye", given |= 1;
            else if (name == "size") s >> l.w >> l.h, given |= 2;
            else if (name == "focal") s >> l.fx >> l.fy, given |= 4;
            else if (name == "centre") s >> l.cx >> l.cy, given |= 8;
            else if (name == "k") s >> l.k[0] >> l.k[1] >> l.k[2] >> l.k[3], given |= 16;
            else s.setstate(std::ios::failbit);
            if (!s || (name == "model" && !l.fisheye && model != "pinhole")) throw std::runtime_error("not understood in " + path + ": " + line);
        }
        if (given != (l.fisheye ? 31 : 15)) throw std::runtime_error(path + " needs model, size, focal, centre, and k for a fisheye only");
        for (l.most = 0; l.most < M_PI && l.radius(l.most + 1e-3) > l.radius(l.most);) l.most += 1e-3;
        return l;
    }

    double radius(double t) const {
        const double q = t * t;
        return t * (1 + q * (k[0] + q * (k[1] + q * (k[2] + q * k[3]))));
    }
    bool project(const Direction& d, double& px, double& py) const {
        const double r = std::hypot(d.x, d.y), t = std::atan2(r, d.z);
        if (fisheye ? t > most : d.z <= 0) return false;
        const double out = r > 0 ? (fisheye ? radius(t) : r / d.z) / r : 0;
        px = cx + fx * out * d.x;
        py = cy - fy * out * d.y;
        return true;
    }
    Direction direction(double px, double py) const {
        const double x = (px - cx) / fx, y = (cy - py) / fy, r = std::hypot(x, y);
        double t = std::atan(r);
        if (fisheye) {
            if (r > radius(most)) return {};
            double lo = 0, hi = most;
            while (hi - lo > 1e-7) (radius(t = (lo + hi) / 2) < r ? lo : hi) = t;
        }
        const double out = r > 0 ? std::sin(t) / r : 0;
        return {x * out, y * out, std::cos(t)};
    }
};
