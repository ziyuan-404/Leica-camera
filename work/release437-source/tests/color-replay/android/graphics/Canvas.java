package android.graphics;

public final class Canvas {
    private final Bitmap target;

    public Canvas(Bitmap target) {
        this.target = target;
    }

    public void drawBitmap(Bitmap source, Rect src, Rect dst, Paint paint) {
        if (src.left < 0 || src.top < 0 || src.right > source.getWidth() || src.bottom > source.getHeight()
                || src.left >= src.right || src.top >= src.bottom
                || dst.left != 0 || dst.top != 0 || dst.right != target.getWidth() || dst.bottom != target.getHeight()
                || !source.getColorSpace().equals(target.getColorSpace()) || paint.flags != 2) {
            throw new IllegalArgumentException("Unsupported replay draw");
        }
        for (int y = 0; y < dst.bottom; y++) {
            double sy = clamp(src.top + (y + 0.5) * (src.bottom - src.top) / dst.bottom - 0.5, src.top, src.bottom - 1);
            int row0 = (int) sy;
            int row1 = Math.min(row0 + 1, src.bottom - 1);
            double dy = sy - row0;
            for (int x = 0; x < dst.right; x++) {
                double sx = clamp(src.left + (x + 0.5) * (src.right - src.left) / dst.right - 0.5, src.left, src.right - 1);
                int col0 = (int) sx;
                int col1 = Math.min(col0 + 1, src.right - 1);
                double dx = sx - col0;
                int dstOffset = 4 * (y * dst.right + x);
                int srcWidth = source.getWidth();
                for (int channel = 0; channel < 4; channel++) {
                    int a = source.rgba[4 * (row0 * srcWidth + col0) + channel] & 255;
                    int b = source.rgba[4 * (row0 * srcWidth + col1) + channel] & 255;
                    int c = source.rgba[4 * (row1 * srcWidth + col0) + channel] & 255;
                    int d = source.rgba[4 * (row1 * srcWidth + col1) + channel] & 255;
                    double top = a * (1 - dx) + b * dx;
                    double bottom = c * (1 - dx) + d * dx;
                    target.rgba[dstOffset + channel] = (byte) Math.round(top * (1 - dy) + bottom * dy);
                }
            }
        }
    }

    private static double clamp(double value, int min, int max) {
        return Math.max(min, Math.min(max, value));
    }
}
