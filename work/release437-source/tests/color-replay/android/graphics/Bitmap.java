package android.graphics;

import java.nio.ByteBuffer;

public final class Bitmap {
    public enum Config { ARGB_8888 }

    private final int width;
    private final int height;
    private final ColorSpace space;
    final byte[] rgba;

    public Bitmap(int width, int height, ColorSpace space, byte[] rgba) {
        if (width <= 0 || height <= 0 || rgba.length != Math.multiplyExact(Math.multiplyExact(width, height), 4)) {
            throw new IllegalArgumentException("RGBA size");
        }
        this.width = width;
        this.height = height;
        this.space = space;
        this.rgba = rgba;
    }

    public static Bitmap createBitmap(int width, int height, Config config, boolean alpha, ColorSpace space) {
        return new Bitmap(width, height, space, new byte[Math.multiplyExact(Math.multiplyExact(width, height), 4)]);
    }

    public int getWidth() { return width; }
    public int getHeight() { return height; }
    public int getByteCount() { return rgba.length; }
    public int getRowBytes() { return width * 4; }
    public ColorSpace getColorSpace() { return space; }
    public Config getConfig() { return Config.ARGB_8888; }
    public boolean isMutable() { return true; }
    public void recycle() {}
    public void copyPixelsToBuffer(ByteBuffer buffer) { buffer.put(rgba); }
    public void copyPixelsFromBuffer(ByteBuffer buffer) { buffer.get(rgba); }
}
