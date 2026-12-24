// SPDX-License-Identifier: MIT
#include "camera.h"
#include <fcntl.h>
#include <linux/videodev2.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#include <algorithm>
#include <stdexcept>

static void control(int fd, unsigned long request, void* arg, const char* what) {
    if (ioctl(fd, request, arg) < 0) throw std::runtime_error(std::string("camera: ") + what);
}

Camera::Camera(const std::string& device) : fd(open(device.c_str(), O_RDWR | O_NONBLOCK)) {
    if (fd < 0) throw std::runtime_error("cannot open camera " + device);
    v4l2_format f{};
    f.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    f.fmt.pix.width = width;
    f.fmt.pix.height = height;
    f.fmt.pix.pixelformat = V4L2_PIX_FMT_YUYV;
    control(fd, VIDIOC_S_FMT, &f, "cannot set the format");
    if (f.fmt.pix.pixelformat != V4L2_PIX_FMT_YUYV) throw std::runtime_error("camera has no YUYV format");
    width = int(f.fmt.pix.width);
    height = int(f.fmt.pix.height);
    v4l2_requestbuffers req{};
    req.count = 3;
    req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    req.memory = V4L2_MEMORY_MMAP;
    control(fd, VIDIOC_REQBUFS, &req, "no buffers");
    for (unsigned i = 0; i < req.count; i++) {
        v4l2_buffer b{};
        b.type = req.type;
        b.memory = req.memory;
        b.index = i;
        control(fd, VIDIOC_QUERYBUF, &b, "query buffer");
        void* p = mmap(nullptr, b.length, PROT_READ, MAP_SHARED, fd, b.m.offset);
        if (p == MAP_FAILED) throw std::runtime_error("camera: mmap");
        buffers.push_back({p, b.length});
        control(fd, VIDIOC_QBUF, &b, "queue buffer");
    }
    int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    control(fd, VIDIOC_STREAMON, &type, "cannot start");
}

Camera::~Camera() {
    for (auto& m : buffers) munmap(m.p, m.n);
    close(fd);
}

bool Camera::grab(std::vector<uint32_t>& rgb) {
    v4l2_buffer b{};
    b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    b.memory = V4L2_MEMORY_MMAP;
    if (ioctl(fd, VIDIOC_DQBUF, &b) < 0) return false;     // nothing new
    const auto* in = static_cast<const uint8_t*>(buffers[b.index].p);
    rgb.resize(size_t(width) * height);
    for (size_t i = 0; i + 1 < rgb.size() && 2 * i + 3 < b.bytesused; i += 2) {
        const int u = in[2 * i + 1] - 128, v = in[2 * i + 3] - 128;
        for (int j = 0; j < 2; j++) {
            const int y = in[2 * (i + j)];
            auto c = [](int x) { return uint32_t(std::clamp(x, 0, 255)); };
            rgb[i + j] = 0xff000000u | c(y + (359 * v >> 8)) << 16 | c(y - ((88 * u + 183 * v) >> 8)) << 8 |
                         c(y + (454 * u >> 8));
        }
    }
    control(fd, VIDIOC_QBUF, &b, "queue buffer");
    return true;
}
