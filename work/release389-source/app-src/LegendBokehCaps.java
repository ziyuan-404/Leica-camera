package com.kobbin.leicaflavor;

import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** Strict parser for the 18P Legend portrait bokeh capability block. */
final class LegendBokehCaps {
    private static final int MAX_RAW_LENGTH = 1024 * 1024;
    private static final int MAX_COUNT = 64;
    private static final int MAX_CAPACITY = 64;

    private LegendBokehCaps() {}

    static List<Entry> parse(byte[] raw) throws IllegalArgumentException {
        if (raw == null || raw.length < 8 || raw.length > MAX_RAW_LENGTH) {
            throw invalid("invalid buffer length");
        }
        ByteBuffer input = ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN);
        int version = readInt(input);
        int count = readInt(input);
        if (version <= 0 || count < 1 || count > MAX_COUNT) {
            throw invalid("invalid version or entry count");
        }

        int[] focalMm = new int[count];
        for (int i = 0; i < count; i++) {
            focalMm[i] = readInt(input);
            if (focalMm[i] <= 0) throw invalid("invalid focal length");
        }

        int styleCapacity = readInt(input);
        checkCapacity(styleCapacity);
        requireAvailable(input, checkedAdd(4L,
                checkedMultiply(checkedMultiply(count, styleCapacity), 4L)));
        int[][] rawStyles = new int[count][styleCapacity];
        int[][] styles = new int[count][];
        for (int i = 0; i < count; i++) {
            ArrayList<Integer> supported = new ArrayList<>();
            for (int j = 0; j < styleCapacity; j++) {
                int style = readInt(input);
                rawStyles[i][j] = style;
                if (isKnownStyle(style)) {
                    if (supported.contains(style)) throw invalid("duplicate style");
                    supported.add(style);
                }
            }
            styles[i] = toIntArray(supported);
        }

        int apertureCapacity = readInt(input);
        checkCapacity(apertureCapacity);
        long remaining = checkedAdd(
                checkedMultiply(checkedMultiply(count, apertureCapacity), 4L),
                checkedAdd(
                        checkedMultiply(checkedMultiply(count, styleCapacity), 4L),
                        checkedMultiply(count, 12L)));
        if (remaining != input.remaining()) throw invalid("truncated or trailing bytes");

        float[][] apertures = new float[count][];
        for (int i = 0; i < count; i++) {
            ArrayList<Float> supported = new ArrayList<>();
            for (int j = 0; j < apertureCapacity; j++) {
                float aperture = readFloat(input);
                if (!isFinite(aperture)) throw invalid("non-finite aperture");
                if (aperture == 0.0f || aperture == -1.0f) continue;
                if (aperture < 0.0f || aperture > 128.0f) {
                    throw invalid("invalid aperture");
                }
                if (!supported.contains(aperture)) supported.add(aperture);
            }
            apertures[i] = toFloatArray(supported);
        }

        @SuppressWarnings("unchecked")
        Map<Integer, Float>[] defaults = new Map[count];
        for (int i = 0; i < count; i++) {
            LinkedHashMap<Integer, Float> entryDefaults = new LinkedHashMap<>();
            for (int j = 0; j < styleCapacity; j++) {
                float value = readFloat(input);
                if (!isFinite(value)) throw invalid("non-finite default aperture");
                if (value == 0.0f || value == -1.0f) continue;
                if (value < 0.0f || !contains(apertures[i], value)) {
                    throw invalid("default aperture is not in the aperture list");
                }
                int style = rawStyles[i][j];
                if (isKnownStyle(style)) entryDefaults.put(style, value);
            }
            defaults[i] = entryDefaults;
        }

        boolean[] zoomSupported = new boolean[count];
        for (int i = 0; i < count; i++) zoomSupported[i] = readInt(input) != 0;
        float[] zoomStart = new float[count];
        for (int i = 0; i < count; i++) {
            zoomStart[i] = readFloat(input);
            if (!isFinite(zoomStart[i]) || zoomStart[i] <= 0.0f) {
                throw invalid("invalid zoom start");
            }
        }
        float[] zoomEnd = new float[count];
        for (int i = 0; i < count; i++) {
            zoomEnd[i] = readFloat(input);
            if (!isFinite(zoomEnd[i]) || zoomEnd[i] <= 0.0f || zoomEnd[i] < zoomStart[i]) {
                throw invalid("invalid zoom end");
            }
        }
        if (input.hasRemaining()) throw invalid("trailing bytes");

        ArrayList<Entry> entries = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            if (styles[i].length == 0) throw invalid("entry has no supported styles");
            entries.add(new Entry(focalMm[i], zoomStart[i], zoomEnd[i], styles[i],
                    apertures[i], defaults[i], zoomSupported[i]));
        }
        return Collections.unmodifiableList(entries);
    }

    static String focalLabel(float mm) {
        if (!isFinite(mm) || mm <= 0.0f) throw invalid("invalid focal length label");
        String number = new BigDecimal(Float.toString(mm)).stripTrailingZeros().toPlainString();
        return String.format(Locale.ROOT, "%smm", number);
    }

    private static int readInt(ByteBuffer input) {
        requireAvailable(input, 4L);
        return input.getInt();
    }

    private static float readFloat(ByteBuffer input) {
        requireAvailable(input, 4L);
        return input.getFloat();
    }

    private static void requireAvailable(ByteBuffer input, long required) {
        if (required < 0L || required > input.remaining()) throw invalid("truncated buffer");
    }

    private static long checkedMultiply(long left, long right) {
        try {
            return Math.multiplyExact(left, right);
        } catch (ArithmeticException e) {
            throw invalid("length overflow");
        }
    }

    private static long checkedAdd(long left, long right) {
        try {
            return Math.addExact(left, right);
        } catch (ArithmeticException e) {
            throw invalid("length overflow");
        }
    }

    private static void checkCapacity(int capacity) {
        if (capacity < 1 || capacity > MAX_CAPACITY) throw invalid("invalid capacity");
    }

    private static boolean isKnownStyle(int style) {
        return style == 1 || style == 2 || style == 3;
    }

    private static boolean isFinite(float value) {
        return !Float.isNaN(value) && !Float.isInfinite(value);
    }

    private static boolean contains(float[] values, float target) {
        for (float value : values) if (value == target) return true;
        return false;
    }

    private static int[] toIntArray(List<Integer> values) {
        int[] result = new int[values.size()];
        for (int i = 0; i < result.length; i++) result[i] = values.get(i);
        return result;
    }

    private static float[] toFloatArray(List<Float> values) {
        float[] result = new float[values.size()];
        for (int i = 0; i < result.length; i++) result[i] = values.get(i);
        return result;
    }

    private static IllegalArgumentException invalid(String message) {
        return new IllegalArgumentException(message);
    }

    static final class Entry {
        final float focalMm;
        final float zoomStart;
        final float zoomEnd;
        final int[] styles;
        final float[] apertures;
        final Map<Integer, Float> defaults;
        final boolean zoomSupported;

        Entry(float focalMm, float zoomStart, float zoomEnd, int[] styles, float[] apertures,
                Map<Integer, Float> defaults, boolean zoomSupported) {
            if (!isFinite(focalMm) || focalMm <= 0.0f || !isFinite(zoomStart) || zoomStart <= 0.0f
                    || !isFinite(zoomEnd) || zoomEnd < zoomStart || styles == null
                    || apertures == null || defaults == null) {
                throw invalid("invalid entry");
            }
            this.focalMm = focalMm;
            this.zoomStart = zoomStart;
            this.zoomEnd = zoomEnd;
            this.styles = styles.clone();
            this.apertures = apertures.clone();
            this.defaults = Collections.unmodifiableMap(new LinkedHashMap<>(defaults));
            this.zoomSupported = zoomSupported;
        }

        boolean supports(int style) {
            for (int supported : styles) if (supported == style) return true;
            return false;
        }

        float defaultAperture(int style) {
            Float value = defaults.get(style);
            if (!supports(style) || value == null) throw invalid("style has no default aperture");
            return value;
        }
    }
}
