// SPDX-License-Identifier: MIT
// Buffers and geometry shared by the beamforming shaders. Built twice: FP32, and FP16 (-DFP16)
// for the snapshots, the block beams and their sums.
#ifdef FP16
#extension GL_EXT_shader_16bit_storage : require
#extension GL_EXT_shader_explicit_arithmetic_types_float16 : require
#define REAL float16_t
#define VEC4 f16vec4
#else
#define REAL float
#define VEC4 vec4
#endif

#extension GL_EXT_control_flow_attributes : require

layout(constant_id = 0) const uint GROUPS = 5;   // snapshot columns / 4
layout(local_size_x = 64) in;

struct Bin {
    float k;              // wave number, rad/m
    float trace;          // of the cross-spectral matrix
    float func_scale;     // lambda_max / mics
    uint  nx, ny;         // this bin's direction grid
    uint  out_offset;     // of its beams
    uint  z_offset;       // of its block beams, in VEC4
    uint  pad;
};

layout(std430, binding = 0) readonly buffer Mics   { vec4 mic[]; };      // x, y, x^2+y^2, -
layout(std430, binding = 1) readonly buffer Snaps  { VEC4 snap[]; };     // [bin][mic][group]{re, im}
layout(std430, binding = 2) readonly buffer Weight { float weight[]; };  // [bin]{das[K], func[K]}
layout(std430, binding = 3) readonly buffer Bins   { Bin bins[]; };
layout(std430, binding = 4) buffer Beams           { vec2 beam[]; };     // das, functional root
layout(std430, binding = 5) buffer BlockBeams      { VEC4 z[]; };        // [point][block][group]{re, im}
layout(std430, binding = 6) readonly buffer Blocks { vec4 blk[]; };      // centre x, y, |c|^2; uintBitsToFloat(first | count << 16)
layout(std430, binding = 7) writeonly buffer Out   { vec2 map_out[]; };  // levels, functional

layout(push_constant) uniform Push {
    uint  bin;            // resample: first bin
    uint  bin_end;        // resample only
    float inv_focus;      // 1/m; 0 = far field
    float span_x, span_y; // direction cosines at the grid's edges
    uint  mics, blocks;
    uint  tile;           // two-stage: fine points per coarse point, each way
    uint  out_nx, out_ny;
    float nu;
} pc;

vec2 direction(uint ix, uint iy, uint nx, uint ny) {
    return vec2(pc.span_x, pc.span_y) * (2.0 * vec2(ix, iy) / vec2(nx - 1, ny - 1) - 1.0);
}

// (distance from the focus point to p) - (focus distance); p2 = |p|^2. Stable in FP32.
float path(vec2 p, float p2, vec2 u) {
    float pu = dot(p, u);
    float root = sqrt(max(1.0 - 2.0 * pu * pc.inv_focus + p2 * pc.inv_focus * pc.inv_focus, 0.0));
    return (p2 * pc.inv_focus - 2.0 * pu) / (root + 1.0);
}
