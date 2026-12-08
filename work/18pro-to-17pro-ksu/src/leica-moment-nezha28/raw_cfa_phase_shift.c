#include <stdint.h>
#include <stddef.h>

/* Apply a one-pixel source offset on the requested axes; edges use reflect101. */
static int raw_cfa_phase_shift_axes(uint8_t *p, size_t size, unsigned width,
                                    unsigned height, size_t stride,
                                    unsigned dx, unsigned dy) {
    if (!p || dx > 1 || dy > 1 || width < 4 || width > 16384 || width % 4 ||
        height < 2 || height > 16384 || height % 2) return 0;
    size_t packed = (size_t)(width / 4) * 5;
    if (stride < packed || stride > size || height > size / stride) return 0;

    if (dy) {
        /* Shift rows upward; swapping the last two supplies reflected bottom. */
        for (unsigned y = 0; y < height - 2; y++) {
            uint8_t *dst = p + (size_t)y * stride;
            const uint8_t *src = dst + stride;
            for (size_t i = 0; i < packed; i++) dst[i] = src[i];
        }
        uint8_t *penultimate = p + (size_t)(height - 2) * stride;
        uint8_t *last = penultimate + stride;
        for (size_t i = 0; i < packed; i++) {
            uint8_t sample = penultimate[i];
            penultimate[i] = last[i];
            last[i] = sample;
        }
    }

    if (dx) {
        /* Shift rows left-to-right in MIPI10 groups with one-group lookahead. */
        for (unsigned y = 0; y < height; y++) {
            uint8_t *row = p + (size_t)y * stride;
            for (size_t g = 0; g < packed; g += 5) {
                uint8_t *group = row + g;
                uint8_t p1 = group[1], p2 = group[2], p3 = group[3], low = group[4];
                uint8_t next0, nextLow0;
                if (g + 5 < packed) {
                    next0 = row[g + 5];
                    nextLow0 = (uint8_t)(row[g + 9] & 0x03);
                } else {
                    next0 = p2;
                    nextLow0 = (uint8_t)((low >> 4) & 0x03);
                }
                group[0] = p1;
                group[1] = p2;
                group[2] = p3;
                group[3] = next0;
                group[4] = (uint8_t)(((low >> 2) & 0x3f) | (nextLow0 << 6));
            }
        }
    }
    return 1;
}

/* Preserve the original XY phase-shift export and byte behavior. */
int raw_cfa_phase_shift(uint8_t *p, size_t size, unsigned width,
                        unsigned height, size_t stride) {
    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 1);
}

/* Popsicle ultra-wide saved-output correction: source(x+1,y), reflect101 at right. */
int raw_cfa_phase_shift_x(uint8_t *p, size_t size, unsigned width,
                          unsigned height, size_t stride) {
    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 0);
}
