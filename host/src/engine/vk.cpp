// SPDX-License-Identifier: MIT
#include "vk.h"
#include <algorithm>
#include <cstring>

#define CHECK(x) do { VkResult r_ = (x); if (r_ != VK_SUCCESS) fail(std::string(#x) + " = " + std::to_string(r_)); } while (0)

static VkInstance make_instance() {
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ci.pApplicationInfo = &app;
    VkInstance i;
    CHECK(vkCreateInstance(&ci, nullptr, &i));
    return i;
}

static std::vector<VkPhysicalDevice> physical(VkInstance i) {
    uint32_t n = 0;
    CHECK(vkEnumeratePhysicalDevices(i, &n, nullptr));
    std::vector<VkPhysicalDevice> d(n);
    CHECK(vkEnumeratePhysicalDevices(i, &n, d.data()));
    return d;
}

std::vector<std::string> Vk::list() {
    VkInstance i = make_instance();
    std::vector<std::string> out;
    for (auto d : physical(i)) {
        VkPhysicalDeviceProperties p;
        vkGetPhysicalDeviceProperties(d, &p);
        out.push_back(p.deviceName);
    }
    vkDestroyInstance(i, nullptr);
    return out;
}

Vk::Vk(const std::string& want) {
    instance = make_instance();
    int best = -1;
    auto all = physical(instance);
    for (size_t i = 0; i < all.size(); i++) {
        VkPhysicalDeviceProperties p;
        vkGetPhysicalDeviceProperties(all[i], &p);
        int score = 0;
        if (!want.empty()) {
            score = (want == std::to_string(i) || std::string(p.deviceName).find(want) != std::string::npos) ? 1 : -1;
        } else if (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) score = 3;
        else if (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU) score = 2;
        if (score > best) { best = score; phys = all[i]; name = p.deviceName; tick = p.limits.timestampPeriod * 1e-9; }
    }
    if (best < 0) fail("no Vulkan device matches '" + want + "'");

    uint32_t nq = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(phys, &nq, nullptr);
    std::vector<VkQueueFamilyProperties> q(nq);
    vkGetPhysicalDeviceQueueFamilyProperties(phys, &nq, q.data());
    uint32_t family = 0;
    while (family < nq && !(q[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) family++;
    if (family == nq) fail("no compute queue");

    VkPhysicalDeviceVulkan12Features f12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceVulkan11Features f11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES, &f12};
    VkPhysicalDeviceFeatures2 f{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f11};
    vkGetPhysicalDeviceFeatures2(phys, &f);
    fp16 = f12.shaderFloat16 && f11.storageBuffer16BitAccess;

    VkPhysicalDeviceVulkan12Features e12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceVulkan11Features e11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES, &e12};
    e12.shaderFloat16 = fp16;
    e11.storageBuffer16BitAccess = fp16;
    float priority = 1;
    VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qci.queueFamilyIndex = family;
    qci.queueCount = 1;
    qci.pQueuePriorities = &priority;
    VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &e11};
    dci.queueCreateInfoCount = 1;
    dci.pQueueCreateInfos = &qci;
    CHECK(vkCreateDevice(phys, &dci, nullptr, &dev));
    vkGetDeviceQueue(dev, family, 0, &queue);

    VkDescriptorSetLayoutBinding b[BINDINGS]{};
    for (int i = 0; i < BINDINGS; i++)
        b[i] = {uint32_t(i), VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
    VkDescriptorSetLayoutCreateInfo lci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    lci.bindingCount = BINDINGS;
    lci.pBindings = b;
    CHECK(vkCreateDescriptorSetLayout(dev, &lci, nullptr, &set_layout));
    VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT, 0, PUSH};
    VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    plci.setLayoutCount = 1;
    plci.pSetLayouts = &set_layout;
    plci.pushConstantRangeCount = 1;
    plci.pPushConstantRanges = &range;
    CHECK(vkCreatePipelineLayout(dev, &plci, nullptr, &layout));
    VkDescriptorPoolSize size{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, BINDINGS};
    VkDescriptorPoolCreateInfo pci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    pci.maxSets = 1;
    pci.poolSizeCount = 1;
    pci.pPoolSizes = &size;
    CHECK(vkCreateDescriptorPool(dev, &pci, nullptr, &descriptors));
    VkDescriptorSetAllocateInfo sai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    sai.descriptorPool = descriptors;
    sai.descriptorSetCount = 1;
    sai.pSetLayouts = &set_layout;
    CHECK(vkAllocateDescriptorSets(dev, &sai, &set));
    VkCommandPoolCreateInfo cpci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    cpci.queueFamilyIndex = family;
    cpci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    CHECK(vkCreateCommandPool(dev, &cpci, nullptr, &commands));
    VkCommandBufferAllocateInfo cbai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    cbai.commandPool = commands;
    cbai.commandBufferCount = 1;
    CHECK(vkAllocateCommandBuffers(dev, &cbai, &cmd));
    VkFenceCreateInfo fci{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    CHECK(vkCreateFence(dev, &fci, nullptr, &fence));
    VkQueryPoolCreateInfo qpci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
    qpci.queryType = VK_QUERY_TYPE_TIMESTAMP;
    qpci.queryCount = 4;
    CHECK(vkCreateQueryPool(dev, &qpci, nullptr, &queries));
}

Vk::~Vk() {
    vkDeviceWaitIdle(dev);
    for (auto p : pipelines) vkDestroyPipeline(dev, p, nullptr);
    for (auto& b : buffers) { vkDestroyBuffer(dev, b.buffer, nullptr); vkFreeMemory(dev, b.memory, nullptr); }
    vkDestroyQueryPool(dev, queries, nullptr);
    vkDestroyFence(dev, fence, nullptr);
    vkDestroyCommandPool(dev, commands, nullptr);
    vkDestroyDescriptorPool(dev, descriptors, nullptr);
    vkDestroyPipelineLayout(dev, layout, nullptr);
    vkDestroyDescriptorSetLayout(dev, set_layout, nullptr);
    vkDestroyDevice(dev, nullptr);
    vkDestroyInstance(instance, nullptr);
}

Buffer Vk::buffer(size_t size, Memory kind) {
    Buffer b;
    b.size = std::max<size_t>(size, 16);
    VkBufferCreateInfo ci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    ci.size = b.size;
    ci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    CHECK(vkCreateBuffer(dev, &ci, nullptr, &b.buffer));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev, b.buffer, &req);
    VkPhysicalDeviceMemoryProperties mp;
    vkGetPhysicalDeviceMemoryProperties(phys, &mp);
    const VkMemoryPropertyFlags host = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    VkMemoryPropertyFlags need = kind == Memory::Device ? VkMemoryPropertyFlags(VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT) : host;
    VkMemoryPropertyFlags like = kind == Memory::Upload ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT
                               : kind == Memory::Readback ? VK_MEMORY_PROPERTY_HOST_CACHED_BIT : 0;
    int type = -1;
    for (uint32_t i = 0; i < mp.memoryTypeCount; i++) {
        auto f = mp.memoryTypes[i].propertyFlags;
        if (!(req.memoryTypeBits & 1u << i) || (f & need) != need) continue;
        if (type < 0 || (f & like) == like) type = int(i);
        if ((f & like) == like) break;
    }
    if (type < 0) fail("no suitable memory type");
    VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    ai.allocationSize = req.size;
    ai.memoryTypeIndex = uint32_t(type);
    CHECK(vkAllocateMemory(dev, &ai, nullptr, &b.memory));
    CHECK(vkBindBufferMemory(dev, b.buffer, b.memory, 0));
    if (kind != Memory::Device) CHECK(vkMapMemory(dev, b.memory, 0, VK_WHOLE_SIZE, 0, &b.map));
    buffers.push_back(b);
    return b;
}

void Vk::bind(int slot, const Buffer& b) {
    VkDescriptorBufferInfo info{b.buffer, 0, VK_WHOLE_SIZE};
    VkWriteDescriptorSet w{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    w.dstSet = set;
    w.dstBinding = uint32_t(slot);
    w.descriptorCount = 1;
    w.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
    w.pBufferInfo = &info;
    vkUpdateDescriptorSets(dev, 1, &w, 0, nullptr);
}

VkPipeline Vk::pipeline(const uint32_t* spirv, size_t bytes, uint32_t spec0) {
    VkShaderModuleCreateInfo mci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    mci.codeSize = bytes;
    mci.pCode = spirv;
    VkShaderModule module;
    CHECK(vkCreateShaderModule(dev, &mci, nullptr, &module));
    VkSpecializationMapEntry entry{0, 0, 4};
    VkSpecializationInfo spec{1, &entry, 4, &spec0};
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0, VK_SHADER_STAGE_COMPUTE_BIT,
                module, "main", &spec};
    ci.layout = layout;
    VkPipeline p;
    CHECK(vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p));
    vkDestroyShaderModule(dev, module, nullptr);
    pipelines.push_back(p);
    return p;
}

VkCommandBuffer Vk::begin() {
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    CHECK(vkBeginCommandBuffer(cmd, &bi));
    vkCmdResetQueryPool(cmd, queries, 0, 4);
    vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, queries, 0);
    stamps = 1;
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 1, &set, 0, nullptr);
    return cmd;
}

void Vk::dispatch(VkPipeline p, const void* push, size_t push_size, uint32_t invocations) {
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, p);
    vkCmdPushConstants(cmd, layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, uint32_t(push_size), push);
    vkCmdDispatch(cmd, (invocations + 63) / 64, 1, 1);
}

void Vk::barrier() {
    VkMemoryBarrier m{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    m.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    m.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_READ_BIT |
                      VK_ACCESS_HOST_READ_BIT;
    const VkPipelineStageFlags s = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT;
    vkCmdPipelineBarrier(cmd, s, s | VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &m, 0, nullptr, 0, nullptr);
}

void Vk::copy(const Buffer& from, const Buffer& to, size_t size) {
    VkBufferCopy c{0, 0, size};
    vkCmdCopyBuffer(cmd, from.buffer, to.buffer, 1, &c);
}

void Vk::stamp() { vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, queries, stamps++); }

std::vector<double> Vk::run() {
    barrier();
    stamp();
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    si.commandBufferCount = 1;
    si.pCommandBuffers = &cmd;
    CHECK(vkQueueSubmit(queue, 1, &si, fence));
    CHECK(vkWaitForFences(dev, 1, &fence, VK_TRUE, UINT64_MAX));
    CHECK(vkResetFences(dev, 1, &fence));
    uint64_t t[4];
    CHECK(vkGetQueryPoolResults(dev, queries, 0, stamps, sizeof t, t, 8,
                                VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT));
    std::vector<double> out;
    for (uint32_t i = 1; i < stamps; i++) out.push_back(double(t[i] - t[i - 1]) * tick);
    return out;
}
