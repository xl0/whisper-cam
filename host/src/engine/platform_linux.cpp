// SPDX-License-Identifier: MIT
#include "platform.h"
#include <arpa/inet.h>
#include <linux/filter.h>
#include <netinet/in.h>
#include <poll.h>
#include <pthread.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <algorithm>
#include <cerrno>
#include <ctime>
#include "common.h"

static sockaddr_in address(const std::string& ip, int port) {
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(uint16_t(port));
    if (inet_pton(AF_INET, ip.c_str(), &a.sin_addr) != 1) fail("not an IPv4 address: " + ip);
    return a;
}

static int bound_socket(int port, bool shared) {
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) fail_errno("socket");
    int yes = 1, size = 64 << 20;
    setsockopt(fd, SOL_SOCKET, SO_BROADCAST, &yes, sizeof yes);
    if (shared && setsockopt(fd, SOL_SOCKET, SO_REUSEPORT, &yes, sizeof yes)) fail_errno("SO_REUSEPORT");
    // beyond net.core.rmem_max only with CAP_NET_ADMIN; without it this call just fails
    if (setsockopt(fd, SOL_SOCKET, SO_RCVBUFFORCE, &size, sizeof size))
        setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &size, sizeof size);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(uint16_t(port));
    if (bind(fd, reinterpret_cast<sockaddr*>(&a), sizeof a)) fail_errno("bind port " + std::to_string(port));
    return fd;
}

static int port_of(int fd) {
    sockaddr_in a{};
    socklen_t n = sizeof a;
    getsockname(fd, reinterpret_cast<sockaddr*>(&a), &n);
    return ntohs(a.sin_port);
}

Udp::Udp(int port, int sockets) {
    if (sockets > 1 && port) close(bound_socket(port, false));    // fails if another receiver has it
    for (int i = 0; i < sockets; i++) {
        fds.push_back(bound_socket(port, sockets > 1));
        port = port_of(fds[0]);
    }
    if (sockets > 1) {
        // index of the socket = seq % sockets; a datagram too short for this goes to the first
        sock_filter code[] = {{BPF_LD | BPF_B | BPF_ABS, 0, 0, 8},
                              {BPF_ALU | BPF_MOD | BPF_K, 0, 0, uint32_t(sockets)},
                              {BPF_RET | BPF_A, 0, 0, 0}};
        sock_fprog program{3, code};
        if (setsockopt(fds[0], SOL_SOCKET, SO_ATTACH_REUSEPORT_CBPF, &program, sizeof program))
            fail_errno("SO_ATTACH_REUSEPORT_CBPF");
    }
}

Udp::~Udp() {
    for (int fd : fds) close(fd);
}

int Udp::port() const { return port_of(fds[0]); }

size_t Udp::receive_buffer() const {
    size_t total = 0;
    for (int fd : fds) {
        int size = 0;
        socklen_t n = sizeof size;
        getsockopt(fd, SOL_SOCKET, SO_RCVBUF, &size, &n);
        total += size_t(size);
    }
    return total;
}

bool Udp::receive(Datagrams& d, int timeout_ms) {
    constexpr int EACH = 4;      // per socket and turn: keeps the disorder below a few dozen packets
    mmsghdr msg[Datagrams::COUNT]{};
    iovec iov[Datagrams::COUNT];
    for (int i = 0; i < Datagrams::COUNT; i++) {
        iov[i] = {d.at(i), d.stride};
        msg[i].msg_hdr.msg_iov = &iov[i];
        msg[i].msg_hdr.msg_iovlen = 1;
    }
    d.count = 0;
    for (int attempt = 0; attempt < 2; attempt++) {
        for (int fd : fds) {
            const int want = std::min(EACH, Datagrams::COUNT - d.count);
            if (!want) break;
            const int n = recvmmsg(fd, msg + d.count, unsigned(want), MSG_DONTWAIT, nullptr);
            for (int i = 0; i < n; i++) d.size[d.count + i] = int(msg[d.count + i].msg_len);
            d.count += std::max(n, 0);
        }
        if (d.count || attempt) break;
        std::vector<pollfd> p;
        for (int fd : fds) p.push_back({fd, POLLIN, 0});
        if (poll(p.data(), p.size(), timeout_ms) <= 0) return false;
    }
    return d.count > 0;
}

void Udp::send(const std::string& ip, int port, const void* data, size_t size) {
    sockaddr_in a = address(ip, port);
    if (sendto(fds[0], data, size, 0, reinterpret_cast<sockaddr*>(&a), sizeof a) < 0) fail_errno("sendto");
}

void Udp::send_batch(const std::string& ip, int port, Datagrams& d) {
    sockaddr_in a = address(ip, port);
    mmsghdr msg[Datagrams::COUNT]{};
    iovec iov[Datagrams::COUNT];
    for (int i = 0; i < d.count; i++) {
        iov[i] = {d.at(i), size_t(d.size[i])};
        msg[i].msg_hdr = {&a, sizeof a, &iov[i], 1, nullptr, 0, 0};
    }
    for (int done = 0; done < d.count;) {
        int n = sendmmsg(fds[0], msg + done, unsigned(d.count - done), 0);
        if (n < 0) fail_errno("sendmmsg");
        done += n;
    }
}

bool Udp::receive_from(std::vector<uint8_t>& data, std::string& ip, int& port, int timeout_ms) {
    pollfd p{fds[0], POLLIN, 0};
    if (poll(&p, 1, timeout_ms) <= 0) return false;
    data.resize(2048);
    sockaddr_in a{};
    socklen_t len = sizeof a;
    ssize_t n = recvfrom(fds[0], data.data(), data.size(), 0, reinterpret_cast<sockaddr*>(&a), &len);
    if (n < 0) fail_errno("recvfrom");
    data.resize(size_t(n));
    char s[INET_ADDRSTRLEN];
    inet_ntop(AF_INET, &a.sin_addr, s, sizeof s);
    ip = s;
    port = ntohs(a.sin_port);
    return true;
}

double thread_seconds() {
    timespec t;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    return double(t.tv_sec) + 1e-9 * double(t.tv_nsec);
}

void name_thread(const char* name, bool urgent) {
    pthread_setname_np(pthread_self(), name);
    if (urgent) setpriority(PRIO_PROCESS, id_t(syscall(SYS_gettid)), -10);   // needs CAP_SYS_NICE
}
