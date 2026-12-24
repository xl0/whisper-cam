// SPDX-License-Identifier: MIT
// The video camera: MJPEG frames from V4L2 as received, or a drawn scene in its place.
#pragma once
#include <cstdint>
#include <memory>
#include <string>

struct Frame {
    double time = 0;          // CLOCK_MONOTONIC, s
    std::string jpeg;
};

class Camera {
public:
    virtual ~Camera() = default;
    // The newest frame since the last call; false if there is none.
    virtual bool grab(Frame& f, double now) = 0;
};

// "sim", or a V4L2 device; throws if it cannot be used.
std::unique_ptr<Camera> open_camera(const std::string& name);
