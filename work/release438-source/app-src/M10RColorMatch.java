package com.kobbin.leicaflavor;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Measures the green cast introduced by enhancement against the same exposure's JPEG. */
final class M10RColorMatch {
    private static final int BINS = 6;
    private static final double MAX_LOG_GAIN = 0.25;
    private static final double RED_LUMA = 0.229;
    private static final double GREEN_LUMA = 0.692;
    private static final double BLUE_LUMA = 0.079;

    final double[] red;
    final double[] blue;

    private M10RColorMatch(double[] red, double[] blue) {
        this.red = red;
        this.blue = blue;
    }

    static M10RColorMatch estimate(byte[] source, byte[] output, int width, int height) {
        if (!aligned(source, output, width, height)) return null;
        List<List<Double>> redSamples = bins();
        List<List<Double>> blueSamples = bins();
        long tiles = 0;
        int samples = 0;
        for (int y = 2; y < height - 2; y += 2) {
            for (int x = 2; x < width - 2; x += 2) {
                int p = (y * width + x) * 4;
                int r = channel(source, p), g = channel(source, p + 1), b = channel(source, p + 2);
                int outR = channel(output, p), outG = channel(output, p + 1), outB = channel(output, p + 2);
                if (g < 32 || g > 232 || Math.abs(r - g) > 0.12 * g || Math.abs(b - g) > 0.12 * g
                        || Math.min(outR, Math.min(outG, outB)) < 18 || Math.max(outR, Math.max(outG, outB)) > 240) continue;
                double dr = Math.log((r * (double) outG) / (g * (double) outR));
                double db = Math.log((b * (double) outG) / (g * (double) outB));
                if (Math.abs(dr) > 0.43 || Math.abs(db) > 0.43) continue;
                int bin = Math.min(BINS - 1, (int) (luma(outR, outG, outB) * BINS / 256));
                redSamples.get(bin).add(dr);
                blueSamples.get(bin).add(db);
                tiles |= 1L << ((y * 8 / height) * 8 + x * 8 / width);
                samples++;
            }
        }
        if (samples < 450 || Long.bitCount(tiles) < 6) return null;

        double[] red = new double[BINS], blue = new double[BINS];
        boolean[] observed = new boolean[BINS];
        int positive = 0;
        for (int bin = 0; bin < BINS; bin++) {
            if (redSamples.get(bin).size() < 32) continue;
            double r = median(redSamples.get(bin)), b = median(blueSamples.get(bin));
            if (r + b < -0.07) return null;
            if (r + b >= 0.07 && r > -0.06 && b > -0.06) {
                red[bin] = Math.min(MAX_LOG_GAIN, Math.max(0, r));
                blue[bin] = Math.min(MAX_LOG_GAIN, Math.max(0, b));
                positive++;
            }
            observed[bin] = true;
        }
        if (positive < 3) return null;
        for (int bin = 0; bin < BINS; bin++) {
            if (observed[bin]) continue;
            int nearest = -1;
            for (int other = 0; other < BINS; other++) {
                if (observed[other] && (nearest < 0 || Math.abs(other - bin) < Math.abs(nearest - bin))) nearest = other;
            }
            red[bin] = red[nearest];
            blue[bin] = blue[nearest];
        }
        return new M10RColorMatch(red, blue);
    }

    void apply(ByteBuffer pixels, int rowBytes, int width, int height) {
        double[] redGain = new double[256], blueGain = new double[256];
        for (int y = 0; y < 256; y++) {
            double taper = Math.max(0, Math.min(1, (y - 8.0) / 20)) * Math.max(0, Math.min(1, (252.0 - y) / 25));
            redGain[y] = Math.exp(gainAt(red, y) * taper);
            blueGain[y] = Math.exp(gainAt(blue, y) * taper);
        }
        for (int y = 0; y < height; y++) {
            int end = y * rowBytes + width * 4;
            for (int p = y * rowBytes; p < end; p += 4) {
                if ((pixels.get(p + 3) & 255) != 255) continue;
                int r = pixels.get(p) & 255, g = pixels.get(p + 1) & 255, b = pixels.get(p + 2) & 255;
                double light = luma(r, g, b);
                int level = (int) light;
                if (light < 9 || light >= 252 || (redGain[level] == 1 && blueGain[level] == 1)) continue;
                double nextR = r * redGain[level], nextB = b * blueGain[level];
                double scale = light / luma(nextR, g, nextB);
                // Preserve weighted luma even when correction approaches the output gamut boundary.
                double nextRed = nextR * scale, nextGreen = g * scale, nextBlue = nextB * scale;
                double max = Math.max(nextRed, Math.max(nextGreen, nextBlue));
                if (max > 255) {
                    double chroma = (255 - light) / (max - light);
                    nextRed = light + (nextRed - light) * chroma;
                    nextGreen = light + (nextGreen - light) * chroma;
                    nextBlue = light + (nextBlue - light) * chroma;
                }
                pixels.put(p, (byte) Math.round(nextRed));
                pixels.put(p + 1, (byte) Math.round(nextGreen));
                pixels.put(p + 2, (byte) Math.round(nextBlue));
            }
        }
    }

    private static boolean aligned(byte[] a, byte[] b, int width, int height) {
        double cross = 0, energyA = 0, energyB = 0;
        for (int y = 2; y < height - 2; y += 3) {
            for (int x = 2; x < width - 2; x += 3) {
                int p = (y * width + x) * 4, row = width * 4;
                double ax = luma(a, p + 4) - luma(a, p - 4), ay = luma(a, p + row) - luma(a, p - row);
                double bx = luma(b, p + 4) - luma(b, p - 4), by = luma(b, p + row) - luma(b, p - row);
                cross += ax * bx + ay * by;
                energyA += ax * ax + ay * ay;
                energyB += bx * bx + by * by;
            }
        }
        return energyA > 1 && energyB > 1 && cross / Math.sqrt(energyA * energyB) >= 0.70;
    }

    private static List<List<Double>> bins() {
        List<List<Double>> bins = new ArrayList<>(BINS);
        for (int bin = 0; bin < BINS; bin++) bins.add(new ArrayList<>());
        return bins;
    }

    private static double median(List<Double> samples) {
        Collections.sort(samples);
        return samples.get(samples.size() / 2);
    }

    private static double gainAt(double[] values, int luma) {
        double position = Math.max(0, Math.min(BINS - 1, luma * (double) BINS / 256 - 0.5));
        int bin = (int) position;
        return values[bin] + (position - bin) * (values[Math.min(BINS - 1, bin + 1)] - values[bin]);
    }

    private static int channel(byte[] pixels, int offset) {
        return pixels[offset] & 255;
    }

    private static double luma(byte[] pixels, int offset) {
        return luma(channel(pixels, offset), channel(pixels, offset + 1), channel(pixels, offset + 2));
    }

    private static double luma(double r, double g, double b) {
        return r * RED_LUMA + g * GREEN_LUMA + b * BLUE_LUMA;
    }
}
