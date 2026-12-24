// SPDX-License-Identifier: MIT
// The little of Vulkan compute the beamformer needs: one device, buffers, pipelines sharing one
// descriptor set, one command buffer, timestamps.
#pragma once
#include <vulkan/vulkan.h>
#include <string>
#include <vector>
#include "common.h"

struct Buffer {
    VkBuffer       buffer = VK_NULL_HANDLE;
    VkDeviceMemory memory = VK_NULL_HANDLE;
    void*          map = nullptr;       // host visible kinds only
    size_t         size = 0;
};

enum class Memory { Device, Upload, Readback };

class Vk {
public:
    static constexpr int BINDINGS = 8;
    static constexpr int PUSH = 64;

    // device: index or part of the name; empty = first discrete, else integrated, else any.
    explicit Vk(const std::string& device);
    ~Vk();
    static std::vector<std::string> list();

    std::string name;
    bool        fp16 = false;          // shaderFloat16 and 16-bit storage

    Buffer     buffer(size_t size, Memory kind);
    void       bind(int slot, const Buffer& b);
    VkPipeline pipeline(const uint32_t* spirv, size_t bytes, uint32_t spec0);

    VkCommandBuffer begin();           // records into the one command buffer
    void            dispatch(VkPipeline p, const void* push, size_t push_size, uint32_t invocations);
    void            barrier();         // between shader stages and copies
    void            copy(const Buffer& from, const Buffer& to, size_t size);
    void            stamp();           // ends an interval to be timed (up to 3 before run)
    std::vector<double> run();         // submit, wait; GPU seconds of each interval

private:
    VkInstance            instance{};
    VkPhysicalDevice      phys{};
    VkDevice              dev{};
    VkQueue               queue{};
    VkDescriptorSetLayout set_layout{};
    VkPipelineLayout      layout{};
    VkDescriptorPool      descriptors{};
    VkDescriptorSet       set{};
    VkCommandPool         commands{};
    VkCommandBuffer       cmd{};
    VkFence               fence{};
    VkQueryPool           queries{};
    double                tick = 0;        // seconds per timestamp unit
    uint32_t              stamps = 0;
    std::vector<VkPipeline> pipelines;
    std::vector<Buffer>     buffers;
};
