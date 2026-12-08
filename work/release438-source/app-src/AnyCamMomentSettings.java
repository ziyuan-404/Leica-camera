package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.content.res.Resources;
import android.graphics.Color;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.DrawableWrapper;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.TotalCaptureResult;
import android.hardware.camera2.params.RggbChannelVector;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AtomicFile;
import android.util.TypedValue;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.LayoutInflater;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Proxy;
import java.lang.ref.WeakReference;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;

/**
 * Adds AnyCam controls to the stock camera's settings and simulation picker. Tapping the selected
 * simulation opens FragmentNewFilterStyle through the stock camera's UI coordinator.
 */
final class AnyCamMomentSettings {
    private static final String PREFS = "leica_anycam_moment";
    private static final String PIPELINE = "leica_anycam_pipeline";
    private static final String SIMULATION = "simulation";
    private static final String STOCK = "小米管线";
    private static final String DCP = "双 DCP 还原";
    private static final String[] FILM_IDS = {
        "provia", "velvia", "astia", "classic_chrome", "reala_ace", "pro_neg_hi", "pro_neg_std",
        "classic_neg", "nostalgic_neg", "eterna", "bleach_bypass", "acros", "acros_ye", "acros_r",
        "acros_g", "monochrome", "monochrome_ye", "monochrome_r", "monochrome_g", "sepia"
    };
    private static final String[] FILM_NAMES = {
        "PROVIA", "Velvia", "ASTIA", "Classic Chr.", "REALA ACE", "PRO Neg. Hi", "PRO Neg. Std",
        "Classic Neg.", "Nostalgic Neg.", "ETERNA", "ETERNA 漂白", "ACROS", "ACROS+Ye",
        "ACROS+R", "ACROS+G", "Mono", "Mono+Ye", "Mono+R", "Mono+G", "SEPIA"
    };
    private static final boolean ARRI_AVAILABLE = true;
    private static final String[] ARRI_LOOK_IDS = {
        "none",
        "1110", "2110", "2120", "2130", "3110", "3112", "3150", "3210", "3220", "3410",
        "4120", "5110", "5120", "5210", "6110", "6120", "6310", "6410", "7110", "7120", "8170", "9210"
    };
    private static final String[] ARRI_LOOK_NAMES = {
        "K1S1 原生",
        "1110 黑白", "2110 商业", "2120 时尚", "2130 人像", "3110 胶片 A", "3112 胶片 C",
        "3150 漂白", "3210 复古", "3220 模拟", "3410 青橙", "4120 棕褐", "5110 自然",
        "5120 城市", "5210 鲜艳", "6110 暖调", "6120 冷调", "6310 粉彩", "6410 日落",
        "7110 低对比", "7120 高对比", "8170 70 年代", "9210 日以作夜"
    };
    private static final String[] FOTU_FILM_IDS = {
        "portra400", "ektar100", "gold200", "ultramax400", "kodacolor100",
        "pro400h", "pro160ns", "superia200", "superia400", "c200", "reala100", "reala500d", "verita200d",
        "lomocolor100", "phoenix200", "cinestill400d", "cinestill800t",
        "vision500t", "vision250d", "eterna500", "eternavivid500", "f64d", "aerocolor2460",
        "provia100f", "velvia50", "astia100f",
        "ektachromee100", "kodachrome25", "kodachrome64", "kodachrome200",
        "agfachrome50", "agfachrome100", "agfachrome200",
        "lomochromemetropolis", "lomochromepurple", "lomochrometurquoise",
        "acros100", "trix400", "tmax100", "doublex5222", "hp5plus400", "fp4plus125", "delta3200",
        "instaxmini"
    };
    private static final String[] FOTU_FILM_NAMES = {
        "Portra 400", "Ektar 100", "Gold 200", "UltraMax 400", "Kodacolor 100",
        "PRO 400H", "PRO 160NS", "Superia 200", "Superia X-TRA 400", "C200", "Reala 100", "Reala 500D", "VERITA 200D",
        "Color Negative 100", "Harman Phoenix 200", "CineStill 400D", "CineStill 800T",
        "Vision3 500T", "Vision3 250D", "Eterna 500", "Eterna Vivid 500", "F-64D", "Aerocolor IV 2460",
        "Provia 100F", "Velvia 50", "Astia 100F",
        "Ektachrome E100", "Kodachrome 25", "Kodachrome 64", "Kodachrome 200",
        "Agfachrome RSX II 50", "Agfachrome RSX II 100", "Agfachrome RSX II 200",
        "LomoChrome Metropolis", "LomoChrome Purple", "LomoChrome Turquoise",
        "Acros 100 II", "Tri-X 400", "T-MAX 100", "Double-X 5222", "HP5 Plus 400", "FP4 Plus 125", "Delta 3200",
        "拍立得"
    };
    private static final String[] FOTU_FILM_GROUPS = {
        "负片·柯达", "负片·柯达", "负片·柯达", "负片·柯达", "负片·柯达",
        "负片·富士", "负片·富士", "负片·富士", "负片·富士", "负片·富士", "负片·富士", "负片·富士", "负片·富士",
        "负片·其他", "负片·其他", "负片·其他", "负片·其他",
        "电影卷", "电影卷", "电影卷", "电影卷", "电影卷", "电影卷",
        "反转·富士", "反转·富士", "反转·富士",
        "反转·柯达", "反转·柯达", "反转·柯达", "反转·柯达",
        "反转·爱克发", "反转·爱克发", "反转·爱克发",
        "色彩实验", "色彩实验", "色彩实验",
        "黑白胶片", "黑白胶片", "黑白胶片", "黑白胶片", "黑白胶片", "黑白胶片", "黑白胶片",
        "拍立得"
    };
    private static final java.util.Set<String> FOTU_NO_PUSH_STOCKS = java.util.Set.of(
        "pro400h", "pro160ns", "phoenix200", "kodachrome25", "kodachrome64",
        "kodachrome200", "fp4plus125", "instaxmini"
    );
    private static final Map<String, String> TITLES = Map.of(
        "m9", "徕卡 M9", "m10r", "徕卡 M10-R", "m240p", "徕卡 M / M-P", "fuji", "富士 X100VI",
        "oppo", "OPPO Find X9 Ultra", "arri", "ARRI LogC3",
        "x2d", "哈苏 X2D II", "film", "FotuFilm 胶片"
    );
    private static final String[] WHITE_LABELS = {"模拟自动", "跟随场景"};
    private static final String[] WHITE_VALUES = {"auto", "camera"};
    private static final String[] STRENGTH = {"关闭", "弱", "强"};
    private static final java.util.Set<String> MONO_FILMS = java.util.Set.of(
        "acros", "acros_ye", "acros_r", "acros_g",
        "monochrome", "monochrome_ye", "monochrome_r", "monochrome_g", "sepia"
    );
    private static final String[] WHITE_AXES = {"whiteX", "whiteY", "whiteZ"};
    private static final int PREVIEW_SURFACE = 0x7f0b08ee;
    private static final int BADGE_ICON = 0x7f0b0c3b;
    private static volatile Shot shot;
    private static ParameterPanel panel;
    private static WeakReference<Object> pickerOwner = new WeakReference<>(null);
    private static int pickerDegree;
    static final int WHITE_STEP = 5; // White-point values are stored in hundredths.

    private static final class Choice {
        final String key, title;
        final String[] labels;
        final Object[] values;
        final int defaultIndex;
        final int[] majorTicks;
        final String[] groups;

        Choice(String key, String title, String[] labels, Object[] values, int defaultIndex, int[] majorTicks) {
            this(key, title, labels, values, defaultIndex, majorTicks, null);
        }

        Choice(String key, String title, String[] labels, Object[] values, int defaultIndex,
               int[] majorTicks, String[] groups) {
            this.key = key;
            this.title = title;
            this.labels = labels;
            this.values = values;
            this.defaultIndex = defaultIndex;
            this.majorTicks = majorTicks;
            this.groups = groups;
        }

        int selected(SharedPreferences prefs, String mode) {
            int i = prefs.getInt(mode + "." + key, defaultIndex);
            return i >= 0 && i < labels.length ? i : defaultIndex;
        }
    }

    private static final class Shot {
        final Context context;
        final String token;
        final String mode;
        final String filmStock;
        final long submitted;
        final CaptureRequest request;
        volatile long resultFrame = -1;

        Shot(Context context, String token, String mode, String filmStock, long submitted, CaptureRequest request) {
            this.context = context;
            this.token = token;
            this.mode = mode;
            this.filmStock = filmStock;
            this.submitted = submitted;
            this.request = request;
        }
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private static boolean enabled(Context context) {
        return prefs(context).getBoolean(PIPELINE, false);
    }

    static void install(ClassLoader loader) {
        try {
            String device = PhysicalIdentity.nativeGetprop("ro.product.device");
            if (!java.util.Set.of("popsicle", "pandora", "pudding", "myron").contains(device)) return;
        } catch (Exception error) {
            LeicaFlavor.log("ANYCAM_DEVICE_UNAVAILABLE " + error);
            return;
        }
        try { AnyCamPreviewLut.install(loader); }
        catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_PREVIEW_LUT_UNAVAILABLE " + error); }
        try { installPreference(loader); }
        catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_SETTINGS_UNAVAILABLE " + error); }
        try { installPicker(loader); }
        catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_PICKER_UNAVAILABLE " + error); }
        try { installCapture(loader); }
        catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_CAPTURE_UNAVAILABLE " + error); }
        try { installPhotoLabel(loader); }
        catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_PHOTO_LABEL_UNAVAILABLE " + error); }
    }

    private static void installPreference(ClassLoader loader) {
        XposedHelpers.findAndHookMethod("com.android.camera.fragment.settings.CameraPreferenceFragment", loader,
                "onCreate", Bundle.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable()) return;
                Context context = (Context) XposedHelpers.callMethod(p.thisObject, "getContext");
                Object screen = XposedHelpers.getObjectField(p.thisObject, "mPreferenceGroup");
                if (context == null || screen == null || XposedHelpers.callMethod(screen, "k0", PIPELINE) != null) return;
                Class<?> valuePreference = XposedHelpers.findClass("com.android.camera.ui.ValuePreference", loader);
                Object row = XposedHelpers.newInstance(valuePreference, context, null);
                XposedHelpers.callMethod(row, "a0", PIPELINE);
                XposedHelpers.callMethod(row, "e0", "徕卡一瞬模式");
                XposedHelpers.callMethod(row, "k0", enabled(context) ? DCP : STOCK);
                Class<?> listener = XposedHelpers.findClass("androidx.preference.Preference$d", loader);
                Object handler = Proxy.newProxyInstance(loader, new Class<?>[]{listener}, (proxy, method, args) -> {
                    showChoices(context, "徕卡一瞬模式", new String[]{STOCK, DCP}, enabled(context) ? 1 : 0,
                            (dialog, index) -> {
                                prefs(context).edit().putBoolean(PIPELINE, index == 1).apply();
                                XposedHelpers.callMethod(row, "k0", index == 1 ? DCP : STOCK);
                                Activity owner = activity(context);
                                if (index == 0) PreviewColor.clear(owner);
                                else PreviewColor.sync(owner);
                            });
                    return true;
                });
                Field click = listenerField(row.getClass(), listener);
                try { click.set(row, handler); }
                catch (IllegalAccessException error) { throw new IllegalStateException(error); }
                XposedHelpers.callMethod(screen, "j0", row);
            }
        });
        Class<?> valuePreference = XposedHelpers.findClass("com.android.camera.ui.ValuePreference", loader);
        XposedHelpers.findAndHookMethod("com.android.camera.fragment.settings.CameraPreferenceFragment", loader,
                "updateValuePreference", valuePreference, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                Object row = p.args[0];
                if (row == null || !PIPELINE.equals(XposedHelpers.getObjectField(row, "m"))) return;
                Context context = (Context) XposedHelpers.callMethod(p.thisObject, "getContext");
                if (context != null) XposedHelpers.callMethod(row, "k0", enabled(context) ? DCP : STOCK);
                p.setResult(null);
            }
        });
    }

    private static Field listenerField(Class<?> type, Class<?> listener) {
        for (Class<?> parent = type; parent != null; parent = parent.getSuperclass()) {
            for (Field field : parent.getDeclaredFields()) {
                if (!Modifier.isStatic(field.getModifiers()) && field.getType() == listener) {
                    field.setAccessible(true);
                    return field;
                }
            }
        }
        throw new IllegalStateException("Preference click listener field unavailable");
    }

    private static void installPicker(ClassLoader loader) {
        Class<?> adapter = XposedHelpers.findClass("e6.q", loader);
        Class<?> fragment = XposedHelpers.findClass("e6.m", loader);
        Class<?> item = XposedHelpers.findClass("com.android.camera.data.data.d", loader);
        Class<?> recycler = XposedHelpers.findClass("androidx.recyclerview.widget.RecyclerView", loader);
        XposedHelpers.findAndHookMethod(adapter, "onAttachedToRecyclerView", recycler, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                View view = (View) p.args[0];
                if (!enabled(view.getContext())) return;
                int selected = XposedHelpers.getIntField(p.thisObject, "c");
                if (selected >= 3) view.post(() -> XposedHelpers.callMethod(view, "scrollToPosition", selected));
                PreviewColor.sync(activity(view.getContext()));
            }
        });
        XposedHelpers.findAndHookMethod(fragment, "initView", View.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                closeParameters(false);
                pickerOwner = new WeakReference<>(p.thisObject);
                pickerDegree = readFragmentDegree(p.thisObject);
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable()) return;
                View view = (View) p.args[0];
                if (view != null) view.post(() -> PreviewColor.sync(activity(view.getContext())));
                if (view != null) fadePickerEdges(view);
            }
        });
        XposedHelpers.findAndHookMethod(fragment, "onDestroyView", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                Activity host = (Activity) XposedHelpers.callMethod(p.thisObject, "getActivity");
                if (pickerOwner.get() == p.thisObject) pickerOwner.clear();
                if (host != null && panel == null) PreviewColor.sync(host);
            }
        });
        // Neither e6.m (simulation picker) nor R4.n0 (filter page) overrides provideRotateItem, so
        // findAndHookMethod on them used to fail silently and the cards never followed rotation.
        // S1.f (AnimationComposite) calls the inherited base method on every registered fragment.
        XposedHelpers.findAndHookMethod("com.android.camera.fragment.g", loader, "provideRotateItem",
                List.class, int.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable()) return;
                @SuppressWarnings("unchecked")
                List<View> pending = (List<View>) p.args[0];
                int degree = (int) p.args[1];
                if (pickerOwner.get() == p.thisObject) {
                    LeicaFlavor.log("ANYCAM_PICKER_ROTATE degree=" + degree + " pending=" + (pending != null));
                    boolean changed = pickerDegree != degree;
                    pickerDegree = degree;
                    rotatePickerCards(p.thisObject, pending, changed);
                }
                if (panel != null && panel.fragment == p.thisObject) panel.onProvideRotateItem(pending, degree);
            }
        });
        XposedHelpers.findAndHookConstructor("e6.q", loader, int.class, Context.class, List.class, boolean.class,
                new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                Context context = (Context) p.args[1];
                if (!enabled(context)) return;
                List<?> nativeRows = (List<?>) p.args[2];
                Object m9 = null;
                for (Object row : nativeRows) {
                    if ("M9".equals(value(row))) m9 = row;
                }
                if (m9 == null) return;
                List<Object> rows = new ArrayList<>(nativeRows);
                try {
                    rows.add(assetRow(item, m9, "AnyCamM240", "m240", context));
                    rows.add(assetRow(item, m9, "AnyCamFuji", "fuji", context));
                    rows.add(assetRow(item, m9, "AnyCamOppo", "oppo", context));
                    if (ARRI_AVAILABLE) rows.add(assetRow(item, m9, "AnyCamArri", "arri", context));
                    rows.add(assetRow(item, m9, "AnyCamX2D", "x2d", context));
                    rows.add(assetRow(item, m9, "AnyCamFilm", "film", context));
                } catch (Exception | LinkageError error) {
                    LeicaFlavor.log("ANYCAM_PICKER_ASSETS " + error);
                    return;
                }
                String nativeSelection = value(nativeRows.get(Math.max(0, Math.min((int) p.args[0], nativeRows.size() - 1))));
                String selected = currentSimulation(context, nativeSelection);
                for (int i = 0; i < rows.size(); i++) {
                    if (modeForRow(value(rows.get(i))).equals(selected)) p.args[0] = i;
                }
                p.args[2] = rows;
            }
        });
        XposedHelpers.findAndHookMethod(adapter, "v", XposedHelpers.findClass("e6.q$a", loader), int.class,
                new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Exception {
                List<?> rows = (List<?>) XposedHelpers.getObjectField(p.thisObject, "b");
                Object row = rows.get((int) p.args[1]);
                Object holder = p.args[0];
                View card = (View) XposedHelpers.getObjectField(holder, "itemView");
                Context context = card.getContext();
                boolean leica = XposedHelpers.getBooleanField(p.thisObject, "d");
                if (!"M10R".equals(value(row))) return;
                UltraPickerResources.attach(context);
                XposedHelpers.setObjectField(row, "g", UltraPickerResources.id(context, "m10r_card", "drawable"));
            }

            @Override protected void afterHookedMethod(MethodHookParam p) throws Exception {
                if (p.hasThrowable()) return;
                List<?> rows = (List<?>) XposedHelpers.getObjectField(p.thisObject, "b");
                Object row = rows.get((int) p.args[1]);
                boolean leica = XposedHelpers.getBooleanField(p.thisObject, "d");
                Object holder = p.args[0];
                ImageView image = (ImageView) XposedHelpers.getObjectField(holder, leica ? "j" : "e");
                Context context = image.getContext();
                View card = (View) XposedHelpers.getObjectField(holder, "itemView");
                String rowVal = value(row);
                TextView titleView = getTextViewField(holder, leica ? "i" : "g");
                if (rowVal.startsWith("AnyCam")) {
                    if (titleView != null) titleView.setText(cardTitleForRow(rowVal));
                    card.setContentDescription(TITLES.get(modeForRow(rowVal)));
                }
                if (!enabled(context)) return;
                bindCardSubtitle(context, holder, card, titleView, row, rowVal, leica);
                if (rows.size() > 3) restoreCardWidth(adapter, holder, card, leica, rows.size());
                syncPickerCardRotation(holder, card, titleView);
                String mode = modeForRow(rowVal);
                if (!available(mode)) return;
                Object listeners = XposedHelpers.getObjectField(card, "mListenerInfo");
                if (listeners == null) return;
                View.OnClickListener stockListener = (View.OnClickListener) XposedHelpers.getObjectField(listeners, "mOnClickListener");
                if (stockListener == null) return;
                int position = (int) p.args[1];
                Object owner = p.thisObject;
                card.setOnClickListener(view -> {
                    if (enabled(context) && position == XposedHelpers.getIntField(owner, "c")) {
                        Object picker = pickerOwner.get();
                        if (picker != null) showParameters(card, picker, mode);
                        else stockListener.onClick(view);
                    } else stockListener.onClick(view);
                });
            }
        });
        XposedHelpers.findAndHookMethod(fragment, "Js", fragment, item, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                View pickerView = (View) XposedHelpers.callMethod(p.args[0], "getView");
                if (pickerView == null) return;
                Context context = pickerView.getContext();
                if (context == null || !enabled(context)) return;
                Object component = XposedHelpers.getObjectField(p.args[0], "a");
                if (component == null) return;
                String currentNative = (String) XposedHelpers.callMethod(component, "getComponentValue", 256);
                String current = currentSimulation(context, currentNative);
                String next = modeForRow(value(p.args[1]));
                Activity host = (Activity) XposedHelpers.callMethod(p.args[0], "getActivity");
                if ("m3".equals(next)) {
                    prefs(context).edit().putString(SIMULATION, next).apply();
                    PreviewColor.clear(host);
                    return;
                }
                if (!available(next)) return;
                if (next.equals(current)) {
                    showParameters(pickerView, p.args[0], next);
                    p.setResult(null);
                    return;
                }
                prefs(context).edit().putString(SIMULATION, next).apply();
                if (isAnyCamMode(next)) PreviewColor.apply(host, next, null, false);
                else PreviewColor.clear(host);
                if (!List.of("m9", "m10r").contains(next)) {
                    for (Object row : (List<?>) XposedHelpers.callMethod(component, "getItems")) {
                        if ("M9".equals(value(row))) { p.args[1] = row; break; }
                    }
                }
                // The stock card click already moved the selection with notifyItemChanged payloads
                // (its select animation). When the native value does not change (M9 <-> AnyCam),
                // stock Js returns early, so restart the module the stock way afterwards.
                pendingSimulationRestart = currentNative != null && currentNative.equals(value(p.args[1]));
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                Activity host = (Activity) XposedHelpers.callMethod(p.args[0], "getActivity");
                boolean restart = pendingSimulationRestart;
                pendingSimulationRestart = false;
                if (restart && !p.hasThrowable() && host != null) restartLikeStock(host, loader);
                if (host != null) {
                    bindSimulationBadge(host.getWindow().getDecorView());
                    if (panel == null) PreviewColor.sync(host);
                }
            }
        });
        XposedBridge.hookAllMethods(XposedHelpers.findClass("A4.C1", loader), "d", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (!p.hasThrowable() && p.args.length == 6 && Integer.valueOf(211).equals(p.args[2])) {
                    View root = (View) XposedHelpers.getObjectField(p.thisObject, "a");
                    bindSimulationBadge(root);
                    if (root != null) PreviewColor.sync(activity(root.getContext()));
                }
            }
        });
        installPickerGuide(loader, item);
        installPanelGuards(loader);
    }

    private static WeakReference<Object> orientationComposite = new WeakReference<>(null);
    private static final java.util.WeakHashMap<Activity, android.content.BroadcastReceiver> ORIENTATION_PROBES = new java.util.WeakHashMap<>();

    /**
     * Debug aid for testing rotation with the phone lying flat: `am broadcast -a
     * com.kobbin.leica.DEBUG_ORIENTATION --ei degree 90` feeds the stock AnimationComposite
     * (S1.f.a) exactly like the orientation listener does. Only senders holding DUMP (adb shell)
     * are accepted.
     */
    private static void installOrientationProbe(ClassLoader loader, Class<?> camera) {
        try {
            Class<?> composite = XposedHelpers.findClass("S1.f", loader);
            XposedBridge.hookAllConstructors(composite, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    orientationComposite = new WeakReference<>(p.thisObject);
                }
            });
            // The stock simulation picker (e6.m) is never registered with AnimationComposite, so
            // provideRotateItem never reaches it. Follow the composite's resolved target degree
            // (field j, already in the UI convention) right after each orientation change.
            XposedHelpers.findAndHookMethod(composite, "a", int.class, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    Object picker = pickerOwner.get();
                    if (p.hasThrowable() || picker == null) return;
                    int degree = XposedHelpers.getIntField(p.thisObject, "j");
                    if (degree == pickerDegree) return;
                    LeicaFlavor.log("ANYCAM_PICKER_FOLLOW degree=" + degree);
                    pickerDegree = degree;
                    rotatePickerCards(picker, null, true);
                }
            });
            XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "onResume"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!camera.isInstance(p.thisObject)) return;
                    Activity host = (Activity) p.thisObject;
                    if (ORIENTATION_PROBES.containsKey(host)) return;
                    android.content.BroadcastReceiver receiver = new android.content.BroadcastReceiver() {
                        @Override public void onReceive(Context context, android.content.Intent intent) {
                            Object composite = orientationComposite.get();
                            int degree = intent.getIntExtra("degree", 0);
                            LeicaFlavor.log("ANYCAM_DEBUG_ORIENTATION degree=" + degree + " composite=" + (composite != null));
                            if (composite != null) XposedHelpers.callMethod(composite, "a", degree);
                        }
                    };
                    host.registerReceiver(receiver, new android.content.IntentFilter("com.kobbin.leica.DEBUG_ORIENTATION"),
                            android.Manifest.permission.DUMP, null, Context.RECEIVER_EXPORTED);
                    ORIENTATION_PROBES.put(host, receiver);
                }
            });
            XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "onDestroy"), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (!camera.isInstance(p.thisObject)) return;
                    Object receiver = ORIENTATION_PROBES.remove(p.thisObject);
                    if (receiver instanceof android.content.BroadcastReceiver r) {
                        try { ((Activity) p.thisObject).unregisterReceiver(r); } catch (RuntimeException ignored) { }
                    }
                }
            });
        } catch (RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_ORIENTATION_PROBE " + error);
        }
    }

    private static boolean pendingSimulationRestart;

    /** Same call stock e6.m.Js makes after a legend change: reload with the blur transition. */
    private static void restartLikeStock(Activity host, ClassLoader loader) {
        try {
            Class<?> control = XposedHelpers.findClass("com.android.camera.module.loader.base.StartControl", loader);
            Object start = control.getMethod("create", int.class).invoke(null, 256);
            control.getMethod("setViewConfigType", int.class).invoke(start, 1);
            control.getMethod("setNeedBlurAnimation", boolean.class).invoke(start, true);
            java.lang.reflect.Method o8 = host.getClass().getMethod("o8", control);
            o8.invoke(host, start);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_SIMULATION_RESTART_FAILED " + error);
        }
    }

    private static int readFragmentDegree(Object fragment) {
        if (fragment == null) return 0;
        try {
            Object deg = XposedHelpers.callMethod(fragment, "getDegree");
            if (deg instanceof Integer i) return i;
        } catch (RuntimeException | LinkageError ignored) { }
        try {
            return XposedHelpers.getIntField(fragment, "mDegree");
        } catch (RuntimeException | LinkageError ignored) { }
        return 0;
    }

    private static TextView getTextViewField(Object holder, String fieldName) {
        try {
            Object obj = XposedHelpers.getObjectField(holder, fieldName);
            return obj instanceof TextView tv ? tv : null;
        } catch (RuntimeException ignored) {
            return null;
        }
    }

    private static TextView subtitleView(Object holder, View card, TextView titleView, boolean leica) {
        TextView direct = getTextViewField(holder, leica ? "h" : "f");
        if (direct != null && direct != titleView) return direct;
        if (titleView != null && titleView.getParent() instanceof ViewGroup parent) {
            for (int i = 0; i < parent.getChildCount(); i++) {
                View child = parent.getChildAt(i);
                if (child instanceof TextView tv && tv != titleView) return tv;
            }
        }
        TextView otherModeTitle = getTextViewField(holder, leica ? "g" : "i");
        return findOtherTextView(card, titleView, otherModeTitle);
    }

    private static TextView findOtherTextView(View view, TextView exclude1, TextView exclude2) {
        if (view instanceof TextView tv) {
            if (tv != exclude1 && tv != exclude2) return tv;
            return null;
        }
        if (view instanceof ViewGroup group) {
            for (int i = 0; i < group.getChildCount(); i++) {
                TextView found = findOtherTextView(group.getChildAt(i), exclude1, exclude2);
                if (found != null) return found;
            }
        }
        return null;
    }

    private static void bindCardSubtitle(Context context, Object holder, View card, TextView titleView,
                                         Object row, String rowVal, boolean leica) {
        TextView sub = subtitleView(holder, card, titleView, leica);
        if (sub == null) return;
        if (rowVal.startsWith("AnyCam")) {
            try {
                UltraPickerResources.attach(context);
                sub.setText(UltraPickerResources.id(context, assetForRow(rowVal) + "_name", "string"));
                sub.setVisibility(View.VISIBLE);
            } catch (Exception | LinkageError failure) {
                LeicaFlavor.log("ANYCAM_CARD_SUBTITLE " + failure);
            }
            return;
        }
        // The stock adapter only calls setText when a row has a subtitle (field m) and never clears
        // it, so a holder recycled from an AnyCam card kept "光谱胶片"/"经典旁轴" on M9/M3. Mirror the
        // stock binding exactly: rows without a subtitle show none.
        int subtitle = 0;
        try {
            subtitle = XposedHelpers.getIntField(row, "m");
        } catch (RuntimeException ignored) { }
        if (subtitle <= 0) sub.setText("");
        else sub.setText(subtitle);
    }

    private static void syncPickerCardRotation(Object holder, View card, TextView titleView) {
        // Recycled and newly bound cards take the current device orientation at once.
        View content = card != null ? card : pickerContent(holder);
        if (content == null) return;
        content.animate().cancel();
        content.setRotation(pickerDegree);
        content.setScaleX(1f);
        content.setScaleY(1f);
        if (content.getHeight() > 0) setPickerGap(content, sideways() ? 1f : 0f);
        else content.post(() -> setPickerGap(content, sideways() ? 1f : 0f));
    }

    private static boolean sideways() {
        return Math.abs(pickerDegree % 180) == 90;
    }

    private static final java.util.WeakHashMap<View, int[]> PICKER_MARGINS = new java.util.WeakHashMap<>();
    private static android.animation.ValueAnimator pickerGapAnimator;

    /**
     * The stock chooser has no landscape layout. Like the camera's other controls each card
     * (frame, photo and titles as one unit) turns about its own centre at its full size; only the
     * spacing changes so the turned cards keep the stock gap between them.
     */
    private static void rotatePickerCards(Object fragment, List<View> pending, boolean animateGap) {
        try {
            ViewGroup list = pickerList(fragment);
            if (list == null) return;
            List<View> cards = new ArrayList<>();
            for (int i = 0; i < list.getChildCount(); i++) {
                View content = pickerContent(XposedHelpers.callMethod(list, "getChildViewHolder", list.getChildAt(i)));
                if (content == null) continue;
                cards.add(content);
                content.setScaleX(1f);
                content.setScaleY(1f);
                if (pending != null) pending.add(content);
                else {
                    float from = content.getRotation(), turn = ((pickerDegree - from) % 360 + 540) % 360 - 180;
                    content.animate().rotation(from + turn).setDuration(300)
                            .setInterpolator(new DecelerateInterpolator()).start();
                }
            }
            float target = sideways() ? 1f : 0f;
            if (pickerGapAnimator != null) pickerGapAnimator.cancel();
            if (!animateGap) {
                for (View card : cards) setPickerGap(card, target);
                return;
            }
            float from = 1f - target;
            android.animation.ValueAnimator gap = android.animation.ValueAnimator.ofFloat(from, target);
            gap.setDuration(300);
            gap.setInterpolator(new DecelerateInterpolator());
            gap.addUpdateListener(a -> {
                float t = (float) a.getAnimatedValue();
                for (View card : cards) setPickerGap(card, t);
            });
            pickerGapAnimator = gap;
            gap.start();
        } catch (RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_PICKER_ROTATE " + error);
        }
    }

    /** progress 0 = stock spacing, 1 = spacing for a card turned by 90 degrees. */
    private static void setPickerGap(View card, float progress) {
        if (!(card.getLayoutParams() instanceof ViewGroup.MarginLayoutParams layout)) return;
        int[] base = PICKER_MARGINS.get(card);
        if (base == null) {
            base = new int[] {layout.leftMargin, layout.rightMargin};
            PICKER_MARGINS.put(card, base);
        }
        int width = layout.width > 0 ? layout.width : card.getWidth();
        int height = card.getHeight();
        int shift = width <= 0 || height <= 0 ? 0 : Math.round((height - width) / 2f * progress);
        if (layout.leftMargin == base[0] + shift && layout.rightMargin == base[1] + shift) return;
        layout.leftMargin = base[0] + shift;
        layout.rightMargin = base[1] + shift;
        card.setLayoutParams(layout);
    }

    private static ViewGroup pickerList(Object fragment) {
        return pickerListIn((View) XposedHelpers.callMethod(fragment, "getView"));
    }

    private static ViewGroup pickerListIn(View root) {
        if (root == null) return null;
        int id = root.getResources().getIdentifier("legendary_selector_recyclerview", "id", root.getContext().getPackageName());
        View recycler = id == 0 ? null : root.findViewById(id);
        return recycler instanceof ViewGroup list ? list : null;
    }

    /**
     * Fade the cards out towards the screen edges instead of cutting them off. View fading
     * edges only cover the RecyclerView's own height, so the tilted selected card (and turned
     * cards in landscape) stuck out above and below the fade as bright corners. Two gradients
     * in the panel colour are drawn in the panel's overlay instead, tall enough for any card,
     * each as strong as the list can still scroll that way (like a stock fading edge).
     */
    private static final java.util.Set<View> PICKER_FADED =
            java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());

    /*
     * The selected card is tilted and its corners poke a few px past the list's top/bottom
     * (rotated cards in landscape poke out further). That only shows while nothing clips the
     * list, but the Android 12+ stretch overscroll renders the list into a layer clipped to its
     * bounds, so the corners got cut while dragging at either end. Grow the list's bounds with
     * vertical padding (not clipped) and cancel it with negative margins so nothing moves.
     */
    private static void expandPickerBounds(ViewGroup list) {
        if (!(list.getLayoutParams() instanceof ViewGroup.MarginLayoutParams lp)) return;
        int pad = Math.round(24 * list.getResources().getDisplayMetrics().density);
        lp.topMargin -= pad;
        lp.bottomMargin -= pad;
        if (lp.height > 0) lp.height += 2 * pad;
        list.setPadding(list.getPaddingLeft(), list.getPaddingTop() + pad,
                list.getPaddingRight(), list.getPaddingBottom() + pad);
        list.setClipToPadding(false);
        list.setLayoutParams(lp);
    }

    private static void fadePickerEdges(View root) {
        try {
            ViewGroup list = pickerListIn(root);
            if (list == null || !(root instanceof ViewGroup panel)) return;
            list.setHorizontalFadingEdgeEnabled(false);
            if (!PICKER_FADED.add(list)) return;
            expandPickerBounds(list);
            int color = 0xff1a1a1a;
            for (View v = list; v != null; v = v.getParent() instanceof View parent ? parent : null) {
                if (v.getBackground() instanceof android.graphics.drawable.ColorDrawable c && Color.alpha(c.getColor()) == 255) {
                    color = c.getColor();
                    break;
                }
                if (v == panel) break;
            }
            int clear = color & 0x00ffffff;
            GradientDrawable left = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[]{color, clear});
            GradientDrawable right = new GradientDrawable(GradientDrawable.Orientation.RIGHT_LEFT, new int[]{color, clear});
            panel.getOverlay().add(left);
            panel.getOverlay().add(right);
            float density = list.getResources().getDisplayMetrics().density;
            int[] at = new int[2], base = new int[2];
            panel.getViewTreeObserver().addOnPreDrawListener(() -> {
                if (!list.isAttachedToWindow()) return true;
                list.getLocationInWindow(at);
                panel.getLocationInWindow(base);
                int x = at[0] - base[0], y = at[1] - base[1], width = Math.round(28 * density);
                // The list's bounds already include the tilted/rotated cards (expandPickerBounds),
                // so stay inside them: reaching further up covered the panel's rounded corners.
                int top = Math.max(0, y), bottom = Math.min(panel.getHeight(), y + list.getHeight());
                left.setBounds(x, top, x + width, bottom);
                right.setBounds(x + list.getWidth() - width, top, x + list.getWidth(), bottom);
                int offset = (int) XposedHelpers.callMethod(list, "computeHorizontalScrollOffset");
                int range = (int) XposedHelpers.callMethod(list, "computeHorizontalScrollRange");
                int extent = (int) XposedHelpers.callMethod(list, "computeHorizontalScrollExtent");
                float reach = Math.max(1f, width);
                left.setAlpha(Math.round(255 * Math.min(1f, offset / reach)));
                right.setAlpha(Math.round(255 * Math.min(1f, Math.max(0, range - extent - offset) / reach)));
                return true;
            });
        } catch (RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_PICKER_FADE " + error);
        }
    }

    private static View pickerContent(Object holder) {
        try {
            return XposedHelpers.getObjectField(holder, "itemView") instanceof View v ? v : null;
        } catch (RuntimeException ignored) {
            return null;
        }
    }

    private static String cardTitleForRow(String rowVal) {
        return switch (rowVal) {
            case "AnyCamFuji" -> "X100VI";
            case "AnyCamOppo" -> "Find X9U";
            case "AnyCamArri" -> "LOGC3";
            case "AnyCamX2D" -> "X2D II";
            case "AnyCamFilm" -> "FotuFilm";
            default -> "M / M-P";
        };
    }

    private static String assetForRow(String rowVal) {
        return switch (rowVal) {
            case "AnyCamFuji" -> "fuji";
            case "AnyCamOppo" -> "oppo";
            case "AnyCamArri" -> "arri";
            case "AnyCamX2D" -> "x2d";
            case "AnyCamFilm" -> "film";
            default -> "m240";
        };
    }

    private static boolean isAnyCamMode(String mode) {
        return "m240p".equals(mode) || "fuji".equals(mode) || "oppo".equals(mode)
                || "arri".equals(mode) || "x2d".equals(mode) || "film".equals(mode);
    }

    /**
     * Drives the stock camera's GPU preview LUT pipeline (RenderEngineV2 / FilterRenderer / CandySDK)
     * with AnyCamPreviewLooks linear 3x3 colour matrices combined with colour temperature, tint,
     * and exposure compensation, and restores the stock preview filter for stock modes or exit.
     */
    private static final class PreviewColor {
        static void sync(Activity activity) {
            if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
            if (!enabled(activity)) {
                clear(activity);
                return;
            }
            ParameterPanel activePanel = panel;
            if (activePanel != null && !activePanel.closed && activePanel.activity == activity) {
                apply(activity, activePanel.mode, activePanel.currentWhitePoint(), true, true);
                return;
            }
            View badge = activity.findViewById(BADGE_ICON);
            boolean legendaryVisible = pickerOwner.get() != null
                    || (badge != null && badge.getVisibility() == View.VISIBLE);
            if (!legendaryVisible) {
                clear(activity);
                return;
            }
            String mode = prefs(activity).getString(SIMULATION, "m9");
            if (available(mode) && isAnyCamMode(mode)) {
                apply(activity, mode, null, false, true);
            } else {
                clear(activity);
            }
        }

        static void apply(Activity activity, String mode, int[] whiteOverride, boolean allowStock) {
            apply(activity, mode, whiteOverride, allowStock, false);
        }

        static void apply(Activity activity, String mode, int[] whiteOverride, boolean allowStock, boolean forceReapply) {
            if (activity == null) return;
            if (!enabled(activity) || mode == null || (!allowStock && !isAnyCamMode(mode))) {
                clear(activity);
                return;
            }
            SharedPreferences prefs = prefs(activity);
            int[] white = whiteOverride != null ? whiteOverride : readWhitePoint(prefs, mode);
            float[] look = lookMatrix(prefs, mode, allowStock);
            boolean whiteActive = white[0] != 0 || white[1] != 0 || white[2] != 0;
            if (look == null && !whiteActive) {
                clear(activity);
                return;
            }
            AnyCamPreviewLut.apply(activity, look, white, forceReapply);
        }

        static void clear(Activity activity) {
            AnyCamPreviewLut.clear(activity);
        }

        private static float[] lookMatrix(SharedPreferences prefs, String mode, boolean allowStockMono) {
            String key = switch (mode) {
                case "m240p", "fuji", "film" -> "film";
                case "oppo", "x2d", "arri" -> "look";
                default -> null;
            };
            boolean mono = ("m9".equals(mode) || "m10r".equals(mode) || "m240p".equals(mode))
                    && prefs.getInt(mode + ".mono", 0) != 0;
            if (!isAnyCamMode(mode)) {
                return (allowStockMono && mono) ? AnyCamPreviewLooks.matrix(mode, null, null, true) : null;
            }
            String val = null;
            if (key != null) {
                for (Choice row : choices(mode)) {
                    if (key.equals(row.key)) {
                        val = String.valueOf(row.values[row.selected(prefs, mode)]);
                        break;
                    }
                }
            }
            return AnyCamPreviewLooks.matrix(mode, key, val, mono);
        }

        private static int[] readWhitePoint(SharedPreferences prefs, String mode) {
            int[] axes = new int[WHITE_AXES.length];
            for (int i = 0; i < axes.length; i++) axes[i] = clampWhite(prefs.getInt(mode + "." + WHITE_AXES[i], 0));
            return axes;
        }
    }

    private static void bindSimulationBadge(View root) {
        if (root == null) return;
        Context context = root.getContext();
        if (!enabled(context)) return;
        String selection = prefs(context).getString(SIMULATION, "m9");
        if (!available(selection)) return;
        String label = switch (selection) {
            case "m240p" -> "M-P";
            case "fuji" -> "X100VI";
            case "oppo" -> "X9U";
            case "arri" -> "LogC3";
            case "x2d" -> "X2D II";
            case "film" -> "FILM";
            default -> null;
        };
        ImageView icon = root.findViewById(BADGE_ICON);
        if (label == null) {
            // Back on a stock simulation: drop the AnyCam label wrapper instead of leaving "X9U".
            if (icon != null && icon.getDrawable() instanceof SimulationBadge badge) {
                icon.setImageDrawable(badge.getDrawable());
                icon.setContentDescription(TITLES.get(selection));
            }
            return;
        }
        if (icon == null || icon.getVisibility() != View.VISIBLE) return;
        try {
            int stock = context.getResources().getIdentifier("legendary_m9_leica_state", "drawable", context.getPackageName());
            if (stock == 0) return;
            if (!(icon.getDrawable() instanceof SimulationBadge badge) || !badge.label.equals(label)) {
                icon.setImageDrawable(new SimulationBadge(context, context.getDrawable(stock), brandMark(context, selection), label));
            }
            icon.setContentDescription(TITLES.get(selection));
            View button = root.findViewById(0x7f0b0c3a);
            if (button != null) button.setContentDescription(TITLES.get(selection) + "，相机模拟选择");
        } catch (Exception | LinkageError failure) {
            LeicaFlavor.log("ANYCAM_BADGE_UNAVAILABLE " + failure);
        }
    }

    /** Round brand disc for the shooting screen button; M-P keeps the stock Leica red dot. */
    private static Drawable brandMark(Context context, String selection) {
        String name = switch (selection) {
            case "fuji" -> "fuji_badge";
            case "oppo" -> "oppo_badge";
            case "arri" -> "arri_badge";
            case "x2d" -> "x2d_badge";
            case "film" -> "film_badge";
            default -> null;
        };
        if (name == null) return null;
        try {
            UltraPickerResources.attach(context);
            return context.getDrawable(UltraPickerResources.id(context, name, "drawable"));
        } catch (Exception | LinkageError error) {
            LeicaFlavor.log("ANYCAM_BADGE_MARK " + name + " " + error);
            return null;
        }
    }

    /**
     * Stock legendary_m9_leica_state geometry (80x44 viewport): the red dot is a 26-unit circle
     * centred at (22, 22) and the model name starts at x=44.8 with an 11.3-unit cap height at 60%
     * white. The button keeps the stock width for every simulation: a longer AnyCam name is first
     * condensed, then set smaller, so it always fits before the right edge.
     */
    private static final class SimulationBadge extends DrawableWrapper {
        /** Text starts 4.5 units after the 26-unit mark and keeps the mark's 9-unit inset on the right. */
        private static final float TEXT_X = 39.5f, RIGHT_INSET = 9f;
        private final String label;
        private final Drawable mark;
        private final Paint text;
        private final float fontSize;
        private final int width, height;
        private final Rect glyphs = new Rect();

        SimulationBadge(Context context, Drawable stock, Drawable mark, String label) {
            super(stock);
            this.label = label;
            this.mark = mark;
            height = stock.getIntrinsicHeight();
            width = stock.getIntrinsicWidth();
            text = MomentModelTypography.paint(context, 0x99ffffff);
            fontSize = MomentModelTypography.fontSize(text, height * 11.25f / 44);
        }

        @Override public int getIntrinsicWidth() { return width; }
        @Override public int getIntrinsicHeight() { return height; }

        @Override public void draw(Canvas canvas) {
            Rect bounds = getBounds();
            float unit = bounds.height() / 44f;
            if (mark != null) {
                mark.setBounds(Math.round(bounds.left + 9 * unit), Math.round(bounds.top + 9 * unit),
                        Math.round(bounds.left + 35 * unit), Math.round(bounds.top + 35 * unit));
                mark.draw(canvas);
            } else {
                int saved = canvas.save();
                getDrawable().setBounds(bounds.left, bounds.top, bounds.left + Math.round(80 * unit), bounds.bottom);
                canvas.clipRect(bounds.left, bounds.top, bounds.left + 37 * unit, bounds.bottom);
                super.draw(canvas);
                canvas.restoreToCount(saved);
            }
            float size = fontSize * bounds.height() / height;
            float room = bounds.width() - (TEXT_X + RIGHT_INSET) * unit;
            text.setTextScaleX(1f);
            text.setTextSize(size);
            float need = text.measureText(label);
            if (need > room) {
                text.setTextScaleX(Math.max(.82f, room / need));
                need = text.measureText(label);
                if (need > room) text.setTextSize(size * room / need);
            }
            text.getTextBounds(label, 0, label.length(), glyphs);
            canvas.drawText(label, bounds.left + TEXT_X * unit - glyphs.left,
                    bounds.top + 22.5f * unit - glyphs.exactCenterY(), text);
        }
    }

    private static void installPickerGuide(ClassLoader loader, Class<?> item) {
        Class<?> guide = XposedHelpers.findClass("E9.h", loader);
        XposedHelpers.findAndHookMethod(guide, "Ds", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) throws Exception {
                Context context = (Context) XposedHelpers.callMethod(p.thisObject, "getContext");
                if (context == null || !enabled(context) || XposedHelpers.getIntField(p.thisObject, "s") == 0) return;
                List<?> nativeRows = (List<?>) XposedHelpers.getObjectField(p.thisObject, "R");
                if (nativeRows == null) return;
                Object m9 = nativeRows.stream().filter(row -> "M9".equals(value(row))).findFirst().orElse(null);
                if (m9 == null || nativeRows.stream().anyMatch(row -> value(row).startsWith("AnyCam"))) return;
                List<Object> rows = new ArrayList<>(nativeRows);
                rows.add(assetRow(item, m9, "AnyCamM240", "m240", context));
                rows.add(assetRow(item, m9, "AnyCamFuji", "fuji", context));
                rows.add(assetRow(item, m9, "AnyCamOppo", "oppo", context));
                if (ARRI_AVAILABLE) rows.add(assetRow(item, m9, "AnyCamArri", "arri", context));
                rows.add(assetRow(item, m9, "AnyCamX2D", "x2d", context));
                rows.add(assetRow(item, m9, "AnyCamFilm", "film", context));
                XposedHelpers.setObjectField(p.thisObject, "R", rows);
                String selection = prefs(context).getString(SIMULATION, "");
                if (!available(selection)) selection = "m9";
                for (int i = 0; i < rows.size(); i++) {
                    if (!selection.equals(modeForRow(value(rows.get(i))))) continue;
                    XposedHelpers.setObjectField(p.thisObject, "S", i);
                    XposedHelpers.setObjectField(p.thisObject, "Z", rows.get(i));
                    break;
                }
                XposedHelpers.setBooleanField(p.thisObject, "b0", rows.size() > 2);
                XposedHelpers.setBooleanField(p.thisObject, "c0", rows.size() > 1);
            }
        });
        XposedHelpers.findAndHookMethod(guide, "Gs", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                Object row = XposedHelpers.getObjectField(p.thisObject, "Z");
                if (row != null && value(row).startsWith("AnyCam")) {
                    TextView title = (TextView) XposedHelpers.getObjectField(p.thisObject, "t");
                    if (title != null) title.setText(TITLES.get(modeForRow(value(row))));
                }
            }
        });
    }

    private static Object assetRow(Class<?> item, Object prototype, String value, String asset, Context context)
            throws Exception {
        UltraPickerResources.attach(context);
        Object row = copyRow(item, prototype, value);
        int nameId = UltraPickerResources.id(context, asset + "_name", "string");
        XposedHelpers.setObjectField(row, "g", UltraPickerResources.id(context, asset + "_card", "drawable"));
        XposedHelpers.setObjectField(row, "h", UltraPickerResources.id(context, asset + "_example", "drawable"));
        XposedHelpers.setObjectField(row, "i", UltraPickerResources.id(context, asset + "_icon", "drawable"));
        XposedHelpers.setObjectField(row, "c", UltraPickerResources.id(context, asset + "_label_icon", "drawable"));
        XposedHelpers.setObjectField(row, "l", nameId);
        XposedHelpers.setObjectField(row, "m", nameId);
        XposedHelpers.setObjectField(row, "n", UltraPickerResources.id(context, asset + "_desc", "string"));
        return row;
    }

    private static void restoreCardWidth(Class<?> adapter, Object holder, View card, boolean leica, int count) {
        ViewGroup.LayoutParams layout = card.getLayoutParams();
        if (layout == null || layout.width <= 0) return;
        layout.width = Math.round(layout.width * count / 3f);
        card.setLayoutParams(layout);
        if (!leica) return;
        View inner = (View) XposedHelpers.getObjectField(holder, "d");
        View outer = (View) XposedHelpers.getObjectField(holder, "b");
        ViewGroup.LayoutParams imageLayout = inner.getLayoutParams();
        int height = (layout.width - 2 * outer.getPaddingLeft()) * 86 / 110;
        if (imageLayout == null || height <= 0) return;
        imageLayout.height = height;
        inner.setLayoutParams(imageLayout);
        XposedHelpers.callStaticMethod(adapter, "w", XposedHelpers.getObjectField(holder, "h"), height, 0.5917442f);
        XposedHelpers.callStaticMethod(adapter, "w", XposedHelpers.getObjectField(holder, "i"), height, 0.73674417f);
    }

    private static String value(Object row) {
        return String.valueOf(XposedHelpers.getObjectField(row, "r"));
    }

    private static Object copyRow(Class<?> type, Object source, String value) {
        try {
            Class<?> unsafe = Class.forName("sun.misc.Unsafe");
            Field instance = unsafe.getDeclaredField("theUnsafe");
            instance.setAccessible(true);
            Object row = unsafe.getMethod("allocateInstance", Class.class).invoke(instance.get(null), type);
            for (Field field : type.getDeclaredFields()) {
                if (Modifier.isStatic(field.getModifiers())) continue;
                field.setAccessible(true);
                field.set(row, field.get(source));
            }
            XposedHelpers.setObjectField(row, "r", value);
            XposedHelpers.setObjectField(row, "g", -1);
            return row;
        } catch (ReflectiveOperationException error) {
            throw new IllegalStateException(error);
        }
    }

    private static String modeForRow(String value) {
        return switch (value) {
            case "M3" -> "m3";
            case "M10R" -> "m10r";
            case "AnyCamM240" -> "m240p";
            case "AnyCamFuji" -> "fuji";
            case "AnyCamOppo" -> "oppo";
            case "AnyCamArri" -> "arri";
            case "AnyCamX2D" -> "x2d";
            case "AnyCamFilm" -> "film";
            default -> "m9";
        };
    }

    private static boolean available(String mode) {
        return TITLES.containsKey(mode) && (ARRI_AVAILABLE || !"arri".equals(mode));
    }

    private static String currentSimulation(Context context, String nativeSelection) {
        String nativeMode = modeForRow(nativeSelection);
        if ("m3".equals(nativeMode)) return nativeMode;
        String stored = prefs(context).getString(SIMULATION, nativeMode);
        return available(stored) ? stored : nativeMode;
    }

    private static Choice choice(String key, String title, String[] labels, Object[] values, int index) {
        return new Choice(key, title, labels, values, index, null);
    }

    private static Choice range(String key, String title, int min, int max, boolean half) {
        int count = max - min + 1;
        String[] labels = new String[count];
        Object[] values = new Object[count];
        List<Integer> majors = new ArrayList<>();
        for (int i = min; i <= max; i++) {
            int idx = i - min;
            if (half) {
                values[idx] = i / 2.0;
                String num = (i % 2 == 0) ? Integer.toString(i / 2) : Double.toString(i / 2.0);
                labels[idx] = (i > 0 ? "+" : "") + num;
                if (i % 2 == 0) majors.add(idx);
            } else {
                values[idx] = i;
                labels[idx] = (i > 0 ? "+" : "") + Integer.toString(i);
                int step = count > 13 ? 3 : 2;
                if (count <= 5 || i == min || i == max || i == 0 || i % step == 0) majors.add(idx);
            }
        }
        int[] majorArray = new int[majors.size()];
        for (int i = 0; i < majors.size(); i++) majorArray[i] = majors.get(i);
        return new Choice(key, title, labels, values, -min, majorArray);
    }

    private static List<Choice> choices(String mode) {
        if ("oppo".equals(mode)) {
            int count = 21;
            String[] steps = new String[count];
            Object[] vals = new Object[count];
            int[] majors = {0, 5, 10, 15, 20};
            for (int i = 0; i < count; i++) {
                int v = -100 + i * 10;
                vals[i] = v;
                steps[i] = (v > 0 ? "+" : "") + v;
            }
            return List.of(
                choice("look", "大师风格", new String[]{"X9 Ultra", "X8 Ultra", "X7 Ultra"},
                       new String[]{"x9u", "x8u", "x7u"}, 0),
                choice("lmt", "LMT 场景", new String[]{"自动", "0", "1", "2", "3", "4", "5"},
                       new String[]{"auto", "0", "1", "2", "3", "4", "5"}, 0),
                new Choice("tone", "影调", steps, vals, 10, majors),
                new Choice("saturation", "饱和度", steps, vals, 10, majors),
                new Choice("warmth", "冷暖", steps, vals, 10, majors),
                new Choice("tint", "青品", steps, vals, 10, majors),
                choice("wb", "白平衡", new String[]{"跟随场景", "5500K", "6500K", "3200K"},
                       new String[]{"camera", "5500K", "6500K", "3200K"}, 0)
            );
        }
        if ("arri".equals(mode)) return List.of(
            choice("look", "电影风格", ARRI_LOOK_NAMES, ARRI_LOOK_IDS, 0)
        );
        if ("x2d".equals(mode)) {
            int tempCount = 17;
            String[] tempLabels = new String[tempCount];
            Object[] tempVals = new Object[tempCount];
            for (int i = 0; i < tempCount; i++) {
                int v = -800 + i * 100;
                tempVals[i] = v;
                tempLabels[i] = v == 0 ? "0" : (v > 0 ? "+" : "") + v + "K";
            }
            int tintCount = 11;
            String[] tintLabels = new String[tintCount];
            Object[] tintVals = new Object[tintCount];
            for (int i = 0; i < tintCount; i++) {
                int v = -50 + i * 10;
                tintVals[i] = v;
                tintLabels[i] = (v > 0 ? "+" : "") + v;
            }
            return List.of(
                choice("look", "HNCS 预设",
                       new String[]{"标准", "饱和", "高对比", "提亮", "旧版标准", "翻拍"},
                       new String[]{"standard", "saturated", "extra_contrast", "lighten", "old_standard", "reproduction"}, 0),
                new Choice("wb_temp", "色温", tempLabels, tempVals, 8, new int[]{0, 4, 8, 12, 16}),
                new Choice("wb_tint", "色调", tintLabels, tintVals, 5, new int[]{0, 5, 10})
            );
        }
        if ("film".equals(mode)) return List.of(
            new Choice("film", "胶卷", FOTU_FILM_NAMES, FOTU_FILM_IDS, 0, null, FOTU_FILM_GROUPS),
            choice("medium", "介质", new String[]{"相纸", "数字参考", "负片"},
                   new String[]{"print", "digital-reference", "negative"}, 0),
            choice("push", "迫冲", new String[]{"0", "+1", "+2"}, new Object[]{0, 1, 2}, 0),
            choice("expired", "过期", new String[]{"0 年", "5 年", "10 年", "20 年"}, new Object[]{0, 5, 10, 20}, 0),
            choice("filter", "滤镜", new String[]{"无", "黄 8", "橙 21", "红 25", "80A", "85B"},
                   new String[]{"none", "yellow-8", "orange-21", "red-25", "80a", "85b"}, 0),
            choice("grain", "颗粒", new String[]{"关闭", "开启"}, new Object[]{false, true}, 1),
            choice("halation", "晕光", new String[]{"关闭", "开启"}, new Object[]{false, true}, 1)
        );
        if ("fuji".equals(mode)) return List.of(
            choice("film", "胶片模拟", FILM_NAMES, FILM_IDS, 0),
            choice("dr", "动态范围", new String[]{"DR100", "DR200"}, new Object[]{100, 200}, 0),
            range("highlight", "高光色调", -4, 8, true), range("shadow", "阴影色调", -4, 8, true),
            range("color", "色彩", -4, 4, false), range("wb_r", "白平衡 R", -9, 9, false),
            range("wb_b", "白平衡 B", -9, 9, false),
            choice("cce", "彩色效果", STRENGTH, new Object[]{0, 1, 2}, 0),
            choice("fxb", "彩色 FX 蓝", STRENGTH, new Object[]{0, 1, 2}, 0),
            choice("grain", "胶片颗粒", STRENGTH, new String[]{"off", "weak", "strong"}, 0),
            choice("grain_size", "颗粒大小", new String[]{"小", "大"}, new String[]{"small", "large"}, 0)
        );
        ArrayList<Choice> rows = new ArrayList<>();
        if ("m240p".equals(mode)) rows.add(choice("film", "胶片模式", new String[]{"标准", "鲜艳", "自然"},
                                                    new String[]{"standard", "vivid", "natural"}, 0));
        if ("m10r".equals(mode)) {
            String[] levels = {"低", "标准", "高"};
            Object[] values = {-1, 0, 1};
            rows.add(choice("contrast", "对比度", levels, values, 1));
            rows.add(choice("saturation", "饱和度", levels, values, 1));
        } else {
            rows.add(range("contrast", "对比度", -2, 2, false));
            rows.add(range("saturation", "饱和度", -2, 2, false));
        }
        rows.add(choice("mono", "黑白模式", new String[]{"关闭", "开启"}, new Object[]{false, true}, 0));
        if (!"m10r".equals(mode)) rows.add(choice("wb", "白平衡", WHITE_LABELS, WHITE_VALUES, 1));
        return rows;
    }

    private static boolean active(Choice row, String mode, SharedPreferences prefs) {
        if ("grain_size".equals(row.key)) return prefs.getInt(mode + ".grain", 0) != 0;
        if ("fuji".equals(mode) && ("color".equals(row.key) || "cce".equals(row.key) || "fxb".equals(row.key))) {
            int filmIdx = prefs.getInt(mode + ".film", 0);
            String filmId = (filmIdx >= 0 && filmIdx < FILM_IDS.length) ? FILM_IDS[filmIdx] : FILM_IDS[0];
            if (MONO_FILMS.contains(filmId)) return false;
        }
        if ("film".equals(mode) && "push".equals(row.key)) {
            int stockIdx = prefs.getInt(mode + ".film", 0);
            String stockId = (stockIdx >= 0 && stockIdx < FOTU_FILM_IDS.length) ? FOTU_FILM_IDS[stockIdx] : FOTU_FILM_IDS[0];
            if (FOTU_NO_PUSH_STOCKS.contains(stockId)) return false;
        }
        if ("contrast".equals(row.key) || "saturation".equals(row.key)) {
            if ("m240p".equals(mode) && prefs.getInt(mode + ".film", 0) != 0) return false;
            if ("saturation".equals(row.key)
                    && ("m9".equals(mode) || "m10r".equals(mode) || "m240p".equals(mode))
                    && prefs.getInt(mode + ".mono", 0) != 0) return false;
        }
        return true;
    }

    private static void showParameters(View view, Object picker, String mode) {
        Context context = view.getContext();
        if (!enabled(context) || !available(mode)) return;
        Activity activity = activity(context);
        if (activity == null) return;
        if (panel != null) return;
        ParameterPanel editor = new ParameterPanel(activity, mode);
        panel = editor;
        XposedHelpers.callMethod(picker, "onBackEvent", 4);
        View decor = activity.getWindow().getDecorView();
        // The picker and the editor share container 7.
        decor.postDelayed(() -> {
            if (panel != editor) return;
            if (activity.isFinishing() || activity.isDestroyed() || !enabled(context)) {
                closeParameters(false);
                return;
            }
            try {
                editor.requestOpen();
            } catch (RuntimeException | LinkageError failure) {
                closeParameters(false);
                LeicaFlavor.log("ANYCAM_NATIVE_PARAMETER_PANEL_UNAVAILABLE " + failure);
            }
        }, 180);
    }

    private static Activity activity(Context context) {
        for (Context base = context; base != null;) {
            if (base instanceof Activity owner) return owner;
            if (!(base instanceof android.content.ContextWrapper wrapper) || wrapper.getBaseContext() == base) break;
            base = wrapper.getBaseContext();
        }
        return null;
    }

    private static void closeParameters(boolean animate) {
        ParameterPanel current = panel;
        panel = null;
        if (current != null) current.close(animate);
    }

    /** Close the panel on every exit stock FragmentNewFilterStyle handles, and keep the preview gestures off the mode bar. */
    private static void installPanelGuards(ClassLoader loader) {
        Class<?> camera = XposedHelpers.findClass("com.android.camera.Camera", loader);
        Class<?> filter = XposedHelpers.findClass("R4.n0", loader);
        XposedHelpers.findAndHookMethod("A4.B1", loader, "e", View.class, int.class,
                boolean.class, boolean.class, boolean.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current == null || current.resetButton != p.args[0]) return;
                // Use the ordinary capture-picker geometry while the reset icon is active.
                ((View) p.args[0]).setLayoutParams((ViewGroup.LayoutParams) XposedHelpers.callMethod(
                        p.thisObject, "c", current.context, p.args[1], false));
                p.setResult(null);
            }
        });
        XposedHelpers.findAndHookMethod(filter, "initView", View.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current != null && current.opening && XposedHelpers.callMethod(p.thisObject, "getActivity") == current.activity) {
                    current.fragment = p.thisObject;
                }
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current == null || current.fragment != p.thisObject || p.hasThrowable()) return;
                try {
                    current.attach((View) p.args[0]);
                } catch (RuntimeException | LinkageError failure) {
                    LeicaFlavor.log("ANYCAM_NATIVE_PARAMETER_PANEL_UNAVAILABLE " + failure);
                    current.activity.getWindow().getDecorView().post(() -> {
                        if (panel == current) closeParameters(false);
                    });
                }
            }
        });
        XposedHelpers.findAndHookMethod(filter, "ht", View.class, TextView.class, TextView.class,
                boolean.class, boolean.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                // Xiaomi's tabs switch between its color card and picture-style child.
                if (panel != null && panel.fragment == p.thisObject) p.setResult(null);
            }
        });
        XposedHelpers.findAndHookMethod(filter, "jt", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel != null && panel.fragment == p.thisObject) p.setResult(null);
            }
        });
        XposedHelpers.findAndHookMethod(filter, "tj", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel == null || panel.fragment != p.thisObject) return;
                panel.resetAll();
                p.setResult(null);
            }
        });
        Class<?> pictureStyle = XposedHelpers.findClass("X9.X", loader);
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(pictureStyle, "onCreateView",
                LayoutInflater.class, ViewGroup.class, Bundle.class), new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current != null && current.fragment != null && pictureStyle.isInstance(p.thisObject)
                        && XposedHelpers.callMethod(p.thisObject, "getParentFragment") == current.fragment) {
                    p.setResult(null);
                }
            }
        });
        XposedHelpers.findAndHookMethod(filter, "onDestroyView", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current == null || current.fragment != p.thisObject) return;
                panel = null;
                current.release(false);
            }
        });
        XposedHelpers.findAndHookMethod(filter, "onBackEvent", int.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel == null || panel.fragment != p.thisObject || (int) p.args[0] != 1) return;
                panel.back();
                p.setResult(true);
            }
        });
        installOrientationProbe(loader, camera);
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "dispatchKeyEvent", KeyEvent.class),
                new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                KeyEvent event = (KeyEvent) p.args[0];
                if (panel == null || panel.activity != p.thisObject || event.getKeyCode() != KeyEvent.KEYCODE_BACK) return;
                if (event.getAction() == KeyEvent.ACTION_UP && !event.isCanceled()) panel.back();
                p.setResult(true);
            }
        });
        XposedHelpers.findAndHookMethod(camera, "dispatchTouchEvent", MotionEvent.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                ParameterPanel current = panel;
                if (current == null || p.thisObject != current.activity) return;
                MotionEvent event = (MotionEvent) p.args[0];
                if (!current.ownsTouch(event)) return;
                // Deliver the entire pointer sequence through the normal view hierarchy.
                // Camera.dispatchTouchEvent would pass unhandled events to V6GestureRecognizer.
                current.activity.getWindow().superDispatchTouchEvent(event);
                p.setResult(true);
            }
        });
        XposedHelpers.findAndHookMethod(camera, "onBackPressed", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel == null) return;
                panel.back();
                p.setResult(null);
            }
        });
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "onPause"), new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) { closeParameters(false); }
        });
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "onResume"), new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (!p.hasThrowable() && p.thisObject instanceof Activity act) {
                    View decor = act.getWindow() == null ? null : act.getWindow().peekDecorView();
                    if (decor != null) decor.post(() -> PreviewColor.sync(act));
                }
            }
        });
        Class<?> start = XposedHelpers.findClass("com.android.camera.module.loader.base.StartControl", loader);
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "o8", start), new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                closeParameters(false);
                if (p.thisObject instanceof Activity act) {
                    try {
                        int targetMode = XposedHelpers.getIntField(p.args[0], "mTargetMode");
                        if (targetMode != 256) PreviewColor.clear(act);
                    } catch (RuntimeException ignored) { }
                    View decor = act.getWindow() == null ? null : act.getWindow().peekDecorView();
                    if (decor != null) decor.postDelayed(() -> PreviewColor.sync(act), 250);
                }
            }
        });
        // Match the native modal editor when a swipe starts on the preview.
        XposedHelpers.findAndHookMethod("v8.D0$b", loader, "onScroll", MotionEvent.class, MotionEvent.class,
                float.class, float.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel != null && panel.header != null) p.setResult(true);
            }
        });
        XposedHelpers.findAndHookMethod("v8.D0$b", loader, "c", MotionEvent.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (panel != null && panel.header != null) p.setResult(false);
            }
        });
    }

    private static final class ParameterPanel {
        private static final int FRAGMENT = 3136;              // FragmentNewFilterStyle (R4.n0)
        private static final int BOTTOM_PANEL = 7;
        private static final int PARAMETER_ITEM = 0x7f0e018c;  // FragmentCamPictureStyleNewCustom selector
        private static final int PREVIEW_FRAME = 0x7f0b08ed;
        private static final int MODE_SELECTOR = 0x7f0b07a1;
        private static final int SHUTTER = 0x7f0b0a19;
        private static final int BOTTOM_ZOOM = 0x7f0b016c, BOTTOM_TIPS = 0x7f0b0168,
                EV_TIP = 0x7f0b0b50, PICKER_ACTION = 0x7f0b0c3a;
        private static final int HEADER = 0x7f0b0468, CLOSE = 0x7f0b0467, ADD = 0x7f0b0466, TAB_BAR = 0x7f0b0469,
                INDICATOR = 0x7f0b046a, LOOK_TAB = 0x7f0b046b, PARAM_TAB = 0x7f0b046c, CONTENT = 0x7f0b0809,
                STYLE_CONTAINER = 0x7f0b080a, COLOR_CARD = 0x7f0b0808, KEY = 0x7f0b0892, VALUE = 0x7f0b0898;
        private static final int TAB_INSET = 0x7f0706c2, ITEM_WIDTH = 0x7f0713cf, ITEM_GAP = 0x7f0713ce,
                SELECTOR_PADDING = 0x7f0706be, KEY_SIZE = 0x7f070c8d, VALUE_SIZE = 0x7f070c90;
        private static final int SELECTOR_TO_SCALE_GAP = 0x7f0702b7;  // X9.X filter-style guide
        private static final int EDITOR_SHUTTER_SHIFT = 0x7f070711;  // L4.A preview transition
        private static final int PICKER_TYPE = 0x7f0b089a, STOCK_RESET = 213, DRAG_BAR = 0x7f0b0350;
        private static final int SCALE_HEIGHT = 0x7f07169a;
        private static final List<String> LOOK_KEYS = List.of(
                "film", "look", "lmt", "mono", "filter", "grain", "grain_size", "halation", "cce", "fxb");

        private final Activity activity;
        private final Context context;
        private final ClassLoader loader;
        private final String mode;
        private final SharedPreferences prefs;
        private final LayoutInflater inflater;
        private final List<View> items = new ArrayList<>();
        private final List<View> choiceViews = new ArrayList<>();
        private Object coordinator;
        private Object fragment;
        private boolean opening;
        private boolean panelTouch;
        private int degree;
        private View header;
        private View content;
        private View indicator;
        private TextView lookTab;
        private TextView paramsTab;
        private TextView whiteTab;
        private FrameLayout tabTrack;
        private ViewGroup fading;
        private HorizontalScrollView scroller;
        private LinearLayout strip;
        private FrameLayout control;
        private View currentScaleSlider;
        private FrameLayout styleContainer;
        private View parameterColumn;
        private AnyCamWhitePointView whitePanel;
        private int[] currentWhite = new int[WHITE_AXES.length];
        private boolean whiteActive;
        private boolean looks;
        private Choice selected;
        private List<Choice> shown = List.of();
        private boolean closed;
        // Preview restore state.
        private Object layoutManager;
        private Rect previewRect;
        private View previewFrame;
        private Object bottomActions;
        private Object actionPicker;
        private int oldPickerType;
        private boolean oldPickerEnabled;
        private View resetButton;
        private ViewGroup.LayoutParams oldPickerLayout;
        private View previewMask;
        private final Map<View, Integer> hiddenControls = new LinkedHashMap<>();

        ParameterPanel(Activity activity, String mode) {
            this.activity = activity;
            this.context = activity;
            this.loader = context.getClassLoader();
            this.mode = mode;
            prefs = prefs(context);
            inflater = LayoutInflater.from(context);
            looks = prefs.getBoolean(mode + ".panel_looks", false);
        }

        void requestOpen() {
            coordinator = ((java.util.Optional<?>) XposedHelpers.callStaticMethod(
                    XposedHelpers.findClass("T6.j0", loader), "a")).orElseThrow();
            if ((boolean) XposedHelpers.callMethod(coordinator, "d", BOTTOM_PANEL, FRAGMENT))
                throw new IllegalStateException("Filter editor is already open");
            opening = true;
            transact(1);
            activity.getWindow().getDecorView().postDelayed(() -> {
                if (panel == this && header == null) {
                    LeicaFlavor.log("ANYCAM_NATIVE_PARAMETER_PANEL_UNAVAILABLE fragment did not attach");
                    closeParameters(false);
                }
            }, 1200);
        }

        private void transact(int operation) {
            Object transaction = XposedHelpers.newInstance(XposedHelpers.findClass("i6.y", loader));
            XposedHelpers.callMethod(transaction, "h", BOTTOM_PANEL, FRAGMENT, operation);
            XposedHelpers.setObjectField(transaction, "c", XposedHelpers.newInstance(
                    XposedHelpers.findClass("i6.I", loader)));
            XposedHelpers.callMethod(coordinator, "h", transaction);
        }

        void attach(View stock) {
            opening = false;
            degree = readFragmentDegree(fragment);
            header = stock.findViewById(HEADER);
            content = stock.findViewById(CONTENT);
            FrameLayout style = stock.findViewById(STYLE_CONTAINER);
            if (header == null || content == null || style == null)
                throw new IllegalStateException("FragmentNewFilterStyle layout unavailable");
            header.setClickable(true);
            content.setClickable(true);
            styleContainer = style;
            style.setVisibility(View.VISIBLE);
            View card = stock.findViewById(COLOR_CARD);
            if (card != null) card.setVisibility(View.GONE);
            LinearLayout column = new LinearLayout(context);
            column.setOrientation(LinearLayout.VERTICAL);
            fading = selector();
            control = new FrameLayout(context);
            LinearLayout.LayoutParams selectorLayout = new LinearLayout.LayoutParams(-1, 0, 1f);
            selectorLayout.bottomMargin = 0;
            column.addView(fading, selectorLayout);
            column.addView(control, new LinearLayout.LayoutParams(-1, dimension(SCALE_HEIGHT)));
            column.setClipChildren(false);
            style.setClipChildren(false);
            ((ViewGroup) content).setClipChildren(false);
            control.setClipChildren(false);
            style.addView(column, new FrameLayout.LayoutParams(-1, -1));
            parameterColumn = column;
            currentWhite = whitePoint();
            whitePanel = new AnyCamWhitePointView(context, currentWhite, (next, save) -> {
                currentWhite = next.clone();
                PreviewColor.apply(activity, mode, currentWhite, true);
                if (save) {
                    SharedPreferences.Editor edit = prefs.edit();
                    for (int i = 0; i < WHITE_AXES.length; i++) edit.putInt(mode + "." + WHITE_AXES[i], next[i]);
                    edit.apply();
                    updateReset();
                }
            });
            whitePanel.setDegree(degree, false);
            PreviewColor.apply(activity, mode, currentWhite, true);
            whitePanel.setVisibility(View.GONE);
            style.addView(whitePanel, new FrameLayout.LayoutParams(-1, -1));
            setupHeader();
            showEditorControls();
            draw(false);
            header.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
                if (!closed && previewRect == null && previewFrame == null && b > t) liftPreview();
            });
            LeicaFlavor.log("ANYCAM_NATIVE_PARAMETER_PANEL " + mode);
        }

        int[] currentWhitePoint() {
            return currentWhite.clone();
        }

        void onProvideRotateItem(List<View> pending, int newDegree) {
            degree = newDegree;
            if (pending != null) {
                pending.addAll(items);
                if (whitePanel != null) whitePanel.collectRotateViews(pending);
            }
            updateSelectorGeometry();
            if (whitePanel != null) whitePanel.setDegree(newDegree, true);
            applyScaleDegree(currentScaleSlider, newDegree);
            updateChoiceRotation(true);
        }

        private void applyScaleDegree(View slider, int targetDegree) {
            if (slider == null) return;
            try {
                XposedHelpers.callMethod(slider, "setDegree", targetDegree);
            } catch (RuntimeException ignored) { }
        }

        private void updateSelectorGeometry() {
            if (items.isEmpty() || shown.size() != items.size()) return;
            int minWidth = context.getResources().getDimensionPixelSize(ITEM_WIDTH);
            boolean sideways = Math.abs(degree % 180) == 90;
            int maxWidth = sideways ? dp(64) : dp(120);
            for (int i = 0; i < items.size(); i++) {
                View item = items.get(i);
                Choice row = shown.get(i);
                TextView key = item.findViewById(KEY);
                TextView value = item.findViewById(VALUE);
                float text = key.getPaint().measureText(row.title);
                for (String label : row.labels) text = Math.max(text, value.getPaint().measureText(label));
                int cellWidth = Math.max(minWidth, Math.min(maxWidth, (int) Math.ceil(text) + dp(10)));
                ViewGroup.LayoutParams lp = item.getLayoutParams();
                if (lp != null && lp.width != cellWidth) {
                    lp.width = cellWidth;
                    item.setLayoutParams(lp);
                }
            }
            strip.post(this::fitSideways);
        }

        /**
         * Sideways, each cell turns about its own centre, so its longest label becomes a vertical
         * line. Shrink cells whose labels would run into the tab bar or the ruler.
         */
        private void fitSideways() {
            if (closed || items.isEmpty() || shown.size() != items.size()) return;
            boolean sideways = Math.abs(degree % 180) == 90;
            int avail = strip.getHeight() - dp(8);
            for (int i = 0; i < items.size(); i++) {
                View item = items.get(i);
                float scale = 1f;
                if (sideways && avail > 0) {
                    Choice row = shown.get(i);
                    TextView key = item.findViewById(KEY);
                    TextView value = item.findViewById(VALUE);
                    float need = key.getPaint().measureText(row.title);
                    for (String label : row.labels) need = Math.max(need, value.getPaint().measureText(label));
                    need += dp(4);
                    if (need > avail) scale = avail / need;
                }
                item.setPivotX(item.getWidth() / 2f);
                item.setPivotY(item.getHeight() / 2f);
                item.setScaleX(scale);
                item.setScaleY(scale);
            }
        }

        private void updateChoiceRotation(boolean animate) {
            // Same axis as the parameter cells: every choice turns about its own centre, and
            // sideways it is shrunk so its label fits the control row's height.
            boolean sideways = Math.abs(degree % 180) == 90;
            for (View v : choiceViews) {
                if (v == null) continue;
                float target = degree;
                float current = v.getRotation();
                // Turn the short way round, like the stock rotate animator.
                while (target - current > 180) target -= 360;
                while (target - current < -180) target += 360;
                float scale = 1f;
                if (sideways && v.getWidth() > 0) {
                    float avail = dp(58);
                    if (v.getWidth() > avail) scale = avail / v.getWidth();
                }
                if (animate) v.animate().rotation(target).scaleX(scale).scaleY(scale).setDuration(220).start();
                else {
                    v.animate().cancel();
                    v.setRotation(target);
                    v.setScaleX(scale);
                    v.setScaleY(scale);
                }
            }
        }

        void close(boolean animate) {
            if (closed) return;
            release(animate);
            if (coordinator != null &&
                    (boolean) XposedHelpers.callMethod(coordinator, "d", BOTTOM_PANEL, FRAGMENT)) {
                if (animate && header != null && header.isAttachedToWindow()) {
                    // Like stock filter details, Back returns to the picker after the editor leaves container 7.
                    header.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
                        @Override public void onViewAttachedToWindow(View view) {}

                        @Override public void onViewDetachedFromWindow(View view) {
                            view.removeOnAttachStateChangeListener(this);
                            activity.getWindow().getDecorView().post(() -> {
                                View picker = activity.findViewById(PICKER_ACTION);
                                if (panel == null && picker != null && picker.isShown() && activity.hasWindowFocus()
                                        && enabled(context)) picker.performClick();
                            });
                        }
                    });
                }
                transact(3);
            }
        }

        void release(boolean animate) {
            closed = true;
            panelTouch = false;
            PreviewColor.sync(activity);
            restorePreview(animate);
            if (actionPicker != null) {
                resetButton.setEnabled(oldPickerEnabled);
                if (oldPickerLayout != null) resetButton.setLayoutParams(oldPickerLayout);
                bindBottomPicker(oldPickerType);
                actionPicker = null;
            }
            if (bottomActions != null) XposedHelpers.callMethod(bottomActions, "Wr", 0f);
            hiddenControls.forEach(View::setVisibility);
        }

        private void showEditorControls() {
            int menu = context.getResources().getIdentifier("menu_indicator", "id", context.getPackageName());
            for (int id : new int[]{MODE_SELECTOR, BOTTOM_ZOOM, BOTTOM_TIPS, EV_TIP, menu, DRAG_BAR}) {
                View view = activity.findViewById(id);
                if (view == null) continue;
                hiddenControls.put(view, view.getVisibility());
                view.setVisibility(View.INVISIBLE);
            }
            // Same bottom-action protocol and offset that FragmentFilterCard uses as the preview rises.
            bottomActions = ((java.util.Optional<?>) XposedHelpers.callStaticMethod(
                    XposedHelpers.findClass("T6.d", loader), "a")).orElse(null);
            if (bottomActions != null) {
                XposedHelpers.callMethod(bottomActions, "Wr", (float) dimension(EDITOR_SHUTTER_SHIFT));
                Object picker = XposedHelpers.getObjectField(bottomActions, "f");
                View button = (View) XposedHelpers.getObjectField(picker, "a");
                if (button.getTag(PICKER_TYPE) instanceof Integer type) {
                    actionPicker = picker;
                    resetButton = button;
                    oldPickerType = type;
                    oldPickerEnabled = button.isEnabled();
                    bindBottomPicker(STOCK_RESET);
                    sizeResetPicker();
                }
            }
        }

        private void bindBottomPicker(int type) {
            XposedHelpers.callMethod(actionPicker, "d", null, false, type, false, bottomActions,
                    XposedHelpers.getIntField(bottomActions, "mCurrentMode"));
        }

        private void sizeResetPicker() {
            oldPickerLayout = resetButton.getLayoutParams();
            Object layout = XposedHelpers.getObjectField(bottomActions, "b");
            Map<?, ?> items = (Map<?, ?>) XposedHelpers.getObjectField(layout, "c");
            Object pickerLayout = items.get(XposedHelpers.findClass("A4.B1", loader).hashCode());
            if (pickerLayout != null) {
                int screen = (int) XposedHelpers.callMethod(layout, "a");
                resetButton.setLayoutParams((ViewGroup.LayoutParams) XposedHelpers.callMethod(
                        pickerLayout, "c", context, screen, false));
            }
        }

        boolean ownsTouch(MotionEvent event) {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                float x = event.getRawX(), y = event.getRawY();
                View shutter = activity.findViewById(SHUTTER);
                panelTouch = !contains(shutter, x, y)
                        && (contains(header, x, y) || contains(content, x, y));
            }
            boolean owned = panelTouch;
            if (action == MotionEvent.ACTION_CANCEL || action == MotionEvent.ACTION_UP) panelTouch = false;
            return owned;
        }

        private static boolean contains(View view, float x, float y) {
            if (view == null || !view.isShown()) return false;
            Rect bounds = new Rect();
            int[] location = new int[2];
            view.getLocationOnScreen(location);
            bounds.set(location[0], location[1], location[0] + view.getWidth(), location[1] + view.getHeight());
            return bounds.contains((int) x, (int) y);
        }

        private void setupHeader() {
            ImageView close = header.findViewById(CLOSE);
            ImageView add = header.findViewById(ADD);
            indicator = header.findViewById(INDICATOR);
            lookTab = header.findViewById(LOOK_TAB);
            paramsTab = header.findViewById(PARAM_TAB);
            ViewGroup bar = header.findViewById(TAB_BAR);
            int indicatorHeight = indicator.getLayoutParams().height;
            ViewGroup.LayoutParams barSize = bar.getLayoutParams();
            barSize.width = dp(180);
            bar.setLayoutParams(barSize);
            bar.removeAllViews();
            tabTrack = new FrameLayout(context);
            bar.addView(tabTrack, new ViewGroup.LayoutParams(-1, -1));
            int inset = dimension(TAB_INSET);
            tabTrack.addView(indicator, new FrameLayout.LayoutParams(dp(60) - 2 * inset, indicatorHeight,
                    Gravity.LEFT | Gravity.CENTER_VERTICAL));
            LinearLayout captions = new LinearLayout(context);
            tabTrack.addView(captions, new FrameLayout.LayoutParams(-1, -1));
            whiteTab = new TextView(context);
            whiteTab.setText("色调");
            whiteTab.setTextColor(paramsTab.getTextColors());
            whiteTab.setTextSize(TypedValue.COMPLEX_UNIT_PX, paramsTab.getTextSize());
            whiteTab.setTypeface(paramsTab.getTypeface());
            for (TextView tab : new TextView[]{lookTab, paramsTab, whiteTab}) {
                // Stock's two labels have opposing insets for its asymmetric two-tab layout.
                tab.setGravity(Gravity.CENTER);
                tab.setPaddingRelative(0, 0, 0, 0);
                tab.setIncludeFontPadding(false);
                captions.addView(tab, new LinearLayout.LayoutParams(0, -1, 1));
            }
            close.setContentDescription("关闭模拟设置");
            close.setOnClickListener(v -> back());
            add.setVisibility(View.INVISIBLE);
            lookTab.setText("滤镜");
            paramsTab.setText("参数");
            boolean hasLooks = !tabRows(true).isEmpty();
            boolean hasParams = !tabRows(false).isEmpty();
            lookTab.setEnabled(hasLooks);
            lookTab.setAlpha(hasLooks ? 1f : 0.35f);
            paramsTab.setEnabled(hasParams);
            paramsTab.setAlpha(hasParams ? 1f : 0.35f);
            lookTab.setOnClickListener(v -> setTab(true));
            paramsTab.setOnClickListener(v -> setTab(false));
            whiteTab.setOnClickListener(v -> {
                whiteActive = true;
                parameterColumn.setVisibility(View.GONE);
                whitePanel.setVisibility(View.VISIBLE);
                moveIndicator(true);
                updateReset();
                AnyCamWhitePointGuideDialog.showIfFirstUse(context, prefs);
            });
        }

        private void setTab(boolean next) {
            if ((!whiteActive && looks == next) || tabRows(next).isEmpty()) return;
            whiteActive = false;
            whitePanel.setVisibility(View.GONE);
            parameterColumn.setVisibility(View.VISIBLE);
            looks = next;
            selected = null;
            prefs.edit().putBoolean(mode + ".panel_looks", looks).apply();
            draw(true);
        }

        /** R4.n0.ht(): the pill rests one inset inside either end of the tab bar. */
        private void moveIndicator(boolean animate) {
            View bar = tabTrack;
            TextView activeTab = whiteActive ? whiteTab : looks ? lookTab : paramsTab;
            if (bar.getWidth() == 0 || indicator.getWidth() == 0 || activeTab.getWidth() == 0) {
                bar.post(() -> { if (!closed) moveIndicator(false); });
                return;
            }
            int width = activeTab.getWidth() - 2 * dimension(TAB_INSET);
            if (indicator.getLayoutParams().width != width) {
                ViewGroup.LayoutParams layout = indicator.getLayoutParams();
                layout.width = width;
                indicator.setLayoutParams(layout);
            }
            int tab = whiteActive ? 2 : looks ? 0 : 1;
            float x = activeTab.getLeft() + (activeTab.getWidth() - width) / 2f - indicator.getLeft();
            lookTab.setSelected(tab == 0);
            paramsTab.setSelected(tab == 1);
            whiteTab.setSelected(tab == 2);
            indicator.animate().cancel();
            if (animate) indicator.animate().translationX(x).setDuration(200).start();
            else indicator.setTranslationX(x);
        }

        private List<Choice> tabRows(boolean look) {
            List<Choice> rows = new ArrayList<>();
            for (Choice row : choices(mode)) if (LOOK_KEYS.contains(row.key) == look) rows.add(row);
            return rows;
        }

        private void draw(boolean animateTab) {
            if (tabRows(looks).isEmpty()) looks = !looks;
            shown = tabRows(looks);
            if (selected == null || shown.stream().noneMatch(row -> row.key.equals(selected.key))) {
                selected = shown.stream().filter(row -> active(row, mode, prefs)).findFirst().orElse(shown.get(0));
            }
            moveIndicator(animateTab);
            strip.removeAllViews();
            items.clear();
            int width = context.getResources().getDimensionPixelSize(ITEM_WIDTH);
            int gap = context.getResources().getDimensionPixelSize(ITEM_GAP);
            boolean sideways = Math.abs(degree % 180) == 90;
            int maxWidth = sideways ? dp(64) : dp(120);
            for (int i = 0; i < shown.size(); i++) {
                Choice row = shown.get(i);
                View item = inflater.inflate(PARAMETER_ITEM, strip, false);
                item.setOnClickListener(v -> select(row, v));
                item.setRotation(degree);
                items.add(item);
                styleItem(item, row);
                TextView key = item.findViewById(KEY);
                TextView value = item.findViewById(VALUE);
                float text = key.getPaint().measureText(row.title);
                for (String label : row.labels) text = Math.max(text, value.getPaint().measureText(label));
                int cellWidth = Math.max(width, Math.min(maxWidth, (int) Math.ceil(text) + dp(10)));
                LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(cellWidth, -1);
                if (i != shown.size() - 1) layout.setMarginEnd(gap);
                strip.addView(item, layout);
            }
            updateReset();
            drawControl();
            strip.post(() -> { if (!closed) { center(false); fitSideways(); } });
        }

        /** X9.d0.xt(): selected key and value take the theme accent, the rest stay white. */
        private void styleItem(View item, Choice row) {
            TextView key = item.findViewById(KEY);
            TextView value = item.findViewById(VALUE);
            Resources res = context.getResources();
            key.setTextSize(TypedValue.COMPLEX_UNIT_PX, res.getDimensionPixelSize(KEY_SIZE));
            value.setTextSize(TypedValue.COMPLEX_UNIT_PX, res.getDimensionPixelSize(VALUE_SIZE));
            key.setSingleLine(true);
            key.setEllipsize(TextUtils.TruncateAt.END);
            key.setGravity(Gravity.CENTER);
            if (key.getLayoutParams() instanceof LinearLayout.LayoutParams keyLayout) {
                keyLayout.width = ViewGroup.LayoutParams.MATCH_PARENT;
                keyLayout.gravity = Gravity.CENTER_HORIZONTAL;
                key.setLayoutParams(keyLayout);
            }
            value.setSingleLine(true);
            value.setEllipsize(TextUtils.TruncateAt.END);
            value.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams valueLayout = (LinearLayout.LayoutParams) value.getLayoutParams();
            valueLayout.width = ViewGroup.LayoutParams.MATCH_PARENT;
            valueLayout.gravity = Gravity.CENTER_HORIZONTAL;
            value.setLayoutParams(valueLayout);
            try {
                XposedHelpers.callMethod(key, "setStrokeEnabled", true);
                XposedHelpers.callMethod(value, "setStrokeEnabled", true);
            } catch (RuntimeException ignored) { /* Plain TextView on unexpected layouts. */ }
            boolean on = row.key.equals(selected.key);
            int selectedValue = row.selected(prefs, mode);
            boolean offValue = "mono".equals(row.key) && selectedValue == 0;
            key.setText(row.title);
            value.setText(row.labels[selectedValue]);
            key.setSelected(on);
            key.setTextColor(on ? accent() : Color.WHITE);
            value.setTextColor((on && !offValue) ? accent() : Color.WHITE);
            boolean usable = active(row, mode, prefs);
            item.setEnabled(usable);
            item.setAlpha(usable ? 1f : 0.35f);
            item.setContentDescription(row.title + " " + value.getText());
        }

        private int accent() {
            try {
                return (int) XposedHelpers.callStaticMethod(
                        XposedHelpers.findClass("com.android.camera.data.data.x", loader), "B");
            } catch (RuntimeException | LinkageError error) {
                return 0xFFE3B341;
            }
        }

        private void select(Choice row, View item) {
            if (row.key.equals(selected.key) || !active(row, mode, prefs)) return;
            selected = row;
            item.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
            for (int i = 0; i < items.size(); i++) styleItem(items.get(i), shown.get(i));
            drawControl();
            center(true);
        }

        private ViewGroup selector() {
            scroller = new HorizontalScrollView(context);
            scroller.setHorizontalScrollBarEnabled(false);
            scroller.setOverScrollMode(View.OVER_SCROLL_NEVER);
            scroller.setFillViewport(true);
            scroller.setClipChildren(false);
            scroller.setClipToPadding(false);
            scroller.setOnTouchListener((v, event) -> {
                if (event.getActionMasked() == MotionEvent.ACTION_DOWN) v.getParent().requestDisallowInterceptTouchEvent(true);
                return false;
            });
            strip = new LinearLayout(context);
            strip.setOrientation(LinearLayout.HORIZONTAL);
            strip.setGravity(Gravity.CENTER_HORIZONTAL | Gravity.BOTTOM);
            int padding = context.getResources().getDimensionPixelSize(SELECTOR_PADDING);
            strip.setPaddingRelative(padding, 0, padding, 0);
            strip.setClipToPadding(false);
            strip.setClipChildren(false);
            scroller.addView(strip, new FrameLayout.LayoutParams(-2, -1));
            ViewGroup frame;
            try {
                frame = (ViewGroup) XposedHelpers.newInstance(
                        XposedHelpers.findClass("com.android.camera.ui.SideFadingLayout", loader), context);
                Resources res = context.getResources();
                float edge = (res.getDimensionPixelSize(ITEM_WIDTH) + res.getDimensionPixelSize(ITEM_GAP)) * 1.5f;
                Class<?> fade = XposedHelpers.findClass("K8.g", loader);
                Object colors = XposedHelpers.getStaticObjectField(fade, "a");
                Object stops = XposedHelpers.getStaticObjectField(fade, "b");
                Object styleValue = XposedHelpers.callStaticMethod(XposedHelpers.findClass("com.android.camera.ui.g$b", loader),
                        "b", edge, colors, stops, edge, colors, stops);
                XposedHelpers.callMethod(frame, "setStyle", styleValue);
                scroller.setOnScrollChangeListener((v, x, y, oldX, oldY) -> updateFading());
                scroller.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> updateFading());
            } catch (RuntimeException | LinkageError error) {
                frame = new FrameLayout(context);
            }
            frame.setClipChildren(false);
            frame.addView(scroller, new FrameLayout.LayoutParams(-1, -1));
            return frame;
        }

        /** X9.X.It(): fade only the edges that still hide selector items. */
        private void updateFading() {
            View child = scroller.getChildAt(0);
            if (child == null) return;
            int range = child.getWidth() - scroller.getWidth();
            int side = 5;
            if (range > 0) {
                int padding = context.getResources().getDimensionPixelSize(SELECTOR_PADDING);
                int x = scroller.getScrollX();
                side = (x <= padding ? 1 : 0) | (x >= range - padding ? 4 : 0);
            }
            try { XposedHelpers.callMethod(fading, "setIgnoreSide", side); }
            catch (RuntimeException ignored) { /* Plain frame fallback. */ }
        }

        private void center(boolean smooth) {
            int index = shown.indexOf(selected);
            if (index < 0 || index >= strip.getChildCount()) return;
            View item = strip.getChildAt(index);
            int range = strip.getWidth() - scroller.getWidth();
            if (range <= 0) return;
            int x = Math.max(0, Math.min(range, item.getLeft() + item.getWidth() / 2 - scroller.getWidth() / 2));
            if (smooth) scroller.smoothScrollTo(x, 0);
            else scroller.scrollTo(x, 0);
        }

        private void drawControl() {
            control.removeAllViews();
            choiceViews.clear();
            currentScaleSlider = null;
            Choice row = selected;
            if (!usesChoices(row)) {
                nativeScale(row);
            } else {
                discreteChoices(row);
            }
        }

        /**
         * Unified stock-style horizontal choice list for all discrete filter/parameter settings:
         * identical font size and padding for selected and unselected items, stock theme accent
         * indicator bar below the active item, consistent spacing, and no text truncation.
         */
        private void discreteChoices(Choice row) {
            HorizontalScrollView choiceScroller = new HorizontalScrollView(context);
            choiceScroller.setHorizontalScrollBarEnabled(false);
            choiceScroller.setOverScrollMode(View.OVER_SCROLL_NEVER);
            choiceScroller.setFillViewport(true);
            choiceScroller.setClipChildren(false);
            choiceScroller.setClipToPadding(false);
            choiceScroller.setOnTouchListener((v, event) -> {
                if (event.getActionMasked() == MotionEvent.ACTION_DOWN) v.getParent().requestDisallowInterceptTouchEvent(true);
                return false;
            });
            LinearLayout itemStrip = new LinearLayout(context);
            itemStrip.setOrientation(LinearLayout.HORIZONTAL);
            itemStrip.setGravity(Gravity.CENTER);
            itemStrip.setClipChildren(false);
            itemStrip.setClipToPadding(false);
            int sidePad = dp(16);
            itemStrip.setPaddingRelative(sidePad, 0, sidePad, 0);

            int accentColor = accent();
            int current = row.selected(prefs, mode);
            List<LinearLayout> itemBoxes = new ArrayList<>(row.labels.length);
            List<TextView> itemLabels = new ArrayList<>(row.labels.length);
            List<View> itemIndicators = new ArrayList<>(row.labels.length);

            for (int i = 0; i < row.labels.length; i++) {
                if (row.groups != null && (i == 0 || !row.groups[i].equals(row.groups[i - 1]))) {
                    if (i > 0) {
                        View divider = new View(context);
                        divider.setBackgroundColor(0x33FFFFFF);
                        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(Math.max(1, dp(1)), dp(14));
                        dlp.setMarginStart(dp(6));
                        dlp.setMarginEnd(dp(6));
                        itemStrip.addView(divider, dlp);
                    }
                    TextView groupTag = new TextView(context);
                    groupTag.setText(row.groups[i]);
                    groupTag.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10.5f);
                    if (paramsTab != null) groupTag.setTypeface(paramsTab.getTypeface());
                    groupTag.setIncludeFontPadding(false);
                    groupTag.setSingleLine(true);
                    groupTag.setTextColor(0x80FFFFFF);
                    groupTag.setGravity(Gravity.CENTER);
                    groupTag.setPadding(dp(4), 0, dp(6), 0);
                    itemStrip.addView(groupTag, new LinearLayout.LayoutParams(-2, dp(42)));
                    choiceViews.add(groupTag);
                }

                int index = i;
                boolean on = i == current;

                LinearLayout itemBox = new LinearLayout(context);
                itemBox.setOrientation(LinearLayout.VERTICAL);
                itemBox.setGravity(Gravity.CENTER);
                itemBox.setPadding(dp(12), dp(5), dp(12), dp(4));

                TextView label = new TextView(context);
                label.setText(row.labels[i]);
                // Keep exact same text size, typeface and metrics for selected and unselected items.
                label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
                if (paramsTab != null) label.setTypeface(paramsTab.getTypeface());
                label.setIncludeFontPadding(false);
                label.setSingleLine(true);
                label.setEllipsize(null);
                label.setGravity(Gravity.CENTER);
                label.setShadowLayer(dpf(2f), 0f, dpf(1f), 0x80000000);
                itemBox.addView(label, new LinearLayout.LayoutParams(-2, -2));

                View indicatorBar = new View(context);
                GradientDrawable barBg = new GradientDrawable();
                barBg.setColor(accentColor);
                barBg.setCornerRadius(dpf(1.5f));
                indicatorBar.setBackground(barBg);
                LinearLayout.LayoutParams indLp = new LinearLayout.LayoutParams(dp(16), Math.max(2, dp(2.5f)));
                indLp.topMargin = dp(4);
                itemBox.addView(indicatorBar, indLp);

                styleChoiceItem(itemBox, label, indicatorBar, on, accentColor);

                itemBox.setOnClickListener(v -> {
                    v.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
                    changed(row, index);
                    int activeIdx = row.selected(prefs, mode);
                    for (int j = 0; j < itemBoxes.size(); j++) {
                        styleChoiceItem(itemBoxes.get(j), itemLabels.get(j), itemIndicators.get(j),
                                j == activeIdx, accentColor);
                    }
                    scrollChoiceToCenter(choiceScroller, itemStrip, itemBoxes.get(activeIdx), true);
                });

                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, dp(42));
                if (i != row.labels.length - 1) lp.setMarginEnd(dp(4));
                itemStrip.addView(itemBox, lp);
                itemBoxes.add(itemBox);
                itemLabels.add(label);
                itemIndicators.add(indicatorBar);
                choiceViews.add(itemBox);
            }

            choiceScroller.addView(itemStrip, new FrameLayout.LayoutParams(-2, -1));
            ViewGroup frame;
            try {
                frame = (ViewGroup) XposedHelpers.newInstance(
                        XposedHelpers.findClass("com.android.camera.ui.SideFadingLayout", loader), context);
                Class<?> fade = XposedHelpers.findClass("K8.g", loader);
                Object colors = XposedHelpers.getStaticObjectField(fade, "a");
                Object stops = XposedHelpers.getStaticObjectField(fade, "b");
                Object styleValue = XposedHelpers.callStaticMethod(XposedHelpers.findClass("com.android.camera.ui.g$b", loader),
                        "b", (float) dp(24), colors, stops, (float) dp(24), colors, stops);
                XposedHelpers.callMethod(frame, "setStyle", styleValue);
                ViewGroup fadingFrame = frame;
                Runnable updateEdges = () -> {
                    int range = itemStrip.getWidth() - choiceScroller.getWidth();
                    int side = 5;
                    if (range > 0) {
                        int x = choiceScroller.getScrollX();
                        side = (x <= sidePad ? 1 : 0) | (x >= range - sidePad ? 4 : 0);
                    }
                    try { XposedHelpers.callMethod(fadingFrame, "setIgnoreSide", side); }
                    catch (RuntimeException ignored) { }
                };
                choiceScroller.setOnScrollChangeListener((v, x, y, ox, oy) -> updateEdges.run());
                choiceScroller.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> updateEdges.run());
            } catch (RuntimeException | LinkageError error) {
                frame = new FrameLayout(context);
            }
            frame.setClipChildren(false);
            frame.addView(choiceScroller, new FrameLayout.LayoutParams(-1, -1));
            control.addView(frame, new FrameLayout.LayoutParams(-1, dp(46), Gravity.CENTER));
            updateChoiceRotation(false);
            choiceScroller.post(() -> {
                if (!closed) updateChoiceRotation(false);
                if (closed || current < 0 || current >= itemBoxes.size()) return;
                scrollChoiceToCenter(choiceScroller, itemStrip, itemBoxes.get(current), false);
            });
        }

        private void styleChoiceItem(LinearLayout box, TextView label, View indicatorBar, boolean on, int accentColor) {
            label.setTextColor(on ? accentColor : 0xCCFFFFFF);
            indicatorBar.setVisibility(on ? View.VISIBLE : View.INVISIBLE);
            // The stock Leica selected-chip drawable (same corner curvature as the stock filter
            // chips); its own padding is overridden below so the label does not shrink.
            if (on) box.setBackgroundResource(0x7f08015a);
            else box.setBackground(null);
            // Restore uniform padding in case any theme drawable mutated it.
            box.setPadding(dp(12), dp(5), dp(12), dp(4));
        }

        private void scrollChoiceToCenter(HorizontalScrollView scrollerView, LinearLayout stripView, View target, boolean smooth) {
            int range = stripView.getWidth() - scrollerView.getWidth();
            if (range <= 0 || target == null) return;
            int x = Math.max(0, Math.min(range, target.getLeft() + target.getWidth() / 2 - scrollerView.getWidth() / 2));
            if (smooth) scrollerView.smoothScrollTo(x, 0);
            else scrollerView.scrollTo(x, 0);
        }

        private void back() {
            closeParameters(true);
        }

        private boolean usesChoices(Choice row) {
            return switch (row.key) {
                case "wb", "film", "look", "lmt", "dr", "mono", "grain", "grain_size", "cce", "fxb",
                        "medium", "push", "expired", "filter", "halation" -> true;
                case "contrast", "saturation" -> "m10r".equals(mode);
                default -> false;
            };
        }

        /** Native TickSeekbarDecoration + O9.e, with AnyCam as the value source. */
        private void nativeScale(Choice row) {
            Object theme = XposedHelpers.getStaticObjectField(XposedHelpers.findClass("s9.a", loader), "a");
            int layout = (int) XposedHelpers.callMethod(XposedHelpers.callMethod(theme, "q"), "i");
            Object wrapper = XposedHelpers.newInstance(XposedHelpers.findClass("com.android.camera.ui.i", loader), context, layout);
            View slider = (View) XposedHelpers.getObjectField(wrapper, "c");
            int index = row.selected(prefs, mode);
            Class<?> adapterClass = XposedHelpers.findClass("O9.e", loader);
            Object adapter = XposedHelpers.newInstance(adapterClass, context, row.labels[index], (Object) null);
            Object config = newScaleConfig(XposedHelpers.findClass("L8.j", loader));
            XposedHelpers.setObjectField(config, "b", 0);
            XposedHelpers.setObjectField(config, "d", 0);
            XposedHelpers.setObjectField(config, "e", 0);
            XposedHelpers.callMethod(wrapper, "b", adapter);
            try {
                Object horizontal = XposedHelpers.getStaticObjectField(XposedHelpers.findClass("com.android.camera.ui.a$b", loader), "a");
                XposedHelpers.callMethod(wrapper, "c", horizontal);
            } catch (RuntimeException ignored) { }
            XposedHelpers.callMethod(adapter, "f", config, new ArrayList<>(List.of(row.labels)), row.labels[row.defaultIndex]);
            if (row.majorTicks != null) {
                List<Integer> major = new ArrayList<>(row.majorTicks.length);
                for (int tick : row.majorTicks) major.add(tick);
                XposedHelpers.setObjectField(adapter, "r", major);
            }
            if (row.labels.length <= 9) {
                Object seekConfig = XposedHelpers.getObjectField(adapter, "a");
                if (seekConfig != null) {
                    XposedHelpers.setObjectField(seekConfig, "e", (float) (row.labels.length <= 5 ? dp(38) : dp(26)));
                    XposedHelpers.callMethod(slider, "d");
                }
            }
            // Each AnyCam tick is a distinct option, including the ones next to the default.
            XposedHelpers.setObjectField(adapter, "t", null);
            XposedHelpers.callMethod(wrapper, "d", (float) index);
            XposedHelpers.callMethod(wrapper, "a", row.title);
            Class<?> listener = XposedHelpers.findClass("micamx.compat.ui.widget.seekbar.a$a", loader);
            Object original = XposedHelpers.callMethod(slider, "getOnSeekBarChangeListener");
            Object handler = Proxy.newProxyInstance(loader, new Class<?>[]{listener}, (proxy, method, args) -> {
                if (method.getDeclaringClass() == Object.class) {
                    return switch (method.getName()) {
                        case "equals" -> proxy == args[0];
                        case "hashCode" -> System.identityHashCode(proxy);
                        default -> "AnyCamScaleListener";
                    };
                }
                if ("b".equals(method.getName()) && Boolean.TRUE.equals(args[2])) {
                    int value = Math.max(0, Math.min(row.labels.length - 1, (int) args[1]));
                    // Preserve native drawing and route persistence to the current simulation.
                    Object result = invokeListener(original, method, new Object[]{args[0], args[1], false});
                    changed(row, value);
                    return result;
                }
                return invokeListener(original, method, args);
            });
            XposedHelpers.callMethod(slider, "setOnSeekBarChangeListener", handler);
            if (slider.getParent() instanceof ViewGroup parent) parent.removeView(slider);
            currentScaleSlider = slider;
            applyScaleDegree(slider, degree);
            control.addView(slider, new FrameLayout.LayoutParams(-1, dimension(SCALE_HEIGHT), Gravity.TOP));
        }

        private static Object invokeListener(Object listener, Method method, Object[] args) throws Throwable {
            try { return method.invoke(listener, args); }
            catch (InvocationTargetException failure) { throw failure.getCause(); }
        }

        private static Object newScaleConfig(Class<?> type) {
            try {
                return XposedHelpers.newInstance(type);
            } catch (RuntimeException noConstructor) {
                // The signed camera has no callable constructor on this field-only R8 class.
                try {
                    Class<?> unsafe = Class.forName("sun.misc.Unsafe");
                    Field singleton = unsafe.getDeclaredField("theUnsafe");
                    singleton.setAccessible(true);
                    return unsafe.getMethod("allocateInstance", Class.class).invoke(singleton.get(null), type);
                } catch (ReflectiveOperationException failure) {
                    throw new IllegalStateException("Cannot allocate the camera's scale configuration", failure);
                }
            }
        }

        private void changed(Choice row, int index) {
            if (closed || !enabled(context) || row.selected(prefs, mode) == index) return;
            prefs.edit().putInt(mode + "." + row.key, index).apply();
            for (int i = 0; i < items.size(); i++) styleItem(items.get(i), shown.get(i));
            updateReset();
            PreviewColor.apply(activity, mode, currentWhite, true);
        }

        private boolean customised() {
            if (whiteActive) {
                for (int axis : currentWhite) if (axis != 0) return true;
                for (int axis : whitePoint()) if (axis != 0) return true;
                return false;
            }
            for (Choice row : choices(mode)) if (row.selected(prefs, mode) != row.defaultIndex) return true;
            return false;
        }

        private int[] whitePoint() {
            int[] axes = new int[WHITE_AXES.length];
            for (int i = 0; i < axes.length; i++) axes[i] = clampWhite(prefs.getInt(mode + "." + WHITE_AXES[i], 0));
            return axes;
        }

        private void updateReset() {
            if (actionPicker != null) XposedHelpers.callMethod(actionPicker, "j", customised());
        }

        private void resetAll() {
            if (!customised()) return;
            SharedPreferences.Editor edit = prefs.edit();
            if (whiteActive) {
                whitePanel.animateResetToOrigin();
                return;
            }
            for (Choice row : choices(mode)) edit.remove(mode + "." + row.key);
            edit.apply();
            draw(false);
            PreviewColor.apply(activity, mode, currentWhite, true);
        }

        private void attachPreviewMask(Rect lifted) {
            View host = activity.findViewById(PREVIEW_FRAME);
            if (!(host instanceof FrameLayout frame)) return;
            // FragmentFilterCard's mask defines the rounded opening around the live stream.
            View mask = (View) XposedHelpers.newInstance(XposedHelpers.findClass("L4.I", loader), context);
            Rect bounds = (Rect) XposedHelpers.getObjectField(mask, "g");
            bounds.set(0, 0, lifted.width(), lifted.height());
            XposedHelpers.callMethod(mask, "a", 1f, false);
            // In the native pager this margin is painted by the adjacent masks.
            XposedHelpers.setObjectField(mask, "i", 0);
            RectF opening = (RectF) XposedHelpers.getObjectField(mask, "h");
            opening.offset(lifted.left, lifted.top);
            FrameLayout.LayoutParams layout = new FrameLayout.LayoutParams(-1, -1, Gravity.TOP);
            frame.addView(mask, layout);
            previewMask = mask;
        }

        // ---- Preview lift (L4.A.S8 / Z2.f.j) ----

        private void liftPreview() {
            View preview = activity.findViewById(PREVIEW_SURFACE);
            if (preview == null || preview.getWidth() == 0) return;
            ViewGroup decor = (ViewGroup) activity.getWindow().getDecorView();
            int[] xy = new int[2];
            // The panel is still translating in when it first lays out. Use its settled
            // layout coordinates, as the stock filter-card transition does.
            Rect headerLayout = new Rect();
            decor.offsetDescendantRectToMyCoords(header, headerLayout);
            decor.getLocationInWindow(xy);
            int panelTop = headerLayout.top + xy[1];
            preview.getLocationInWindow(xy);
            Rect base = new Rect(xy[0], xy[1], xy[0] + preview.getWidth(), xy[1] + preview.getHeight());
            int lift = Math.max(0, Math.min(base.bottom - panelTop, base.top));
            if (lift == 0) return;
            try {
                Object model = XposedHelpers.callMethod(activity, "Js");
                Object manager = model == null ? null : XposedHelpers.getObjectField(model, "m");
                if (manager != null) {
                    Rect lifted = new Rect(base);
                    lifted.offset(0, -lift);
                    XposedHelpers.callMethod(manager, "j", lifted, true);
                    layoutManager = manager;
                    previewRect = base;
                    try {
                        attachPreviewMask(lifted);
                    } catch (RuntimeException | LinkageError failure) {
                        LeicaFlavor.log("ANYCAM_NATIVE_PREVIEW_MASK_UNAVAILABLE " + failure);
                    }
                    return;
                }
            } catch (RuntimeException | LinkageError error) {
                LeicaFlavor.log("ANYCAM_PREVIEW_LAYOUT_UNAVAILABLE " + error);
            }
            // Devices without CamLayoutAnimationMgr keep a fixed render rect: move the preview frame.
            View frame = activity.findViewById(PREVIEW_FRAME);
            if (frame == null) return;
            previewFrame = frame;
            frame.animate().cancel();
            frame.animate().translationY(-lift).setDuration(250).setInterpolator(new DecelerateInterpolator()).start();
        }

        private void restorePreview(boolean animate) {
            if (previewMask != null && previewMask.getParent() instanceof ViewGroup parent) parent.removeView(previewMask);
            if (layoutManager != null && previewRect != null) {
                try { XposedHelpers.callMethod(layoutManager, "j", previewRect, animate); }
                catch (RuntimeException | LinkageError error) { LeicaFlavor.log("ANYCAM_PREVIEW_RESTORE_UNAVAILABLE " + error); }
            }
            if (previewFrame != null) {
                previewFrame.animate().cancel();
                if (animate) previewFrame.animate().translationY(0f).setDuration(200).start();
                else previewFrame.setTranslationY(0f);
            }
            layoutManager = null;
            previewFrame = null;
        }

        private int dimension(int id) { return context.getResources().getDimensionPixelSize(id); }
        private int dp(int value) { return Math.round(value * context.getResources().getDisplayMetrics().density); }
        private int dp(float value) { return Math.round(value * context.getResources().getDisplayMetrics().density); }
        private float dpf(float value) { return value * context.getResources().getDisplayMetrics().density; }
    }

    private static void showChoices(Context context, String title, String[] labels, int checked,
                                    DialogInterface.OnClickListener selected) {
        Class<?> builderClass = XposedHelpers.findClass("miuix.appcompat.app.j$a", context.getClassLoader());
        Object builder = XposedHelpers.newInstance(builderClass, context);
        XposedHelpers.callMethod(builder, "D", title);
        DialogInterface.OnClickListener onClick = (dialog, index) -> { dialog.dismiss(); selected.onClick(dialog, index); };
        if (checked < 0) XposedHelpers.callMethod(builder, "m", labels, onClick);
        else XposedHelpers.callMethod(builder, "B", labels, checked, onClick);
        XposedHelpers.callMethod(builder, "F");
    }

    private static void installCapture(ClassLoader loader) {
        XposedBridge.hookAllMethods(XposedHelpers.findClass("android.hardware.camera2.impl.CameraDeviceImpl", null),
                "submitCaptureRequest", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.args.length == 0 || !(p.args[0] instanceof List<?> requests)
                        || Boolean.TRUE.equals(p.args[p.args.length - 1])) return;
                Context context = application();
                if (context == null || !enabled(context)) return;
                for (Object item : requests) {
                    if (!(item instanceof CaptureRequest request)) continue;
                    Integer intent = request.get(CaptureRequest.CONTROL_CAPTURE_INTENT);
                    if (intent == null || (intent != 2 && intent != 5)) continue;
                    Byte legend;
                    try { legend = request.get(new CaptureRequest.Key<>("com.xiaomi.sessionparams.legendMode", Byte.class)); }
                    catch (RuntimeException missing) { return; }
                    if (legend == null || (legend != 1 && legend != 3)) continue;
                    try {
                        beginShot(context, request, legend);
                    } catch (Exception failure) {
                        LeicaFlavor.log("ANYCAM_REQUEST_UNAVAILABLE " + failure);
                        captureMessage(context, failure.getMessage());
                        p.setThrowable(new CameraAccessException(CameraAccessException.CAMERA_ERROR,
                                "AnyCam capture could not start"));
                    }
                    return;
                }
            }
        });
        XposedBridge.hookAllConstructors(TotalCaptureResult.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                Shot current = shot;
                if (p.hasThrowable() || current == null) return;
                TotalCaptureResult result = (TotalCaptureResult) p.thisObject;
                if (result.getRequest() != current.request) return;
                recordWhite(current, result);
            }
        });
    }

    private static void installPhotoLabel(ClassLoader loader) {
        XposedHelpers.findAndHookMethod("n7.d$a", loader, "d", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                Shot current = shot;
                if (p.hasThrowable() || current == null || System.currentTimeMillis() - current.submitted > 30000) return;
                String marker = switch (current.mode) {
                    case "m240p" -> M10REditorLabel.MP_MARKER;
                    case "fuji" -> M10REditorLabel.FUJI_MARKER;
                    case "oppo" -> M10REditorLabel.OPPO_MARKER;
                    case "arri" -> M10REditorLabel.ARRI_MARKER;
                    case "x2d" -> M10REditorLabel.X2D_MARKER;
                    case "film" -> (current.filmStock != null && !current.filmStock.isEmpty())
                            ? M10REditorLabel.FILM_MARKER + "/" + current.filmStock
                            : M10REditorLabel.FILM_MARKER;
                    default -> null;
                };
                if (marker == null) return;
                try {
                    Object exif = XposedHelpers.getObjectField(p.thisObject, "b");
                    if (exif == null || XposedHelpers.callMethod(exif, "j", M10REditorLabel.EXIF_TAG) != null) return;
                    Object mode = XposedHelpers.callMethod(exif, "j", "legendmode");
                    if (mode == null || !(XposedHelpers.getObjectField(mode, "d") instanceof byte[] data)
                            || data.length != 1 || data[0] != 1) return;
                    long taken = (long) XposedHelpers.getObjectField(p.thisObject, "c");
                    Object metadata = XposedHelpers.getObjectField(p.thisObject, "k");
                    Object capture = metadata == null ? null : XposedHelpers.getObjectField(metadata, "a");
                    boolean exactFrame = capture instanceof CaptureResult result
                            && (result.getRequest() == current.request || result.getFrameNumber() == current.resultFrame);
                    // Parallel JPEG saves can carry a different Camera2 frame number. Their capture
                    // time, written into DateTimeOriginal by this same builder, remains the shutter time.
                    long delta = taken - current.submitted;
                    if (!exactFrame && (delta < -500 || delta > 2500)) return;
                    if (!wasRendered(current)) return;
                    XposedHelpers.callMethod(exif, "U", M10REditorLabel.EXIF_TAG, marker);
                    LeicaFlavor.log("ANYCAM_PHOTO_LABEL " + current.token + " " + current.mode);
                } catch (Exception | LinkageError failure) {
                    LeicaFlavor.log("ANYCAM_PHOTO_LABEL_UNAVAILABLE " + failure);
                }
            }
        });
    }

    private static boolean wasRendered(Shot shot) throws Exception {
        return "applied".equals(awaitReceipt(shot, Looper.myLooper() == Looper.getMainLooper() ? 0 : 160, "applied"));
    }

    private static String awaitReceipt(Shot shot, int timeout, String desiredStatus) {
        File receipt = new File(shot.context.getFilesDir(), "anycam-render-result.json");
        long deadline = SystemClock.uptimeMillis() + timeout;
        String status = "";
        do {
            try {
                JSONObject result = new JSONObject(new String(Files.readAllBytes(receipt.toPath()), StandardCharsets.UTF_8));
                if (shot.token.equals(result.optString("token")) && shot.mode.equals(result.optString("mode"))) {
                    status = result.optString("status");
                    if (desiredStatus.equals(status) || terminalReceipt(status)) return status;
                }
            } catch (java.io.IOException | org.json.JSONException ignored) { }
            if (SystemClock.uptimeMillis() >= deadline) break;
            SystemClock.sleep(15);
        } while (true);
        return status;
    }

    private static boolean terminalReceipt(String status) {
        return switch (status) {
            case "applied", "failed", "expired", "busy", "unavailable", "cancelled" -> true;
            default -> false;
        };
    }

    private static void captureMessage(Context context, String message) {
        new Handler(Looper.getMainLooper()).post(() -> Toast.makeText(context,
                message == null ? "双 DCP 拍摄未完成" : message, Toast.LENGTH_SHORT).show());
    }

    private static Context application() {
        return (Context) XposedHelpers.callStaticMethod(XposedHelpers.findClass("android.app.ActivityThread", null),
                                                        "currentApplication");
    }

    private static synchronized void beginShot(Context context, CaptureRequest request, byte legend) throws Exception {
        SharedPreferences prefs = prefs(context);
        String mode = prefs.getString(SIMULATION, legend == 3 ? "m10r" : "m9");
        if ("m3".equals(mode)) return;
        Shot previous = shot;
        // Burst: the next shot may start as soon as the previous one has its RAW and frame
        // bound ("captured"); renders then queue in the worker. Wait briefly for that point.
        if (previous != null && System.currentTimeMillis() - previous.submitted < 22000) {
            String state = awaitReceipt(previous, 2500, "captured");
            if (!"captured".equals(state) && !terminalReceipt(state)) {
                throw new IllegalStateException("上一张双 DCP 照片仍在捕获，请稍后");
            }
        }
        // Every rear lens and zoom ratio is rendered: the RAW worker crops the physical
        // lens to the requested ratio. Double-DCP frames never use the stock model.
        if (!available(mode) || (legend == 3 && !"m10r".equals(mode))) mode = legend == 3 ? "m10r" : "m9";
        Map<String, Object> values = new LinkedHashMap<>();
        String filmStock = null;
        for (Choice row : choices(mode)) {
            // Parameters the selected film or B&W mode disables are sent neutral.
            int index = active(row, mode, prefs) ? row.selected(prefs, mode) : row.defaultIndex;
            Object val = row.values[index];
            if ("film".equals(mode) && "film".equals(row.key)) filmStock = String.valueOf(val);
            // Work around render.py BOOLEAN_SETTINGS containing "grain": omit Fuji's default "off"
            // string so default Fuji shots do not fail render.py's bool type check.
            if ("fuji".equals(mode) && "grain".equals(row.key) && "off".equals(val)) continue;
            values.put(row.key, val);
        }
        for (String axis : WHITE_AXES) values.put(axis, clampWhite(prefs.getInt(mode + "." + axis, 0)));
        String token = UUID.randomUUID().toString().replace("-", "").substring(0, 16);
        long now = System.currentTimeMillis();
        JSONObject settings = new JSONObject(values);
        JSONObject envelope = new JSONObject().put("token", token).put("requestAtMs", now)
                .put("mode", mode).put("settings", settings);
        JSONObject receipt = new JSONObject().put("token", token).put("mode", mode).put("status", "pending");
        write(context, "anycam-render-result.json", receipt);
        write(context, "anycam-request.json", envelope);
        Shot pending = new Shot(context, token, mode, filmStock, now, request);
        String state = awaitReceipt(pending, 1600, "armed");
        if (!"armed".equals(state)) {
            if (!terminalReceipt(state)) write(context, "anycam-render-result.json", receipt.put("status", "cancelled"));
            throw new IllegalStateException(switch (state) {
                case "busy" -> "上一张双 DCP 照片正在显影";
                case "unavailable" -> "双 DCP 渲染服务尚未启动";
                default -> "双 DCP 拍摄请求未能及时送达，请重拍";
            });
        }
        shot = pending;
        new Handler(Looper.getMainLooper()).postDelayed(() -> {
            if (shot == pending && "failed".equals(awaitReceipt(pending, 0, "applied")))
                captureMessage(context, "双 DCP 渲染失败，已降级出片");
        }, 60000);
    }

    private static void recordWhite(Shot shot, TotalCaptureResult result) {
        try {
            shot.resultFrame = result.getFrameNumber();
            String active = result.get(CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID);
            CaptureResult metadata = result;
            if (active != null && result.getPhysicalCameraResults().containsKey(active)) {
                metadata = result.getPhysicalCameraResults().get(active);
            }
            Float focal = metadata.get(CaptureResult.LENS_FOCAL_LENGTH);
            Integer mode = metadata.get(CaptureResult.CONTROL_AWB_MODE);
            if (focal == null || mode == null) return;
            float[] gains = vendorGains(metadata);
            if (gains == null && metadata != result) gains = vendorGains(result);
            String source = "qcom-awb-frame-control";
            if (gains == null) {
                RggbChannelVector publicGains = metadata.get(CaptureResult.COLOR_CORRECTION_GAINS);
                if (publicGains != null) gains = new float[]{publicGains.getRed(),
                        (publicGains.getGreenEven() + publicGains.getGreenOdd()) / 2, publicGains.getBlue()};
                if (!validGains(gains)) gains = null;
                source = "camera2-color-correction-gains";
            }
            JSONObject white = new JSONObject().put("token", shot.token).put("requestAtMs", shot.submitted)
                    .put("resultAtMs", System.currentTimeMillis()).put("awbMode", mode).put("focalMm", focal)
                    .put("frameNumber", result.getFrameNumber()).put("source", source)
                    .putOpt("iso", metadata.get(CaptureResult.SENSOR_SENSITIVITY))
                    .putOpt("exposureNs", metadata.get(CaptureResult.SENSOR_EXPOSURE_TIME))
                    .putOpt("aperture", metadata.get(CaptureResult.LENS_APERTURE))
                    .putOpt("zoomRatio", result.get(CaptureResult.CONTROL_ZOOM_RATIO));
            if (gains != null) white.put("gains", new JSONArray().put(gains[0]).put(gains[1]).put(gains[2]));
            write(shot.context, "anycam-scene-result.json", white);
        } catch (Exception error) { LeicaFlavor.log("ANYCAM_SCENE_RESULT_UNAVAILABLE " + error); }
    }

    private static float[] vendorGains(CaptureResult result) {
        for (String name : List.of("com.qti.stats.internal.perFrame.frameControl.AWBFrameControl",
                                   "org.quic.camera2.statsconfigs.AWBFrameControl")) {
            try {
                byte[] value = result.get(new CaptureResult.Key<>(name, byte[].class));
                if (value == null || value.length < 16) continue;
                ByteBuffer data = ByteBuffer.wrap(value).order(ByteOrder.LITTLE_ENDIAN);
                float[] gains = {data.getFloat(), data.getFloat(), data.getFloat()};
                int cct = data.getInt();
                if (cct >= 1800 && cct <= 15000 && validGains(gains)) return gains;
            } catch (IllegalArgumentException ignored) {
                // Firmware can expose only one of the frame-control tags.
            }
        }
        return null;
    }

    private static boolean validGains(float[] gains) {
        if (gains == null) return false;
        for (float value : gains) if (!Float.isFinite(value) || value <= 0) return false;
        return Math.abs(gains[0] / gains[1] - 1) > 0.001f || Math.abs(gains[2] / gains[1] - 1) > 0.001f;
    }

    private static int clampWhite(int value) {
        return Math.max(-100, Math.min(100, value));
    }

    private static void write(Context context, String name, JSONObject value) throws Exception {
        AtomicFile file = new AtomicFile(new File(context.getFilesDir(), name));
        FileOutputStream stream = file.startWrite();
        try {
            stream.write(value.toString().getBytes(StandardCharsets.UTF_8));
            file.finishWrite(stream);
        } catch (Exception error) {
            file.failWrite(stream);
            throw error;
        }
    }
}
