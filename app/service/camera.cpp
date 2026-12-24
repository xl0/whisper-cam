// SPDX-License-Identifier: MIT
#include "camera.h"
#include <fcntl.h>
#include <linux/videodev2.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <turbojpeg.h>
#include <unistd.h>
#include <stdexcept>
#include <vector>

namespace {

// 10 frames a second: a wall, pipes with flanges, and a tick that shows that it moves.
class SimCamera : public Camera {
public:
    static constexpr int W = 1280, H = 720;
    bool grab(Frame& f, double now) override {
        if (now < next) return false;
        next = now + 0.1;
        std::vector<uint8_t> y(W * H);
        for (int j = 0; j < H; j++)
            for (int i = 0; i < W; i++) {
                int v = 70 + 40 * j / H + ((i % 160 < 3 || j % 160 < 3) ? 25 : 0);
                for (int pipe : {200, 470})
                    if (std::abs(j - pipe) < 30) v = 150 - 3 * std::abs(j - pipe);
                for (int flange : {330, 900})
                    if (std::abs(i - flange) < 12 && (std::abs(j - 200) < 55 || std::abs(j - 470) < 55)) v = 185;
                if (j < 24 && i >= (count % 64) * 20 && i < (count % 64) * 20 + 20) v = 230;
                y[size_t(j) * W + i] = uint8_t(v);
            }
        count++;
        unsigned char* out = nullptr;
        unsigned long n = 0;
        tjhandle tj = tjInitCompress();
        const int bad = tjCompress2(tj, y.data(), W, 0, H, TJPF_GRAY, &out, &n, TJSAMP_GRAY, 75, 0);
        tjDestroy(tj);
        if (bad) throw std::runtime_error("cannot make a JPEG");
        f.time = now;
        f.jpeg.assign(reinterpret_cast<char*>(out), n);
        tjFree(out);
        return true;
    }
private:
    double next = 0;
    int count = 0;
};

class V4l2Camera : public Camera {
public:
    explicit V4l2Camera(const std::string& device) : fd(open(device.c_str(), O_RDWR | O_NONBLOCK)) {
        if (fd < 0) throw std::runtime_error("cannot open camera " + device);
        v4l2_format f{};
        f.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        f.fmt.pix.width = 1920;
        f.fmt.pix.height = 1080;
        f.fmt.pix.pixelformat = V4L2_PIX_FMT_MJPEG;
        control(VIDIOC_S_FMT, &f, "cannot set the format");
        if (f.fmt.pix.pixelformat != V4L2_PIX_FMT_MJPEG) throw std::runtime_error("camera has no MJPEG format");
        v4l2_requestbuffers req{};
        req.count = 4;
        req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        req.memory = V4L2_MEMORY_MMAP;
        control(VIDIOC_REQBUFS, &req, "no buffers");
        for (unsigned i = 0; i < req.count; i++) {
            v4l2_buffer b{};
            b.type = req.type;
            b.memory = req.memory;
            b.index = i;
            control(VIDIOC_QUERYBUF, &b, "query buffer");
            void* p = mmap(nullptr, b.length, PROT_READ, MAP_SHARED, fd, b.m.offset);
            if (p == MAP_FAILED) throw std::runtime_error("camera: mmap");
            buffers.push_back({p, b.length});
            control(VIDIOC_QBUF, &b, "queue buffer");
        }
        int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        control(VIDIOC_STREAMON, &type, "cannot start");
    }
    ~V4l2Camera() override {
        for (auto& [p, n] : buffers) munmap(p, n);
        close(fd);
    }
    bool grab(Frame& f, double now) override {
        bool got = false;
        for (;;) {
            v4l2_buffer b{};
            b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            b.memory = V4L2_MEMORY_MMAP;
            if (ioctl(fd, VIDIOC_DQBUF, &b) < 0) return got;
            if (!(b.flags & V4L2_BUF_FLAG_ERROR)) {
                const bool monotonic = (b.flags & V4L2_BUF_FLAG_TIMESTAMP_MASK) == V4L2_BUF_FLAG_TIMESTAMP_MONOTONIC;
                f.time = monotonic ? b.timestamp.tv_sec + 1e-6 * b.timestamp.tv_usec : now;
                f.jpeg.assign(static_cast<const char*>(buffers[b.index].first), b.bytesused);
                got = true;
            }
            control(VIDIOC_QBUF, &b, "queue buffer");
        }
    }
private:
    void control(unsigned long request, void* arg, const char* what) {
        if (ioctl(fd, request, arg) < 0) throw std::runtime_error(std::string("camera: ") + what);
    }
    int fd;
    std::vector<std::pair<void*, size_t>> buffers;
};

}

std::unique_ptr<Camera> open_camera(const std::string& name) {
    if (name == "sim") return std::make_unique<SimCamera>();
    return std::make_unique<V4l2Camera>(name);
}
