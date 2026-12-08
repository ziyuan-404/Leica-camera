/*
 * Shot-LUT application for render.py (render_film_lut), replacing torch grid_sample.
 *
 * The LUT is sampled on a square-root axis: entry (r, g, b) holds the colour pipeline's
 * output for camera RGB ((r/(n-1))^2, (g/(n-1))^2, (b/(n-1))^2). A pixel is looked up at
 * sqrt(clamp(rgb, 0, 1)) * (n-1) with trilinear interpolation, matching grid_sample
 * (bilinear on a 5-D input, align_corners=True, border padding).
 *
 * Freestanding: no libc imports, so the same .so loads under the Debian (glibc) chroot.
 * Python calls it through ctypes on several row ranges at once (ctypes drops the GIL).
 */

typedef unsigned char u8;

static inline float clamp01(float v) { return v < 0.f ? 0.f : (v > 1.f ? 1.f : v); }

/*
 * rgb:   n x 3 float32 input (camera RGB)
 * lut:   size^3 x 3 float32, index ((r * size + g) * size + b) * 3
 * sharp: (size-1)^3 bytes, 1 where a cell's corners differ enough to need the exact path
 * out:   n x 3 float32 output
 * risk:  n bytes, set to sharp[cell] for each pixel (may be NULL)
 */
void lut_apply(const float *rgb, long n, const float *lut, int size, const u8 *sharp,
               float *out, u8 *risk)
{
    const float scale = (float)(size - 1);
    const int last = size - 2, cells = size - 1;
    const long sg = (long)size * 3, sr = (long)size * size * 3;
    for (long i = 0; i < n; i++) {
        const float *p = rgb + i * 3;
        float fr = __builtin_sqrtf(clamp01(p[0])) * scale;
        float fg = __builtin_sqrtf(clamp01(p[1])) * scale;
        float fb = __builtin_sqrtf(clamp01(p[2])) * scale;
        int ir = (int)fr, ig = (int)fg, ib = (int)fb;
        if (ir > last) ir = last;
        if (ig > last) ig = last;
        if (ib > last) ib = last;
        float tr = fr - (float)ir, tg = fg - (float)ig, tb = fb - (float)ib;
        const float *c000 = lut + ir * sr + ig * sg + ib * 3;
        const float *c001 = c000 + 3, *c010 = c000 + sg, *c011 = c010 + 3;
        const float *c100 = c000 + sr, *c101 = c100 + 3, *c110 = c100 + sg, *c111 = c110 + 3;
        float *o = out + i * 3;
        for (int k = 0; k < 3; k++) {
            float x00 = c000[k] + (c001[k] - c000[k]) * tb;
            float x01 = c010[k] + (c011[k] - c010[k]) * tb;
            float x10 = c100[k] + (c101[k] - c100[k]) * tb;
            float x11 = c110[k] + (c111[k] - c110[k]) * tb;
            float y0 = x00 + (x01 - x00) * tg;
            float y1 = x10 + (x11 - x10) * tg;
            o[k] = y0 + (y1 - y0) * tr;
        }
        if (risk) risk[i] = sharp[((long)ir * cells + ig) * cells + ib];
    }
}
