package com.kobbin.leicaflavor;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.ColorSpace;
import android.graphics.Paint;
import android.graphics.Rect;
import java.lang.reflect.InvocationTargetException;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class Replay {
    public static void main(String[] args) throws Exception {
        checkGraphics();
        if (args.length == 1 && "synthetic".equals(args[0])) {
            checkMeasured();
            return;
        }
        byte[] sourcePixels = Files.readAllBytes(Path.of(args[0]));
        byte[] resultPixels = Files.readAllBytes(Path.of(args[3]));
        Bitmap source = new Bitmap(Integer.parseInt(args[1]), Integer.parseInt(args[2]), ColorSpace.COMMON_RGB, sourcePixels);
        Bitmap result = new Bitmap(Integer.parseInt(args[4]), Integer.parseInt(args[5]), ColorSpace.COMMON_RGB, resultPixels);
        int aligned = Math.round((source.getWidth() * result.getHeight()) / (float) result.getWidth());
        int sensor = Integer.parseInt(args[6]);
        String mode = args[7];
        try {
            M9NeutralCorrection.Model model;
            if ("measured".equals(mode)) {
                model = measured(source, result, aligned);
            } else if ("legacy".equals(mode)) {
                try {
                    model = M9NeutralCorrection.estimate(source, result, aligned, result.getHeight());
                } catch (IllegalArgumentException unavailable) {
                    if (sensor != 3 || !("insufficient neutral reference".equals(unavailable.getMessage())
                            || "insufficient tone coverage".equals(unavailable.getMessage()))) throw unavailable;
                    model = M9NeutralCorrection.emptyMeasuredModel();
                }
            } else throw new IllegalArgumentException("Replay mode");
            model.sensorType = sensor;
            if (sensor == 3) M9NeutralCorrection.estimateTeleResidual(source, result, aligned, model);
            System.out.println(model.summary() + " teleHueBins=" + model.teleHueBins + " alignment=" + model.teleAlignment + " shift=" + model.teleShiftX + "," + model.teleShiftY + " tone=" + model.teleToneOnly);
            if (model.activeBins > 0 || model.teleHueBins > 0 || ("legacy".equals(mode) && (sensor == 2 || sensor == 3))) {
                M9NeutralCorrection.apply(result, result.getHeight(), model, 1.0);
                System.out.println("applied=true correctedPixels=" + model.correctedPixels + " teleCorrected=" + model.teleCorrectedPixels);
            } else {
                System.out.println("applied=false correctedPixels=0");
            }
        } catch (InvocationTargetException error) {
            if (!(error.getCause() instanceof IllegalArgumentException)) throw error;
            System.out.println("applied=false reason=" + error.getCause().getMessage());
        } catch (IllegalArgumentException error) {
            System.out.println("applied=false reason=" + error.getMessage());
        }
        Files.write(Path.of(args[8]), resultPixels);
    }

    private static M9NeutralCorrection.Model measured(Bitmap source, Bitmap result, int height) throws Exception {
        return (M9NeutralCorrection.Model) M9NeutralCorrection.class
                .getDeclaredMethod("estimateMeasured", Bitmap.class, Bitmap.class, int.class, int.class)
                .invoke(null, source, result, height, result.getHeight());
    }

    private static void checkMeasured() throws Exception {
        int size = 240;
        for (String style : new String[]{"red", "blue", "none", "opposing-spatial"}) {
            byte[] source = new byte[size * size * 4];
            byte[] result = new byte[source.length];
            for (int y = 0; y < size; y++) {
                int gray = new int[]{35, 64, 104, 145, 174, 214}[y / 40];
                for (int x = 0; x < size; x++) {
                    int i = 4 * (size * y + x);
                    source[i] = source[i + 1] = source[i + 2] = (byte) gray;
                    source[i + 3] = result[i + 3] = (byte) 255;
                    result[i] = (byte) Math.min(255, Math.round(gray * ("red".equals(style) ? 1.18f
                            : "opposing-spatial".equals(style) ? (x < size / 2 ? 1.18f : 0.85f) : 1f)));
                    result[i + 1] = (byte) gray;
                    result[i + 2] = (byte) Math.round(gray * ("blue".equals(style) ? 0.78f : 1f));
                }
            }
            Bitmap reference = new Bitmap(size, size, ColorSpace.COMMON_RGB, source);
            Bitmap output = new Bitmap(size, size, ColorSpace.COMMON_RGB, result);
            M9NeutralCorrection.Model model = measured(reference, output, size);
            if ("red".equals(style)) {
                if (model.activeBins < 3 || !(model.red[2] < -.10) || model.blue[2] != 0) throw new AssertionError(style);
            } else if ("blue".equals(style)) {
                if (model.activeBins < 3 || model.red[2] != 0 || !(model.blue[2] > .15)) throw new AssertionError(style);
            } else if (model.activeBins != 0) throw new AssertionError(style);

            if (model.activeBins != 0) {
                M9NeutralCorrection.apply(output, size, model, 1.0);
                int i = 4 * (size * 100 + 100);
                if (Math.abs((result[i] & 255) / (double) (result[i + 1] & 255) - 1) > .02
                        || Math.abs((result[i + 2] & 255) / (double) (result[i + 1] & 255) - 1) > .02) {
                    throw new AssertionError("Correction did not restore neutral channels: " + style);
                }
            }
            System.out.println("PASS " + style + " " + model.summary());
        }
    }

    private static void checkGraphics() {
        byte[] rgba = {10, 30, 50, (byte) 255, 30, 50, 70, (byte) 255};
        Bitmap input = new Bitmap(2, 1, ColorSpace.COMMON_RGB, rgba);
        Bitmap sampled = Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888, false, ColorSpace.COMMON_RGB);
        new Canvas(sampled).drawBitmap(input, new Rect(0, 0, 2, 1), new Rect(0, 0, 1, 1), new Paint(2));
        byte[] actual = new byte[4];
        sampled.copyPixelsToBuffer(ByteBuffer.wrap(actual));
        if (!Arrays.equals(actual, new byte[]{20, 40, 60, (byte) 255})) throw new AssertionError("RGBA sampling");
    }
}
