// SPDX-License-Identifier: MIT
// Accumulate columns times a steering phasor, and turn the sums into the two maps.
VEC4 yr[GROUPS], yi[GROUPS];

void clear_sums() {
    [[unroll]] for (uint g = 0; g < GROUPS; g++) { yr[g] = VEC4(0); yi[g] = VEC4(0); }
}

// Add the columns at snap[x] (or z[x]) times the phasor. A macro: the buffers differ.
#define ADD(buffer, x, phase) {                                                   \
    float ph = (phase);                                                           \
    REAL wr = REAL(cos(ph)), wi = REAL(sin(ph));                                  \
    [[unroll]] for (uint g = 0; g < GROUPS; g++) {                                \
        VEC4 xr = buffer[(x) + 2 * g], xi = buffer[(x) + 2 * g + 1];              \
        yr[g] += wr * xr - wi * xi;                                               \
        yi[g] += wr * xi + wi * xr;                                               \
    }                                                                             \
}

void store_beam(uint bin, uint point) {
    float das = 0.0, func = 0.0;
    uint w = bin * 8 * GROUPS;
    [[unroll]] for (uint g = 0; g < GROUPS; g++) {
        vec4 r = vec4(yr[g]), i = vec4(yi[g]);
        vec4 p = r * r + i * i;
        for (uint c = 0; c < 4; c++) {
            das  += weight[w + g * 4 + c] * p[c];
            func += weight[w + 4 * GROUPS + g * 4 + c] * p[c];
        }
    }
    beam[bins[bin].out_offset + point] = vec2(das, func / float(pc.mics));
}
