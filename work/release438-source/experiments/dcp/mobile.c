/* CPU kernels for the camera provider. The caller owns buffer and DMA synchronization. */
#include <stdint.h>
#include <string.h>

#define SIZE 17

static int mix(int a, int b, unsigned t) {
    return (a * (256 - t) + b * t + 128) >> 8;
}

static void lookup(const uint16_t *table, const uint16_t *rgb, uint16_t *out) {
    unsigned r = rgb[0] >> 12, g = rgb[1] >> 12, b = rgb[2] >> 12;
    unsigned fr = (rgb[0] >> 4) & 255, fg = (rgb[1] >> 4) & 255, fb = (rgb[2] >> 4) & 255;
    const uint16_t *p = table + ((r * SIZE + g) * SIZE + b) * 3;
    unsigned row = SIZE * 3, plane = SIZE * row;
    for (unsigned c = 0; c < 3; c++, p++) {
        int front = mix(mix(p[0], p[3], fb), mix(p[row], p[row + 3], fb), fg);
        int back = mix(mix(p[plane], p[plane + 3], fb), mix(p[plane + row], p[plane + row + 3], fb), fg);
        out[c] = (uint16_t)mix(front, back, fr);
    }
}

void dcp_apply(uint8_t *base, unsigned width, unsigned height, unsigned stride, const uint16_t *table) {
    for (unsigned y = 0; y < height; y++) {
        uint16_t *row = (uint16_t *)(base + y * stride);
        for (unsigned x = 0; x < width; x++, row += 3) lookup(table, row, row);
    }
}

static unsigned byte(int v) { return v < 0 ? 0 : v > 255 ? 255 : (unsigned)v; }

static unsigned luma_and_color(const uint16_t *src, const uint16_t *table, int *cb, int *cr) {
    uint16_t rgb[3];
    lookup(table, src, rgb);
    int r = (rgb[0] + 128) / 257, g = (rgb[1] + 128) / 257, b = (rgb[2] + 128) / 257;
    *cb += -43 * r - 85 * g + 128 * b;
    *cr += 128 * r - 107 * g - 21 * b;
    return byte((77 * r + 150 * g + 29 * b + 128) / 256);
}

/* Prepare full-range BT.601 luma and separate CbCr, later copied in the destination's order. */
void anycam_render(const uint8_t *src, unsigned width, unsigned height, unsigned stride,
                   const uint16_t *table, uint8_t *y, uint8_t *uv) {
    for (unsigned j = 0; j < height; j += 2) {
        const uint16_t *top = (const uint16_t *)(src + j * stride);
        const uint16_t *bottom = (const uint16_t *)(src + (j + 1) * stride);
        for (unsigned x = 0; x < width; x += 2) {
            int cb = 0, cr = 0;
            y[x] = luma_and_color(top + 3 * x, table, &cb, &cr);
            y[x + 1] = luma_and_color(top + 3 * (x + 1), table, &cb, &cr);
            y[width + x] = luma_and_color(bottom + 3 * x, table, &cb, &cr);
            y[width + x + 1] = luma_and_color(bottom + 3 * (x + 1), table, &cb, &cr);
            uv[x] = byte((cb + 131584) / 1024);
            uv[x + 1] = byte((cr + 131584) / 1024);
        }
        y += 2 * width;
        uv += width;
    }
}

void copy_yuv(const uint8_t *y, const uint8_t *uv, uint8_t *dy, uint8_t *duv,
              unsigned width, unsigned height, unsigned stride, int vu) {
    for (unsigned j = 0; j < height; j++, y += width, dy += stride) memcpy(dy, y, width);
    for (unsigned j = 0; j < height / 2; j++, uv += width, duv += stride) {
        if (!vu) memcpy(duv, uv, width);
        else for (unsigned x = 0; x < width; x += 2) {
            duv[x] = uv[x + 1];
            duv[x + 1] = uv[x];
        }
    }
}
