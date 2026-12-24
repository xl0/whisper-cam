// SPDX-License-Identifier: MIT
// A USB camera through V4L2, YUYV frames.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

class Camera {
public:
    explicit Camera(const std::string& device);
    ~Camera();
    // Replace rgb (width x height, 0xAARRGGBB) with the newest frame, if there is one.
    bool grab(std::vector<uint32_t>& rgb);
    int  width = 640, height = 480;
private:
    struct Map { void* p; size_t n; };
    int fd;
    std::vector<Map> buffers;
};
