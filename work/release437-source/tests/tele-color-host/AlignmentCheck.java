package com.kobbin.leicaflavor;

import android.graphics.Bitmap;
import android.graphics.ColorSpace;

final class AlignmentCheck {
    static Bitmap tone(Bitmap source, double gamma) {
        byte[] data = GuardCheck.pixels(source);
        for (int i = 0; i < data.length; i += 4) for (int c = 0; c < 3; c++)
            data[i+c] = (byte)Math.round(255 * Math.pow((data[i+c] & 255) / 255.0, gamma));
        return new Bitmap(source.getWidth(), source.getHeight(), ColorSpace.COMMON_RGB, data);
    }
    static Bitmap shift(Bitmap source, int dx, int dy) {
        byte[] input = GuardCheck.pixels(source);
        int width = source.getWidth(), height = source.getHeight();
        byte[] output = new byte[input.length];
        for (int y=0; y<height; y++) for (int x=0; x<width; x++) {
            int sx=Math.max(0, Math.min(width-1, x+dx)), sy=Math.max(0, Math.min(height-1, y+dy));
            System.arraycopy(input, (sy*width+sx)*4, output, (y*width+x)*4, 4);
        }
        return new Bitmap(width, height, ColorSpace.COMMON_RGB, output);
    }
    static M9NeutralCorrection.Model estimate(Bitmap a, Bitmap b) {
        M9NeutralCorrection.Model model = M9NeutralCorrection.emptyMeasuredModel();
        model.sensorType = 3;
        M9NeutralCorrection.estimateTeleResidual(a,b,a.getHeight(),model);
        return model;
    }
    public static void main(String[] args) {
        Bitmap source=LandscapeCheck.image(1024,768,140);
        M9NeutralCorrection.Model tonal=estimate(source,tone(source,1.2));
        GuardCheck.require(tonal.teleHueBins == 0 && tonal.teleToneOnly, "tone-only gamma incorrectly corrected");
        M9NeutralCorrection.Model displaced=estimate(source,shift(LandscapeCheck.image(1024,768,115),12,0));
        GuardCheck.require(displaced.teleHueBins == 0, "shifted image incorrectly corrected; origin=" + displaced.teleAlignment + " bestShift=" + displaced.teleShiftX + "," + displaced.teleShiftY);
        System.out.println("PASS tone-only and shifted-scene guards");
    }
}
