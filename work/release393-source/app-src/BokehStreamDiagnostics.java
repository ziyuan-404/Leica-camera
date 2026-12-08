package com.kobbin.leicaflavor;

/** Bounded, read-only summary of a session tag; it never logs image data. */
final class BokehStreamDiagnostics {
    private BokehStreamDiagnostics() {}

    static String summary(Object value) {
        if (value == null) return "absent";
        if (!(value instanceof byte[])) return "non-byte-array";
        byte[] data = (byte[]) value;
        if (data.length < 4) return "bytes=" + data.length + " header=short";
        int header = (data[0] & 255) | ((data[1] & 255) << 8)
                | ((data[2] & 255) << 16) | ((data[3] & 255) << 24);
        return "bytes=" + data.length + " header=0x" + Integer.toHexString(header);
    }

    static byte[] snapshot(Object value) {
        if (!(value instanceof byte[]) || ((byte[]) value).length > 4096) return null;
        return ((byte[]) value).clone();
    }

    static String comparison(Object source, Object actual) {
        if (!(source instanceof byte[]) || !(actual instanceof byte[])) return "unavailable";
        if (((byte[]) source).length > 4096 || ((byte[]) actual).length > 4096) return "oversize";
        return java.util.Arrays.equals((byte[]) source, (byte[]) actual) ? "equal" : "different";
    }
}
