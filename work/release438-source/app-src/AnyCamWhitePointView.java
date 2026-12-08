package com.kobbin.leicaflavor;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.GestureDetector;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.animation.DecelerateInterpolator;
import android.view.animation.OvershootInterpolator;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.function.IntConsumer;

/** Target white-point controls hosted by the camera's filter editor. */
final class AnyCamWhitePointView extends LinearLayout {
    interface Listener { void changed(int[] value, boolean save); }

    private static final String[] AXES = {"色温", "色调", "曝光补偿"};
    private static final String[] LOW = {"冷", "品", "暗"};
    private static final String[] HIGH = {"暖", "绿", "亮"};
    static final int[] PROJECTION = {0xffffae70, 0xff70ec9a, 0xff8ca4ff};
    static final int ACCENT = 0xffcf2e25;
    private final int[] value;
    private final Listener listener;
    private final WhiteSlider[] sliders = new WhiteSlider[3];
    private final TextView[] titles = new TextView[3];
    private final Cube cube;
    private float[] animatedPos;
    private ValueAnimator resetAnimator;
    private boolean syncing;
    private int degree;

    AnyCamWhitePointView(Context context, int[] initial, Listener listener) {
        super(context);
        this.value = initial.clone();
        this.listener = listener;
        setOrientation(HORIZONTAL);
        setGravity(Gravity.CENTER_VERTICAL);
        setClipChildren(false);
        setClipToPadding(false);
        setPadding(dp(4), dp(6), dp(4), dp(1));
        boolean large = isLargeScreen();
        cube = new Cube(context, large ? 5 : 4);
        addView(cube, new LayoutParams(dp(large ? 142 : 124), -1));
        LinearLayout tools = new LinearLayout(context);
        tools.setOrientation(VERTICAL);
        tools.setClipChildren(false);
        tools.setClipToPadding(false);
        addView(tools, new LayoutParams(0, -1, 1));
        for (int i = 0; i < 3; i++) {
            final int axis = i;
            LinearLayout row = new LinearLayout(context);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setClipChildren(false);
            row.setClipToPadding(false);
            tools.addView(row, new LayoutParams(-1, 0, 1));
            TextView title = label(AXES[i], 11);
            title.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
            row.addView(title, new LayoutParams(dp(46), -1));
            // Centre the axis name on the ruler's tick band (70% of the row), like the stock rows.
            row.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) ->
                    title.setTranslationY((b - t) * (WhiteSlider.TICK_CENTER - .5f)));
            titles[i] = title;
            title.setOnLongClickListener(v -> {
                v.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
                cube.locked = cube.locked == axis ? -1 : axis;
                render();
                return true;
            });
            WhiteSlider slider = new WhiteSlider(context, axis, AXES[i], LOW[i], HIGH[i], next -> {
                if (syncing) return;
                cancelResetAnimation();
                value[axis] = next;
                render();
                listener.changed(value.clone(), false);
            }, this::commit);
            row.addView(slider, new LayoutParams(0, -1, 1));
            sliders[i] = slider;
        }
        render();
    }

    void collectRotateViews(List<View> pending) {
        for (TextView title : titles) if (title != null) pending.add(title);
    }

    void setDegree(int nextDegree, boolean animate) {
        this.degree = nextDegree;
        for (TextView title : titles) {
            if (title != null && !animate) title.setRotation(nextDegree);
        }
        for (WhiteSlider slider : sliders) {
            if (slider != null) slider.setDegree(nextDegree, animate);
        }
    }

    void setValue(int[] next, boolean commit) {
        cancelResetAnimation();
        System.arraycopy(next, 0, value, 0, value.length);
        render();
        if (commit) commit();
    }

    /**
     * Glides the highlight point straight back to the origin, updating the live preview during
     * the motion and saving zeros at the end. (Retracing the drag history made each slider thumb
     * zig-zag back and forth, which looked like the thumbs twitching.)
     */
    void animateResetToOrigin() {
        cancelResetAnimation();
        if (value[0] == 0 && value[1] == 0 && value[2] == 0) {
            render();
            commit();
            return;
        }
        final float[] from = {value[0], value[1], value[2]};
        final int[] lastEmitted = value.clone();
        final boolean[] cancelled = {false};
        ValueAnimator animator = ValueAnimator.ofFloat(0f, 1f);
        animator.setDuration(320);
        animator.setInterpolator(new DecelerateInterpolator(1.6f));
        animator.addUpdateListener(anim -> {
            float keep = 1f - (float) anim.getAnimatedValue();
            animatedPos = new float[]{from[0] * keep, from[1] * keep, from[2] * keep};
            syncing = true;
            for (int i = 0; i < 3; i++) {
                value[i] = snapWhiteStep(Math.round(animatedPos[i]));
                sliders[i].showContinuous(animatedPos[i], value[i]);
            }
            cube.invalidate();
            syncing = false;
            if (value[0] != lastEmitted[0] || value[1] != lastEmitted[1] || value[2] != lastEmitted[2]) {
                System.arraycopy(value, 0, lastEmitted, 0, 3);
                listener.changed(value.clone(), false);
            }
        });
        animator.addListener(new AnimatorListenerAdapter() {
            @Override public void onAnimationCancel(Animator animation) {
                cancelled[0] = true;
            }

            @Override public void onAnimationEnd(Animator animation) {
                if (resetAnimator == animation) resetAnimator = null;
                animatedPos = null;
                if (cancelled[0]) return;
                value[0] = 0;
                value[1] = 0;
                value[2] = 0;
                for (WhiteSlider slider : sliders) slider.settle(0);
                render();
                commit();
            }
        });
        resetAnimator = animator;
        animator.start();
    }

    private void cancelResetAnimation() {
        ValueAnimator running = resetAnimator;
        if (running != null) {
            resetAnimator = null;
            running.cancel();
        }
        animatedPos = null;
    }

    private static int snapWhiteStep(int raw) {
        int step = AnyCamMomentSettings.WHITE_STEP;
        int snapped = Math.round(raw / (float) step) * step;
        return Math.max(-100, Math.min(100, snapped));
    }

    @Override protected void onDetachedFromWindow() {
        cancelResetAnimation();
        super.onDetachedFromWindow();
    }

    private void commit() { listener.changed(value.clone(), true); }

    private void render() {
        syncing = true;
        for (int i = 0; i < 3; i++) {
            sliders[i].show(value[i]);
            titles[i].setTextColor(cube.locked == i ? PROJECTION[i] : Color.WHITE);
        }
        cube.invalidate();
        syncing = false;
    }

    private TextView label(String name, int size) {
        TextView text = new TextView(getContext());
        text.setText(name);
        text.setTextSize(size);
        text.setTextColor(Color.WHITE);
        text.setGravity(Gravity.CENTER);
        text.setSingleLine(true);
        text.setIncludeFontPadding(false);
        return text;
    }

    /** The camera's Leica UI theme (K9.a) draws ruler values with font/exr. */
    static Typeface leicaTypeface(Context context) {
        try {
            int id = context.getResources().getIdentifier("exr", "font", context.getPackageName());
            if (id != 0) {
                Typeface font = context.getResources().getFont(id);
                if (font != null) return font;
            }
        } catch (RuntimeException ignored) { }
        return Typeface.create("sans-serif-medium", Typeface.NORMAL);
    }

    private int dp(float value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private float dpf(float value) { return value * getResources().getDisplayMetrics().density; }

    /**
     * Fixed-track white scale slider with a moving red thumb and a floating value label
     * that tracks the thumb and smoothly rolls/cross-fades changing digits.
     */
    private final class WhiteSlider extends View {
        private static final int MIN = -100;
        private static final int MAX = 100;
        static final float TICK_TOP = .50f;
        static final float TICK_BOTTOM = .90f;
        static final float TICK_CENTER = (TICK_TOP + TICK_BOTTOM) / 2f;
        private final boolean exposureAxis;
        private final String lowLabel;
        private final String highLabel;
        private final IntConsumer changed;
        private final Runnable saved;
        private final Paint trackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint thumbPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint endPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint valuePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Rect textBounds = new Rect();
        private int currentValue;
        private float thumbValue;
        private float thumbScale = 1f;
        private boolean dragging;
        private String currentText;
        private String prevText;
        private float digitProgress = 1f;
        private int rollDirection = 1;
        private float labelRotation;
        private ValueAnimator digitAnimator;
        private ValueAnimator thumbScaleAnimator;
        private ValueAnimator thumbPosAnimator;
        private ValueAnimator rotateAnimator;

        WhiteSlider(Context context, int axis, String title, String low, String high, IntConsumer changed, Runnable saved) {
            super(context);
            this.exposureAxis = axis == 2;
            this.lowLabel = low;
            this.highLabel = high;
            this.changed = changed;
            this.saved = saved;
            this.currentText = formatValue(0);
            this.prevText = this.currentText;
            setContentDescription(title + "，" + low + "到" + high);
            setClickable(true);
            float sp = getResources().getDisplayMetrics().scaledDensity;
            trackPaint.setStrokeCap(Paint.Cap.ROUND);
            endPaint.setColor(0xB3FFFFFF);
            endPaint.setTextSize(10.5f * sp);
            endPaint.setTextAlign(Paint.Align.CENTER);
            valuePaint.setColor(Color.WHITE);
            valuePaint.setTextSize(15f * sp);
            valuePaint.setTypeface(leicaTypeface(context));
            valuePaint.setFontFeatureSettings("tnum");
            valuePaint.setShadowLayer(dpf(2f), 0f, dpf(0.8f), 0x99000000);
        }

        /** Jump to a value with no thumb or digit animation (end of the reset glide). */
        void settle(int next) {
            if (thumbPosAnimator != null) thumbPosAnimator.cancel();
            if (digitAnimator != null) digitAnimator.cancel();
            currentValue = clampStep(next);
            thumbValue = currentValue;
            currentText = formatValue(currentValue);
            prevText = currentText;
            digitProgress = 1f;
            invalidate();
        }

        void showContinuous(float rawPos, int snappedVal) {
            if (thumbPosAnimator != null) thumbPosAnimator.cancel();
            int clamped = clampStep(snappedVal);
            int previous = currentValue;
            currentValue = clamped;
            thumbValue = Math.max(MIN, Math.min(MAX, rawPos));
            if (previous != clamped) {
                animateDigits(previous, clamped);
            }
            invalidate();
        }

        void show(int next) {
            int clamped = clampStep(next);
            if (getWidth() == 0) {
                currentValue = clamped;
                thumbValue = clamped;
                currentText = formatValue(clamped);
                prevText = currentText;
                digitProgress = 1f;
                invalidate();
                return;
            }
            if (clamped == currentValue && !dragging) {
                animateThumbTo(clamped);
                invalidate();
                return;
            }
            int previous = currentValue;
            currentValue = clamped;
            if (!dragging) {
                animateThumbTo(clamped);
            } else {
                thumbValue = clamped;
            }
            if (previous != clamped) {
                animateDigits(previous, clamped);
            } else {
                currentText = formatValue(clamped);
                prevText = currentText;
                digitProgress = 1f;
            }
            invalidate();
        }

        void setDegree(int targetDegree, boolean animate) {
            if (rotateAnimator != null) rotateAnimator.cancel();
            float start = labelRotation;
            float delta = ((targetDegree - start) % 360f + 540f) % 360f - 180f;
            float end = start + delta;
            if (!animate || Math.abs(delta) < 0.5f) {
                labelRotation = targetDegree;
                invalidate();
                return;
            }
            rotateAnimator = ValueAnimator.ofFloat(start, end);
            rotateAnimator.setDuration(220);
            rotateAnimator.setInterpolator(new DecelerateInterpolator());
            rotateAnimator.addUpdateListener(anim -> {
                labelRotation = (float) anim.getAnimatedValue();
                invalidate();
            });
            rotateAnimator.start();
        }

        private void animateDigits(int oldVal, int newVal) {
            String nextText = formatValue(newVal);
            if (nextText.equals(currentText)) return;
            prevText = currentText;
            currentText = nextText;
            rollDirection = newVal > oldVal ? 1 : -1;
            if (digitAnimator != null) digitAnimator.cancel();
            digitProgress = 0f;
            digitAnimator = ValueAnimator.ofFloat(0f, 1f);
            digitAnimator.setDuration(115);
            digitAnimator.setInterpolator(new DecelerateInterpolator());
            digitAnimator.addUpdateListener(anim -> {
                digitProgress = (float) anim.getAnimatedValue();
                invalidate();
            });
            digitAnimator.start();
        }

        private void animateThumbScale(float target, boolean rebound) {
            if (thumbScaleAnimator != null) thumbScaleAnimator.cancel();
            thumbScaleAnimator = ValueAnimator.ofFloat(thumbScale, target);
            thumbScaleAnimator.setDuration(rebound ? 190 : 100);
            thumbScaleAnimator.setInterpolator(rebound ? new OvershootInterpolator(1.4f) : new DecelerateInterpolator());
            thumbScaleAnimator.addUpdateListener(anim -> {
                thumbScale = (float) anim.getAnimatedValue();
                invalidate();
            });
            thumbScaleAnimator.start();
        }

        private void animateThumbTo(float target) {
            if (thumbPosAnimator != null) thumbPosAnimator.cancel();
            if (Math.abs(target - thumbValue) < 0.5f || getWidth() == 0) {
                thumbValue = target;
                return;
            }
            thumbPosAnimator = ValueAnimator.ofFloat(thumbValue, target);
            thumbPosAnimator.setDuration(110);
            thumbPosAnimator.setInterpolator(new DecelerateInterpolator());
            thumbPosAnimator.addUpdateListener(anim -> {
                thumbValue = (float) anim.getAnimatedValue();
                invalidate();
            });
            thumbPosAnimator.start();
        }

        private float trackLeft() { return dpf(10f); }
        private float trackRight() { return Math.max(trackLeft() + dpf(24f), getWidth() - dpf(16f)); }
        private float trackY() { return getHeight() * 0.68f; }

        private float valueToX(float v) {
            float left = trackLeft(), right = trackRight();
            float fraction = (v - MIN) / (float) (MAX - MIN);
            return left + Math.max(0f, Math.min(1f, fraction)) * (right - left);
        }

        private int xToValue(float x) {
            float left = trackLeft(), right = trackRight();
            float fraction = Math.max(0f, Math.min(1f, (x - left) / Math.max(1f, right - left)));
            float raw = MIN + fraction * (MAX - MIN);
            return clampStep(Math.round(raw));
        }

        private int clampStep(int raw) {
            int step = AnyCamMomentSettings.WHITE_STEP;
            int snapped = Math.round(raw / (float) step) * step;
            return Math.max(MIN, Math.min(MAX, snapped));
        }

        private String formatValue(int v) {
            if (exposureAxis) {
                if (v == 0) return "0.0 EV";
                return String.format(Locale.ROOT, "%+.1f EV", v * 2f / 100f);
            }
            if (v == 0) return "0";
            return String.format(Locale.ROOT, "%+.2f", v / 100f);
        }

        @Override public boolean onTouchEvent(MotionEvent event) {
            float x = event.getX();
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN -> {
                    cancelResetAnimation();
                    if (thumbPosAnimator != null) thumbPosAnimator.cancel();
                    dragging = true;
                    getParent().requestDisallowInterceptTouchEvent(true);
                    animateThumbScale(1.22f, false);
                    applyTouchX(x);
                    return true;
                }
                case MotionEvent.ACTION_MOVE -> {
                    if (dragging) applyTouchX(x);
                    return true;
                }
                case MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    if (dragging) {
                        applyTouchX(x);
                        dragging = false;
                        animateThumbTo(currentValue);
                        animateThumbScale(1f, true);
                        getParent().requestDisallowInterceptTouchEvent(false);
                        saved.run();
                    }
                    return true;
                }
                default -> { return super.onTouchEvent(event); }
            }
        }

        private void applyTouchX(float x) {
            int next = xToValue(x);
            float left = trackLeft(), right = trackRight();
            float clampedFraction = Math.max(0f, Math.min(1f, (x - left) / Math.max(1f, right - left)));
            // Follow finger smoothly on the track, magnetically landing cleanly on the step when released.
            thumbValue = dragging ? (MIN + clampedFraction * (MAX - MIN)) : next;
            if (next != currentValue) {
                int old = currentValue;
                currentValue = next;
                animateDigits(old, next);
                performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
                changed.accept(next);
            } else {
                invalidate();
            }
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            if (getWidth() <= 0 || getHeight() <= 0) return;
            float left = trackLeft();
            float right = trackRight();
            float cy = trackY();
            float width = right - left;

            // Stock Leica ruler look (as in the original white-point panel): grey rounded ticks
            // every 10 units with longer majors every 50, end labels above the ends, and a red
            // rounded bar as the indicator. The scale stays fixed; the red bar and its value move.
            float sp = getResources().getDisplayMetrics().scaledDensity;
            float tickTop = getHeight() * TICK_TOP;
            float tickBottom = getHeight() * TICK_BOTTOM;
            float majorH = tickBottom - tickTop;
            float minorH = majorH * 0.45f;
            float mid = (tickTop + tickBottom) * 0.5f;

            trackPaint.setColor(0x8CFFFFFF);
            for (int v = MIN; v <= MAX; v += 10) {
                float tx = valueToX(v);
                boolean major = v % 50 == 0;
                trackPaint.setStrokeWidth(major ? dpf(2.2f) : dpf(1.8f));
                float h = major ? majorH : minorH;
                canvas.drawLine(tx, mid - h / 2f, tx, mid + h / 2f, trackPaint);
            }

            float thumbX = valueToX(thumbValue);
            float barW = dpf(3.6f) * (0.85f + 0.15f * thumbScale);
            float barTop = tickTop - dpf(2f);
            float barBottom = tickBottom + dpf(5f);
            thumbPaint.setColor(ACCENT);
            canvas.drawRoundRect(thumbX - barW / 2f, barTop, thumbX + barW / 2f, barBottom, barW / 2f, barW / 2f, thumbPaint);

            // The value rides above the red bar; the end labels share its baseline row.
            float textWidth = Math.max(valuePaint.measureText(currentText), valuePaint.measureText(prevText));
            float halfW = textWidth * 0.5f;
            float labelX = Math.max(halfW + dpf(2f), Math.min(getWidth() - halfW - dpf(2f), thumbX));
            valuePaint.getTextBounds("0", 0, 1, textBounds);
            float textHalfH = textBounds.height() * 0.5f;
            float labelCenterY = Math.max(textHalfH + dpf(1f), barTop - dpf(5f) - textHalfH);

            // Stock ruler behaviour: an end label fades out as the moving value approaches it, so
            // the two never overlap, and fades back in as the value moves away.
            endPaint.setTextAlign(Paint.Align.CENTER);
            endPaint.setTextSize(13f * sp);
            float labelBaseline = tickTop - dpf(6f);
            float fadeRange = dpf(18f);
            float lowHalf = endPaint.measureText(lowLabel) * .5f;
            float highHalf = endPaint.measureText(highLabel) * .5f;
            float lowGap = (labelX - halfW) - (left + lowHalf);
            float highGap = (right - highHalf) - (labelX + halfW);
            endPaint.setColor(0x80FFFFFF);
            endPaint.setAlpha(Math.round(0x80 * clamp01((lowGap - dpf(2f)) / fadeRange)));
            if (endPaint.getAlpha() > 0) drawRotatedText(canvas, lowLabel, left, labelBaseline, 0f, endPaint);
            endPaint.setColor(0x80FFFFFF);
            endPaint.setAlpha(Math.round(0x80 * clamp01((highGap - dpf(2f)) / fadeRange)));
            if (endPaint.getAlpha() > 0) drawRotatedText(canvas, highLabel, right, labelBaseline, 0f, endPaint);

            drawAnimatedValue(canvas, labelX, labelCenterY, -textBounds.exactCenterY());
        }

        private float clamp01(float v) { return Math.max(0f, Math.min(1f, v)); }

        private void drawRotatedText(Canvas canvas, String text, float cx, float cy, float baselineOffset, Paint paint) {
            if (Math.abs(labelRotation) < 0.5f) {
                canvas.drawText(text, cx, cy + baselineOffset, paint);
                return;
            }
            int savedState = canvas.save();
            canvas.rotate(labelRotation, cx, cy);
            canvas.drawText(text, cx, cy + baselineOffset, paint);
            canvas.restoreToCount(savedState);
        }

        private void drawAnimatedValue(Canvas canvas, float cx, float cy, float baselineOffset) {
            int savedState = canvas.save();
            if (Math.abs(labelRotation) >= 0.5f) {
                canvas.rotate(labelRotation, cx, cy);
            }
            float band = dpf(8.5f);
            float clipW = Math.max(valuePaint.measureText(currentText), valuePaint.measureText(prevText)) + dpf(6f);
            canvas.clipRect(cx - clipW * 0.5f, cy - band, cx + clipW * 0.5f, cy + band);
            float baselineY = cy + baselineOffset;
            if (digitProgress >= 0.999f || prevText == null || prevText.equals(currentText)) {
                valuePaint.setAlpha(255);
                valuePaint.setTextAlign(Paint.Align.CENTER);
                canvas.drawText(currentText, cx, baselineY, valuePaint);
                canvas.restoreToCount(savedState);
                return;
            }
            float t = digitProgress;
            float slide = dpf(6.5f);
            float outY = baselineY - rollDirection * slide * t;
            float inY = baselineY + rollDirection * slide * (1f - t);
            int outAlpha = Math.max(0, Math.min(255, Math.round(255f * (1f - t))));
            int inAlpha = Math.max(0, Math.min(255, Math.round(255f * t)));

            if (prevText.length() == currentText.length()) {
                valuePaint.setTextAlign(Paint.Align.LEFT);
                float totalW = valuePaint.measureText(currentText);
                float x = cx - totalW * 0.5f;
                for (int i = 0; i < currentText.length(); i++) {
                    char oldCh = prevText.charAt(i);
                    char newCh = currentText.charAt(i);
                    String newStr = String.valueOf(newCh);
                    float adv = valuePaint.measureText(newStr);
                    if (oldCh == newCh) {
                        valuePaint.setAlpha(255);
                        canvas.drawText(newStr, x, baselineY, valuePaint);
                    } else {
                        String oldStr = String.valueOf(oldCh);
                        float oldAdv = valuePaint.measureText(oldStr);
                        valuePaint.setAlpha(outAlpha);
                        canvas.drawText(oldStr, x + (adv - oldAdv) * 0.5f, outY, valuePaint);
                        valuePaint.setAlpha(inAlpha);
                        canvas.drawText(newStr, x, inY, valuePaint);
                    }
                    x += adv;
                }
            } else {
                valuePaint.setTextAlign(Paint.Align.CENTER);
                valuePaint.setAlpha(outAlpha);
                canvas.drawText(prevText, cx, outY, valuePaint);
                valuePaint.setAlpha(inAlpha);
                canvas.drawText(currentText, cx, inY, valuePaint);
            }
            valuePaint.setAlpha(255);
            canvas.restoreToCount(savedState);
        }

        @Override protected void onDetachedFromWindow() {
            super.onDetachedFromWindow();
            if (digitAnimator != null) digitAnimator.cancel();
            if (thumbScaleAnimator != null) thumbScaleAnimator.cancel();
            if (thumbPosAnimator != null) thumbPosAnimator.cancel();
            if (rotateAnimator != null) rotateAnimator.cancel();
        }
    }

    private boolean isLargeScreen() {
        try {
            String device = PhysicalIdentity.nativeGetprop("ro.product.device");
            if ("popsicle".equals(device) || "nezha".equals(device) || "myron".equals(device)) return true;
            if ("pudding".equals(device) || "pandora".equals(device)) return false;
        } catch (Exception ignored) { }
        return getResources().getConfiguration().smallestScreenWidthDp >= 400;
    }

    // Match render.py's colour-temperature (x) and tint (y) gains for chromaticity,
    // and apply exposure compensation (z, +/-2 EV) strictly as brightness (HSV value) only.
    static int tone(float x, float y, float z, int alpha, float boost) {
        double rLin = Math.pow(2.0, (0.55 * x - 0.22 * y) * boost);
        double gLin = Math.pow(2.0, (0.45 * y) * boost);
        double bLin = Math.pow(2.0, (-0.55 * x - 0.22 * y) * boost);
        double peak = Math.max(rLin, Math.max(gLin, bLin));
        int cr = Math.max(0, Math.min(255, Math.round(255f * (float) Math.pow(rLin / peak, 1.0 / 2.2))));
        int cg = Math.max(0, Math.min(255, Math.round(255f * (float) Math.pow(gLin / peak, 1.0 / 2.2))));
        int cb = Math.max(0, Math.min(255, Math.round(255f * (float) Math.pow(bLin / peak, 1.0 / 2.2))));
        float[] hsv = new float[3];
        Color.RGBToHSV(cr, cg, cb, hsv);
        float brightness = (float) (0.62 * Math.pow(2.0, z * 0.68));
        hsv[2] = Math.max(0.22f, Math.min(1.0f, brightness));
        return Color.HSVToColor(Math.max(0, Math.min(255, alpha)), hsv);
    }

    private final class Cube extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final ArrayList<double[]> lattice;
        private final int gridSize;
        private final GestureDetector taps;
        private final double[][] rotation = new double[3][3];
        private int locked = -1;
        private int preset;
        private boolean moving;
        private boolean edge;
        private float lastX, lastY;
        private float markerScale = 1;
        private double[] dragPoint;
        private VelocityTracker tracking;
        private ValueAnimator rotationGlide;
        private ValueAnimator markerBounce;

        Cube(Context context, int gridSize) {
            super(context);
            this.gridSize = gridSize;
            lattice = new ArrayList<>(gridSize * gridSize * gridSize);
            setContentDescription("三维白点。拖动高亮点调节色温、色调、曝光补偿，拖动背景旋转，双击背景切换视角，长按轴名称锁定该轴。");
            setClickable(true);
            for (int x = 0; x < gridSize; x++)
                for (int y = 0; y < gridSize; y++)
                    for (int z = 0; z < gridSize; z++) lattice.add(new double[]{grid(x), grid(y), grid(z)});
            taps = new GestureDetector(context, new GestureDetector.SimpleOnGestureListener() {
                @Override public boolean onDown(MotionEvent e) { return true; }
                @Override public boolean onDoubleTap(MotionEvent e) {
                    cycleView();
                    performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
                    return true;
                }
            });
            viewPreset();
        }

        private double grid(int i) { return 2. * i / (gridSize - 1) - 1; }

        private void cycleView() {
            if (rotationGlide != null) rotationGlide.cancel();
            preset = (preset + 1) % 4;
            viewPreset();
            invalidate();
        }

        private void viewPreset() {
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 3; j++) rotation[i][j] = i == j ? 1 : 0;
            switch (preset) {
                case 0 -> { rotate(0, 2, -.56); rotate(1, 2, .46); }
                case 2 -> rotate(0, 2, Math.PI / 2);
                case 3 -> rotate(1, 2, Math.PI / 2);
                default -> { }
            }
        }

        private void rotate(int a, int b, double angle) {
            double sin = Math.sin(angle), cos = Math.cos(angle);
            for (int i = 0; i < 3; i++) {
                double first = rotation[a][i], second = rotation[b][i];
                rotation[a][i] = cos * first - sin * second;
                rotation[b][i] = sin * first + cos * second;
            }
        }

        private double dot(int row, double[] p) {
            return rotation[row][0] * p[0] + rotation[row][1] * p[1] + rotation[row][2] * p[2];
        }
        private float scale() { return Math.min(getWidth(), getHeight()) * .278f; }
        private float x(double[] p) { return getWidth() / 2f + (float) dot(0, p) * scale(); }
        private float y(double[] p) { return getHeight() / 2f - (float) dot(1, p) * scale(); }
        private double[] selected() {
            if (animatedPos != null) {
                return new double[]{animatedPos[0] / 100., animatedPos[1] / 100., animatedPos[2] / 100.};
            }
            return new double[]{value[0] / 100., value[1] / 100., value[2] / 100.};
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            double slice = locked < 0 ? 99 : grid(Math.round((value[locked] + 100) * (gridSize - 1) / 200f));
            double[] p = selected();
            double markerDepth = dot(2, p);
            drawEdges(canvas, p, markerDepth, false);
            lattice.sort(Comparator.comparingDouble(point -> dot(2, point)));
            for (double[] point : lattice) if (dot(2, point) <= markerDepth) drawDot(canvas, point, slice, 1);
            paint.setStrokeWidth(dp(1));
            for (int axis = 0; axis < 3; axis++) {
                paint.setColor(PROJECTION[axis]);
                paint.setAlpha(moving || locked >= 0 ? 220 : 112);
                double[] base = p.clone();
                base[axis] = -1;
                canvas.drawLine(x(p), y(p), x(base), y(base), paint);
                canvas.drawCircle(x(base), y(base), dp(2), paint);
            }
            paint.setColor(0xe41b1515);
            canvas.drawCircle(x(p), y(p), dp(8.5f) * markerScale, paint);
            paint.setColor(ACCENT);
            canvas.drawCircle(x(p), y(p), dp(7) * markerScale, paint);
            paint.setColor(Color.WHITE);
            canvas.drawCircle(x(p), y(p), dp(3) * markerScale, paint);
            for (double[] point : lattice) {
                if (dot(2, point) <= markerDepth) continue;
                double distance = Math.hypot(x(point) - x(p), y(point) - y(p));
                drawDot(canvas, point, slice, distance < dp(9) * markerScale ? .48f : 1);
            }
            drawEdges(canvas, p, markerDepth, true);
        }

        private void drawDot(Canvas canvas, double[] p, double slice, float opacity) {
            boolean onSlice = locked >= 0 && p[locked] == slice;
            float depth = (float) dot(2, p);
            int alpha = onSlice ? 250 : locked >= 0 ? 36 : (int) (147 + depth * 48);
            paint.setColor(tone((float) p[0], (float) p[1], (float) p[2], Math.round(alpha * opacity), 2.5f));
            float radius = onSlice ? 2.1f : 1.55f + depth * .23f;
            canvas.drawCircle(x(p), y(p), radius * getResources().getDisplayMetrics().density, paint);
        }

        private void drawEdges(Canvas canvas, double[] marker, double markerDepth, boolean front) {
            paint.setStrokeWidth(dp(1));
            // One colour for both passes. The pass split only orders edges in front of / behind the
            // marker; with two colours every edge flipped shade as the marker moved past it.
            paint.setColor(0x66989aa0);
            for (double[] p : lattice) {
                int edges = 0;
                for (double v : p) if (Math.abs(v) == 1) edges++;
                if (edges != 3) continue;
                for (int i = 0; i < 3; i++) {
                    if (p[i] != -1) continue;
                    double[] other = p.clone();
                    other[i] = 1;
                    float dx = x(other) - x(p), dy = y(other) - y(p);
                    float length = dx * dx + dy * dy;
                    if (length < 1) continue;
                    float t = ((x(marker) - x(p)) * dx + (y(marker) - y(p)) * dy) / length;
                    t = Math.max(0, Math.min(1, t));
                    double z = dot(2, p) * (1 - t) + dot(2, other) * t;
                    if ((z > markerDepth) != front) continue;
                    canvas.drawLine(x(p), y(p), x(other), y(other), paint);
                }
            }
        }

        @Override public boolean onTouchEvent(MotionEvent event) {
            float px = event.getX(), py = event.getY();
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN -> {
                    if (rotationGlide != null) rotationGlide.cancel();
                    double[] p = selected();
                    moving = Math.hypot(px - x(p), py - y(p)) <= dp(17);
                    edge = false;
                    if (moving) {
                        cancelResetAnimation();
                        dragPoint = new double[]{value[0] / 100., value[1] / 100., value[2] / 100.};
                        animateMarker(1.22f, false);
                    } else {
                        tracking = VelocityTracker.obtain();
                        tracking.addMovement(event);
                        taps.onTouchEvent(event);
                    }
                    getParent().requestDisallowInterceptTouchEvent(true);
                }
                case MotionEvent.ACTION_MOVE -> {
                    if (moving) movePoint(px - lastX, py - lastY);
                    else if (tracking != null) {
                        taps.onTouchEvent(event);
                        tracking.addMovement(event);
                        turn(px - lastX, py - lastY);
                    }
                }
                case MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    if (moving) {
                        commit();
                        dragPoint = null;
                        animateMarker(1, true);
                    } else if (tracking != null) {
                        taps.onTouchEvent(event);
                        if (event.getActionMasked() == MotionEvent.ACTION_UP) {
                            tracking.addMovement(event);
                            tracking.computeCurrentVelocity(1000, dp(950));
                            glide(tracking.getXVelocity(), tracking.getYVelocity());
                        }
                        tracking.recycle();
                        tracking = null;
                    }
                    moving = false;
                    getParent().requestDisallowInterceptTouchEvent(false);
                }
                default -> { }
            }
            lastX = px;
            lastY = py;
            invalidate();
            return true;
        }

        private void turn(float dx, float dy) {
            rotate(0, 2, dx / dp(56));
            rotate(1, 2, dy / dp(56));
        }

        private void glide(float vx, float vy) {
            if (Math.hypot(vx, vy) < dp(90)) return;
            float[] previous = {0};
            rotationGlide = ValueAnimator.ofFloat(0, .075f);
            rotationGlide.setDuration(240);
            rotationGlide.setInterpolator(new DecelerateInterpolator(2));
            rotationGlide.addUpdateListener(animation -> {
                float traveled = (float) animation.getAnimatedValue();
                turn(vx * (traveled - previous[0]), vy * (traveled - previous[0]));
                previous[0] = traveled;
                invalidate();
            });
            rotationGlide.start();
        }

        private void animateMarker(float target, boolean rebound) {
            if (markerBounce != null) markerBounce.cancel();
            markerBounce = ValueAnimator.ofFloat(markerScale, target);
            markerBounce.setDuration(rebound ? 230 : 110);
            markerBounce.setInterpolator(rebound ? new OvershootInterpolator(1.6f) : new DecelerateInterpolator());
            markerBounce.addUpdateListener(animation -> {
                markerScale = (float) animation.getAnimatedValue();
                invalidate();
            });
            markerBounce.start();
        }

        private void movePoint(float dx, float dy) {
            if (scale() == 0 || dragPoint == null) return;
            double sx = dx / scale(), sy = -dy / scale();
            double[] p = dragPoint;
            if (locked < 0) {
                for (int i = 0; i < 3; i++) p[i] += rotation[0][i] * sx + rotation[1][i] * sy;
            } else {
                int a = (locked + 1) % 3, b = (locked + 2) % 3;
                double det = rotation[0][a] * rotation[1][b] - rotation[0][b] * rotation[1][a];
                if (Math.abs(det) < .07) return;
                p[a] += (sx * rotation[1][b] - sy * rotation[0][b]) / det;
                p[b] += (sy * rotation[0][a] - sx * rotation[1][a]) / det;
            }
            boolean bounded = false;
            for (int i = 0; i < 3; i++) {
                bounded |= Math.abs(p[i]) > 1;
                p[i] = Math.max(-1, Math.min(1, p[i]));
                if (i != locked) {
                    int step = AnyCamMomentSettings.WHITE_STEP;
                    value[i] = (int) Math.round(p[i] * 100 / step) * step;
                }
            }
            if (edge != bounded) {
                edge = bounded;
                if (edge) performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
                animateMarker(edge ? 1.46f : 1.22f, true);
            }
            render();
            listener.changed(value.clone(), false);
        }

        @Override protected void onDetachedFromWindow() {
            super.onDetachedFromWindow();
            if (rotationGlide != null) rotationGlide.cancel();
            if (markerBounce != null) markerBounce.cancel();
        }
    }
}
