package com.kobbin.leicaflavor;

import android.content.Context;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;

final class MomentModelTypography {
    private MomentModelTypography() {}

    static Paint paint(Context context, int color) {
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        String apk = context.getPackageName();
        int font = context.getResources().getIdentifier("lg1056_regular", "font", apk);
        if (font == 0 && "com.android.camera".equals(apk)) {
            // The camera APK renames the same LG1056 T5o.otf resource to exq.
            font = context.getResources().getIdentifier("exq", "font", apk);
        }
        paint.setTypeface(font == 0 ? Typeface.create("sans-serif-condensed", Typeface.NORMAL)
                : context.getResources().getFont(font));
        paint.setColor(color);
        return paint;
    }

    static float fontSize(Paint paint, float capHeight) {
        paint.setTextSize(100);
        Rect bounds = new Rect();
        paint.getTextBounds("M", 0, 1, bounds);
        return capHeight * 100f / bounds.height();
    }
}
