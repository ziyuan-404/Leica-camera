package com.kobbin.leicaflavor;

import android.graphics.Bitmap;
import android.graphics.ColorSpace;

final class LandscapeCheck {
    static Bitmap image(int width, int height, int green) {
        byte[] data = new byte[width * height * 4];
        for (int y = 0; y < height; y++) for (int x = 0; x < width; x++) {
            int pos = (y * width + x) * 4;
            int light = ((x / 24 + y / 30) % 2 == 0) ? -15 : 15;
            data[pos] = (byte) (180 + light);
            data[pos + 1] = (byte) (green + light);
            data[pos + 2] = (byte) (95 + light);
            data[pos + 3] = (byte) 255;
        }
        return new Bitmap(width, height, ColorSpace.COMMON_RGB, data);
    }
    static void check(int width, int height) {
        M9NeutralCorrection.Model model = M9NeutralCorrection.emptyMeasuredModel();
        model.sensorType = 3;
        M9NeutralCorrection.estimateTeleResidual(image(width, height, 140), image(width, height, 115), height, model);
        GuardCheck.require(model.teleHueBins > 0, "no active residual for " + width + "x" + height);
    }
    public static void main(String[] args) {
        check(768, 1024);
        check(1024, 768);
        System.out.println("PASS portrait and landscape tele residual estimator");
    }
}
