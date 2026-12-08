package com.kobbin.leicaflavor;

import android.animation.ValueAnimator;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorMatrix;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.LinearInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Comparator;

/**
 * First-use guide for the 3-axis 色调 (white-point) editor, built like the Gallery editor's
 * "滤镜全面升级" guide (raw/desc_guide_animation_filter_new): a bottom card with the title on top,
 * a round grey close button, a rounded photo whose grade follows a small palette card in its
 * bottom-left corner, and a left-aligned description. Here the palette is the 3D white-point cube
 * and the photo is graded live by the cube's point. Four swipeable pages walk through the gestures.
 */
final class AnyCamWhitePointGuideDialog {
    // Bumped so the reworked guide shows once more for everyone.
    static final String PREF_SHOWN = "white_point_guide_shown_v3";

    private static final String[][] PAGES = {
        {"三维调色盘", "拖动立方体里的红点，同时调节色温、色调和曝光补偿，取景画面实时跟随变化"},
        {"旋转视角", "拖动调色盘空白处旋转立方体，从任意方向查看白点所在的位置"},
        {"双击切换视角", "双击调色盘空白处，在三维视角与正视角之间切换，方便单独微调两个轴"},
        {"长按锁定一个轴", "长按右侧的轴名称锁定该轴，拖动时只沿另外两个轴移动，再次长按解锁"},
    };
    private static final long PAGE_MS = 3400L;

    private AnyCamWhitePointGuideDialog() { }

    static void showIfFirstUse(Context context, SharedPreferences prefs) {
        if (context == null || prefs == null || prefs.getBoolean(PREF_SHOWN, false)) return;
        prefs.edit().putBoolean(PREF_SHOWN, true).apply();
        show(context);
    }

    static void show(Context context) {
        if (context == null) return;
        try {
            buildAndShow(context);
        } catch (RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_WHITE_GUIDE_FAILED " + error);
        }
    }

    private static Bitmap photo(Context context) {
        try {
            UltraPickerResources.attach(context);
            Drawable drawable = context.getDrawable(
                    UltraPickerResources.id(context, "white_point_guide_photo", "drawable"));
            if (drawable instanceof BitmapDrawable bitmap) return bitmap.getBitmap();
        } catch (Exception | LinkageError error) {
            LeicaFlavor.log("ANYCAM_WHITE_GUIDE_PHOTO " + error);
        }
        return null;
    }

    private static void buildAndShow(Context context) {
        float density = context.getResources().getDisplayMetrics().density;
        java.util.function.IntUnaryOperator dp = v -> Math.round(v * density);
        android.app.Dialog dialog = new android.app.Dialog(context, android.R.style.Theme_Translucent_NoTitleBar);
        FrameLayout backdrop = new FrameLayout(context);
        backdrop.setBackgroundColor(0x99000000);
        backdrop.setOnClickListener(v -> dialog.dismiss());

        // Card: #242424, measured from the stock guide (12 dp side margin, 24 dp above the bottom).
        FrameLayout card = new FrameLayout(context);
        card.setClickable(true);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setColor(0xFF242424);
        cardBg.setCornerRadius(dp.applyAsInt(32));
        card.setBackground(cardBg);

        LinearLayout column = new LinearLayout(context);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setPadding(dp.applyAsInt(33), 0, dp.applyAsInt(33), dp.applyAsInt(26));
        // Pages slide out to the card's rounded edge, not the inner padding.
        column.setClipToPadding(false);
        column.setClipChildren(false);
        card.setClipToOutline(true);
        card.addView(column, new FrameLayout.LayoutParams(-1, -2));

        TextView title = new TextView(context);
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        title.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        title.setGravity(Gravity.CENTER);
        title.setSingleLine(true);
        title.setIncludeFontPadding(false);
        LinearLayout.LayoutParams titleLp = new LinearLayout.LayoutParams(-1, dp.applyAsInt(64));
        column.addView(title, titleLp);

        int screen = context.getResources().getDisplayMetrics().widthPixels;
        int cardWidth = Math.min(screen - dp.applyAsInt(24), dp.applyAsInt(420));
        int mediaWidth = cardWidth - dp.applyAsInt(66);
        MediaView media = new MediaView(context, photo(context));
        LinearLayout.LayoutParams mediaLp = new LinearLayout.LayoutParams(-1, Math.round(mediaWidth * 486f / 692f));
        column.addView(media, mediaLp);

        TextView desc = new TextView(context);
        desc.setTextColor(0xCCFFFFFF);
        desc.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        desc.setGravity(Gravity.START);
        desc.setIncludeFontPadding(false);
        if (android.os.Build.VERSION.SDK_INT >= 28) desc.setLineHeight(dp.applyAsInt(24));
        desc.setMinLines(2);
        LinearLayout.LayoutParams descLp = new LinearLayout.LayoutParams(-1, -2);
        descLp.topMargin = dp.applyAsInt(18);
        column.addView(desc, descLp);

        LinearLayout dots = new LinearLayout(context);
        dots.setOrientation(LinearLayout.HORIZONTAL);
        dots.setGravity(Gravity.CENTER);
        View[] dotViews = new View[PAGES.length];
        for (int i = 0; i < PAGES.length; i++) {
            View dot = new View(context);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp.applyAsInt(6), dp.applyAsInt(6));
            if (i > 0) lp.setMarginStart(dp.applyAsInt(6));
            final int page = i;
            dot.setOnClickListener(v -> media.seekPage(page));
            dots.addView(dot, lp);
            dotViews[i] = dot;
        }
        LinearLayout.LayoutParams dotsLp = new LinearLayout.LayoutParams(-1, dp.applyAsInt(6));
        dotsLp.topMargin = dp.applyAsInt(22);
        column.addView(dots, dotsLp);

        android.widget.ImageView exit = new android.widget.ImageView(context);
        exit.setImageDrawable(new CloseDrawable(density));
        exit.setContentDescription("关闭");
        exit.setOnClickListener(v -> dialog.dismiss());
        FrameLayout.LayoutParams exitLp = new FrameLayout.LayoutParams(
                dp.applyAsInt(26), dp.applyAsInt(26), Gravity.TOP | Gravity.END);
        exitLp.topMargin = dp.applyAsInt(19);
        exitLp.setMarginEnd(dp.applyAsInt(20));
        card.addView(exit, exitLp);

        FrameLayout.LayoutParams cardLp = new FrameLayout.LayoutParams(cardWidth, -2,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        cardLp.bottomMargin = dp.applyAsInt(24);
        backdrop.addView(card, cardLp);

        int[] shown = {-1};
        java.util.function.IntConsumer showPage = page -> {
            if (page == shown[0]) return;
            boolean first = shown[0] < 0;
            // Forward (including the loop wrap 3 -> 0) slides left, backward slides right.
            boolean forward = first || page == Math.floorMod(shown[0] + 1, PAGES.length);
            shown[0] = page;
            Runnable apply = () -> {
                title.setText(PAGES[page][0]);
                desc.setText(PAGES[page][1]);
                for (int i = 0; i < dotViews.length; i++) {
                    boolean on = i == page;
                    GradientDrawable d = new GradientDrawable();
                    d.setCornerRadius(dp.applyAsInt(3));
                    d.setColor(on ? 0xE6FFFFFF : 0x40FFFFFF);
                    dotViews[i].setBackground(d);
                    setWidth(dotViews[i], dp.applyAsInt(on ? 16 : 6));
                }
            };
            if (first) { apply.run(); return; }
            // Pager-like slide: the old page keeps moving the way it was going (from wherever the
            // finger left it), the new page glides in from the other side. Title, photo and text are
            // staggered a little so the switch reads as one sweep rather than a blink.
            float shift = dp.applyAsInt(44) * (forward ? 1 : -1);
            View[] moving = {title, media, desc};
            for (View v : moving) v.animate().cancel();
            for (int i = 0; i < moving.length; i++) {
                View v = moving[i];
                boolean last = i == moving.length - 1;
                long delay = i * 30L;
                v.animate().translationX(-shift).alpha(0f).setStartDelay(delay).setDuration(140)
                        .setInterpolator(new android.view.animation.PathInterpolator(.4f, 0f, 1f, 1f))
                        .withEndAction(() -> {
                            if (last) apply.run();
                            v.setTranslationX(shift);
                            v.animate().translationX(0f).alpha(1f).setStartDelay(0).setDuration(340)
                                    .setInterpolator(new android.view.animation.PathInterpolator(.2f, 0f, 0f, 1f)).start();
                        }).start();
            }
        };
        media.onPage = showPage;
        showPage.accept(0);

        // Swipe: the page follows the finger (with resistance), then either completes the switch or
        // springs back, like the stock guide pager.
        float[] downX = {0};
        boolean[] dragging = {false};
        View[] pageViews = {title, media, desc};
        card.setOnTouchListener((v, e) -> {
            float dx = e.getX() - downX[0];
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN -> {
                    downX[0] = e.getX();
                    dragging[0] = false;
                }
                case MotionEvent.ACTION_MOVE -> {
                    if (!dragging[0] && Math.abs(dx) > dp.applyAsInt(6)) {
                        dragging[0] = true;
                        for (View p : pageViews) p.animate().cancel();
                    }
                    if (dragging[0]) {
                        float follow = dx * .55f;
                        float fade = 1f - Math.min(.6f, Math.abs(follow) / (cardWidth * .5f));
                        for (View p : pageViews) {
                            p.setTranslationX(follow);
                            p.setAlpha(fade);
                        }
                    }
                }
                case MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    if (dragging[0] && e.getActionMasked() == MotionEvent.ACTION_UP
                            && Math.abs(dx) > dp.applyAsInt(48)) {
                        media.seekPage(Math.floorMod(shown[0] + (dx < 0 ? 1 : -1), PAGES.length));
                    } else if (dragging[0]) {
                        for (View p : pageViews) {
                            p.animate().translationX(0f).alpha(1f).setStartDelay(0).setDuration(260)
                                    .setInterpolator(new android.view.animation.PathInterpolator(.2f, 0f, 0f, 1f)).start();
                        }
                    }
                    dragging[0] = false;
                }
                default -> { }
            }
            return true;
        });

        dialog.setContentView(backdrop);
        dialog.setCancelable(true);
        dialog.setOnDismissListener(d -> media.stopAnimation());
        android.view.Window window = dialog.getWindow();
        if (window != null) {
            window.setLayout(-1, -1);
            if (android.os.Build.VERSION.SDK_INT >= 31) {
                window.addFlags(android.view.WindowManager.LayoutParams.FLAG_BLUR_BEHIND);
                window.getAttributes().setBlurBehindRadius(dp.applyAsInt(30));
            }
        }
        dialog.show();
        card.setTranslationY(dp.applyAsInt(60));
        card.setAlpha(0f);
        card.animate().translationY(0f).alpha(1f).setDuration(300)
                .setInterpolator(new android.view.animation.DecelerateInterpolator(1.8f)).start();
    }

    private static void setWidth(View view, int width) {
        android.view.ViewGroup.LayoutParams lp = view.getLayoutParams();
        if (lp != null && lp.width != width) {
            lp.width = width;
            view.setLayoutParams(lp);
        }
    }

    /** The stock guide's round grey close button with a thin X. */
    private static final class CloseDrawable extends Drawable {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float density;

        CloseDrawable(float density) { this.density = density; }

        @Override public void draw(Canvas canvas) {
            Rect b = getBounds();
            float cx = b.exactCenterX(), cy = b.exactCenterY(), r = Math.min(b.width(), b.height()) / 2f;
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(0xFF444444);
            canvas.drawCircle(cx, cy, r, paint);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setStrokeWidth(1.7f * density);
            paint.setColor(0xFFB3B3B3);
            float a = r * .34f;
            canvas.drawLine(cx - a, cy - a, cx + a, cy + a, paint);
            canvas.drawLine(cx - a, cy + a, cx + a, cy - a, paint);
        }

        @Override public void setAlpha(int alpha) { paint.setAlpha(alpha); }
        @Override public void setColorFilter(android.graphics.ColorFilter filter) { paint.setColorFilter(filter); }
        @Override public int getOpacity() { return android.graphics.PixelFormat.TRANSLUCENT; }
    }

    /**
     * Rounded photo graded by the white point of a mini cube palette in its bottom-left corner,
     * with a demo finger. Page timeline (each PAGE_MS): 0 drag the point, 1 rotate, 2 double-tap
     * to the front view, 3 long-press an axis name and drag in the locked plane.
     */
    private static final class MediaView extends View {
        private static final String[] AXES = {"色温", "色调", "曝光补偿"};
        private static final int GRID = 4;
        private static final double YAW = -.56, PITCH = .46;
        private static final double[] P1 = {.72, .30, .40};
        private static final double[] P4 = {-.62, -.34, .40};

        private final Bitmap photo;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private final Paint stroke = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path clip = new Path();
        private final RectF rect = new RectF();
        private final Rect src = new Rect();
        private final Rect bounds = new Rect();
        private final ColorMatrix grade = new ColorMatrix();
        private final ArrayList<double[]> lattice = new ArrayList<>();
        private final double[][] rotation = new double[3][3];
        private ValueAnimator animator;
        private float time; // 0..4 pages
        private int page = -1;
        java.util.function.IntConsumer onPage;

        MediaView(Context context, Bitmap photo) {
            super(context);
            this.photo = photo;
            for (int x = 0; x < GRID; x++)
                for (int y = 0; y < GRID; y++)
                    for (int z = 0; z < GRID; z++) lattice.add(new double[]{grid(x), grid(y), grid(z)});
            stroke.setStyle(Paint.Style.STROKE);
            stroke.setStrokeCap(Paint.Cap.ROUND);
            text.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            setLayerType(LAYER_TYPE_HARDWARE, null);
        }

        private static double grid(int i) { return 2.0 * i / (GRID - 1) - 1.0; }
        private float dp(float v) { return v * getResources().getDisplayMetrics().density; }

        void seekPage(int target) {
            if (animator != null) animator.setCurrentPlayTime(target * PAGE_MS + 1);
        }

        @Override protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            animator = ValueAnimator.ofFloat(0f, PAGES.length);
            animator.setDuration(PAGE_MS * PAGES.length);
            animator.setRepeatCount(ValueAnimator.INFINITE);
            animator.setInterpolator(new LinearInterpolator());
            animator.addUpdateListener(a -> {
                time = (float) a.getAnimatedValue();
                int next = Math.min(PAGES.length - 1, (int) time);
                if (next != page) {
                    page = next;
                    if (onPage != null) onPage.accept(next);
                }
                invalidate();
            });
            animator.start();
        }

        @Override protected void onDetachedFromWindow() {
            stopAnimation();
            super.onDetachedFromWindow();
        }

        void stopAnimation() {
            if (animator != null) {
                animator.cancel();
                animator = null;
            }
        }

        private static float ease(float t) {
            float c = Math.max(0f, Math.min(1f, t));
            return c * c * (3f - 2f * c);
        }

        private static float span(float t, float a, float b) {
            return Math.max(0f, Math.min(1f, (t - a) / (b - a)));
        }

        private void setView(double yaw, double pitch) {
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 3; j++) rotation[i][j] = i == j ? 1 : 0;
            turn(0, 2, yaw);
            turn(1, 2, pitch);
        }

        private void turn(int a, int b, double angle) {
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

        private static double[] mix(double[] a, double[] b, float t) {
            return new double[]{a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t};
        }

        @Override protected void onDraw(Canvas canvas) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            float radius = dp(16);
            clip.reset();
            rect.set(0, 0, w, h);
            clip.addRoundRect(rect, radius, radius, Path.Direction.CW);
            int saved = canvas.save();
            canvas.clipPath(clip);

            // ---- timeline ----
            int pg = Math.min(PAGES.length - 1, (int) time);
            float t = time - pg;
            double[] point = {0, 0, 0};
            double yaw = YAW, pitch = PITCH;
            int locked = -1;
            float hold = 0f, ripple = 0f, markerScale = 1f;
            boolean finger = false, pressed = false;
            float fx = 0, fy = 0; // finger, in palette-local cube units resolved below
            int fingerTarget = 0; // 0 marker, 1 free point (fx, fy as fractions of the palette), 2 axis chip

            // Palette card geometry, bottom-left like the stock palette.
            // ~70% of the first draft, and no backing card: the cube sits straight on the photo.
            float cardH = h * .56f * .7f, cardW = cardH * 1.18f;
            float cardL = w * .026f, cardB = h - w * .026f;
            RectF card = new RectF(cardL, cardB - cardH, cardL + cardW, cardB);
            float cx = card.centerX(), cy = card.centerY() + cardH * .02f;
            float scale = cardH * .27f;

            switch (pg) {
                case 0 -> {
                    // Return from the previous loop's point, then drag to a warm, bright white.
                    float back = ease(span(t, 0f, .12f));
                    float go = ease(span(t, .26f, .82f));
                    double[] start = mix(P4, new double[]{0, 0, 0}, back);
                    point = mix(start, P1, go);
                    finger = t > .16f && t < .94f;
                    pressed = t > .24f && t < .86f;
                    markerScale = pressed ? 1.22f : 1f;
                }
                case 1 -> {
                    point = P1;
                    float drag = ease(span(t, .14f, .84f));
                    yaw = YAW + 1.05 * Math.sin(drag * Math.PI);
                    pitch = PITCH - .36 * Math.sin(drag * Math.PI);
                    finger = t > .06f && t < .94f;
                    pressed = t > .12f && t < .86f;
                    fingerTarget = 1;
                    fx = .14f + .26f * drag;
                    fy = .80f - .10f * drag;
                }
                case 2 -> {
                    point = P1;
                    float snap = ease(span(t, .44f, .66f));
                    yaw = YAW * (1 - snap);
                    pitch = PITCH * (1 - snap);
                    finger = t > .06f && t < .5f;
                    fingerTarget = 1;
                    fx = .16f;
                    fy = .22f;
                    if (t > .12f && t < .24f) { pressed = true; ripple = span(t, .12f, .30f); }
                    else if (t > .28f && t < .40f) { pressed = true; ripple = span(t, .28f, .46f); }
                }
                default -> {
                    float lockAt = .34f;
                    float back = ease(span(t, 0f, .14f));
                    yaw = YAW * back;
                    pitch = PITCH * back;
                    locked = t >= lockAt ? 2 : -1;
                    float drag = ease(span(t, .52f, .88f));
                    point = mix(P1, P4, drag);
                    point[2] = P1[2];
                    if (t < .46f) {
                        finger = t > .08f;
                        pressed = t > .14f && t < lockAt + .02f;
                        hold = span(t, .14f, lockAt);
                        fingerTarget = 2;
                    } else {
                        finger = t < .94f;
                        pressed = t > .5f && t < .9f;
                        markerScale = pressed ? 1.22f : 1f;
                    }
                }
            }
            setView(yaw, pitch);

            // ---- photo, graded like the live preview (same gains as AnyCamPreviewLut) ----
            if (photo != null) {
                float x = (float) point[0], y = (float) point[1], z = (float) point[2];
                float ev = (float) Math.pow(2.0, .62 * z);
                float r = (float) Math.pow(2.0, (.55 * x - .22 * y) * .85) * ev;
                float g = (float) Math.pow(2.0, (.45 * y) * .85) * ev;
                float b = (float) Math.pow(2.0, (-.55 * x - .22 * y) * .85) * ev;
                grade.setScale(r, g, b, 1f);
                paint.setStyle(Paint.Style.FILL);
                paint.setColor(Color.WHITE); // full alpha: the finger pass leaves a translucent colour
                paint.setColorFilter(new ColorMatrixColorFilter(grade));
                float pw = photo.getWidth(), ph = photo.getHeight();
                float s = Math.max(w / pw, h / ph);
                int cw = Math.round(w / s), ch = Math.round(h / s);
                int left = Math.round((pw - cw) / 2f), top = Math.round((ph - ch) / 2f);
                src.set(left, top, left + cw, top + ch);
                rect.set(0, 0, w, h);
                canvas.drawBitmap(photo, src, rect, paint);
                paint.setColorFilter(null);
            } else {
                canvas.drawColor(0xFF15161A);
            }

            // ---- palette backing: light frosted glass with a dotted grid, so the cube reads on the photo ----
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(Color.WHITE);
            paint.setShader(new android.graphics.LinearGradient(card.left, card.top, card.right, card.bottom,
                    0xC7787C83, 0xC7666A72, android.graphics.Shader.TileMode.CLAMP));
            float cr = dp(10);
            canvas.drawRoundRect(card, cr, cr, paint);
            paint.setShader(null);
            stroke.setStrokeWidth(dp(.8f));
            stroke.setColor(0x59FFFFFF);
            canvas.drawRoundRect(card, cr, cr, stroke);
            paint.setColor(0x2EFFFFFF);
            float step = dp(6);
            for (float gx = card.left + step; gx < card.right - step * .5f; gx += step)
                for (float gy = card.top + step; gy < card.bottom - step * .5f; gy += step)
                    canvas.drawCircle(gx, gy, dp(.6f), paint);

            // ---- cube ----
            double markerDepth = dot(2, point);
            double slice = locked < 0 ? 99 : point[locked];
            stroke.setStrokeWidth(dp(.9f));
            stroke.setColor(0xD9EEF0F3);
            drawEdges(canvas, cx, cy, scale);
            lattice.sort(Comparator.comparingDouble(p -> dot(2, p)));
            for (double[] p : lattice) if (dot(2, p) <= markerDepth) drawDot(canvas, cx, cy, scale, p, locked, slice);
            float mx = cx + (float) dot(0, point) * scale, my = cy - (float) dot(1, point) * scale;
            stroke.setStrokeWidth(dp(1));
            for (int axis = 0; axis < 3; axis++) {
                double[] base = point.clone();
                base[axis] = -1;
                stroke.setColor(AnyCamWhitePointView.PROJECTION[axis]);
                stroke.setAlpha(locked == axis || pressed ? 225 : 130);
                canvas.drawLine(mx, my, cx + (float) dot(0, base) * scale, cy - (float) dot(1, base) * scale, stroke);
            }
            paint.setColor(0xE41B1515);
            canvas.drawCircle(mx, my, dp(5.2f) * markerScale, paint);
            paint.setColor(AnyCamWhitePointView.ACCENT);
            canvas.drawCircle(mx, my, dp(4.2f) * markerScale, paint);
            paint.setColor(Color.WHITE);
            canvas.drawCircle(mx, my, dp(1.8f) * markerScale, paint);
            for (double[] p : lattice) if (dot(2, p) > markerDepth) drawDot(canvas, cx, cy, scale, p, locked, slice);

            // ---- axis chips (page 4) ----
            float chipX = 0, chipY = 0;
            if (pg == 3) {
                float appear = ease(span(t, 0f, .12f)) * (1f - ease(span(t, .94f, 1f)));
                float chipW = dp(64), chipH = dp(24), gap = dp(6);
                float right = w - w * .045f;
                float top = h * .5f - (chipH * 3 + gap * 2) / 2f;
                text.setTextSize(dp(11));
                text.setTextAlign(Paint.Align.CENTER);
                for (int i = 0; i < 3; i++) {
                    RectF chip = new RectF(right - chipW, top + i * (chipH + gap), right, top + i * (chipH + gap) + chipH);
                    boolean on = locked == i;
                    paint.setColor(on ? 0xE6202226 : 0xB3202226);
                    paint.setAlpha(Math.round(paint.getAlpha() * appear));
                    canvas.drawRoundRect(chip, chipH / 2f, chipH / 2f, paint);
                    if (on) {
                        stroke.setColor(AnyCamWhitePointView.PROJECTION[i]);
                        stroke.setAlpha(Math.round(255 * appear));
                        stroke.setStrokeWidth(dp(1.2f));
                        canvas.drawRoundRect(chip, chipH / 2f, chipH / 2f, stroke);
                    }
                    text.setColor(on ? AnyCamWhitePointView.PROJECTION[i] : Color.WHITE);
                    text.setAlpha(Math.round(255 * appear));
                    text.getTextBounds(AXES[i], 0, AXES[i].length(), bounds);
                    canvas.drawText(AXES[i], chip.centerX(), chip.centerY() - bounds.exactCenterY(), text);
                    if (i == 2) { chipX = chip.centerX(); chipY = chip.centerY(); }
                }
            }

            // ---- demo finger ----
            if (finger) {
                float px, py;
                if (fingerTarget == 1) {
                    px = card.left + card.width() * fx;
                    py = card.top + card.height() * fy;
                } else if (fingerTarget == 2) {
                    float approach = ease(span(t, .04f, .14f));
                    px = mx + (chipX - mx) * approach;
                    py = my + (chipY - my) * approach;
                } else if (pg == 3) {
                    float leave = ease(span(t, .46f, .52f));
                    px = chipX + (mx - chipX) * leave;
                    py = chipY + (my - chipY) * leave;
                } else {
                    px = mx;
                    py = my;
                }
                if (ripple > 0f) {
                    stroke.setColor(Color.WHITE);
                    stroke.setAlpha(Math.round(200 * (1f - ripple)));
                    stroke.setStrokeWidth(dp(1.5f));
                    canvas.drawCircle(px, py, dp(8 + 12 * ripple), stroke);
                }
                paint.setColor(pressed ? 0x59FFFFFF : 0x33FFFFFF);
                canvas.drawCircle(px, py, dp(pressed ? 12f : 10.5f), paint);
                stroke.setColor(pressed ? 0xF2FFFFFF : 0xB3FFFFFF);
                stroke.setStrokeWidth(dp(1.4f));
                canvas.drawCircle(px, py, dp(pressed ? 7f : 6.2f), stroke);
                if (hold > 0f && hold < 1f) {
                    float r = dp(12f);
                    rect.set(px - r, py - r, px + r, py + r);
                    stroke.setColor(AnyCamWhitePointView.PROJECTION[2]);
                    stroke.setStrokeWidth(dp(2.2f));
                    canvas.drawArc(rect, -90f, 360f * hold, false, stroke);
                }
            }
            canvas.restoreToCount(saved);
        }

        private void drawDot(Canvas canvas, float cx, float cy, float scale, double[] p, int locked, double slice) {
            boolean onSlice = locked >= 0 && Math.abs(p[locked] - nearestGrid(slice)) < .01;
            float depth = (float) dot(2, p);
            int alpha = onSlice ? 250 : locked >= 0 ? 46 : (int) (150 + depth * 45);
            paint.setColor(AnyCamWhitePointView.tone((float) p[0], (float) p[1], (float) p[2], alpha, 2.5f));
            float r = onSlice ? 2.0f : 1.45f + depth * .22f;
            canvas.drawCircle(cx + (float) dot(0, p) * scale, cy - (float) dot(1, p) * scale, dp(r), paint);
        }

        private static double nearestGrid(double v) {
            return grid(Math.max(0, Math.min(GRID - 1, Math.round((float) ((v + 1) * (GRID - 1) / 2)))));
        }

        private void drawEdges(Canvas canvas, float cx, float cy, float scale) {
            for (double[] p : lattice) {
                int corners = 0;
                for (double v : p) if (Math.abs(v) == 1.0) corners++;
                if (corners != 3) continue;
                for (int i = 0; i < 3; i++) {
                    if (p[i] != -1.0) continue;
                    double[] other = p.clone();
                    other[i] = 1.0;
                    canvas.drawLine(cx + (float) dot(0, p) * scale, cy - (float) dot(1, p) * scale,
                            cx + (float) dot(0, other) * scale, cy - (float) dot(1, other) * scale, stroke);
                }
            }
        }
    }
}
