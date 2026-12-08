package com.kobbin.leicaflavor;

import android.graphics.Bitmap;

final class ShiftSweep {
    public static void main(String[] args) {
        Bitmap source=LandscapeCheck.image(1024,768,140);
        Bitmap tinted=LandscapeCheck.image(1024,768,115);
        for (int shift : new int[]{0,2,4,6,8,10,12,16,20}) {
            M9NeutralCorrection.Model model=AlignmentCheck.estimate(source,AlignmentCheck.shift(tinted,shift,0));
            System.out.println("shift="+shift+" teleBins="+model.teleHueBins+" alignment="+model.teleAlignment+" best="+model.teleShiftX+","+model.teleShiftY);
        }
    }
}
