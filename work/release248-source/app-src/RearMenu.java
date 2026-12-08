package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.res.Resources;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Looper;
import android.view.Display;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.ViewTreeObserver;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.util.Size;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.WeakHashMap;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import com.kobbin.leicaflavor.compat.XposedHelpers;

/**
 * Native rear-display menu recovery. The menu/provider ABI and palette source are the
 * local provided zi yuan repo UI patch; activation and Camera identity remain gated by
 * LeicaFlavor. This adapter admits only physical pandora/popsicle hardware.
 */
final class RearMenu {
    private static final int FLASH_ACTION = 0xc1;
    private static final int MOTION_ACTION = 0xce;
    private static final int ESP_ACTION = 0xb5;
    private static final int MAIN_DISPLAY = 0;
    private static final String PREVIEW_TAG = "kobbin.leicaflavor.native-esp";
    private static final Set<ClassLoader> INSTALLED = Collections.newSetFromMap(new WeakHashMap<ClassLoader, Boolean>());
    private static final int WATCHER_TAG = 0x7f0ffff4;
    private static final int ESP_MODE_TAG = 0x7f0ffff5;
    private static final int OEM_ESP_OWNER_TAG = 0x7f0ffff6;
    private static volatile boolean espOwnerTrackerReady;
    private static volatile boolean espOwnerTrackerHealthy;
    private static ClassLoader loader;
    private static Object nativeMenu;
    private static Object nativeTop;
    private static Object physicalFeature;
    private static boolean physicalS4;
    private static boolean physicalM5;
    private static int diagnosticCount;

    private RearMenu() {}

    static synchronized void install(final ClassLoader cl, final String physicalDevice) {
        if (!supportsRearHardware(physicalDevice)) {
            log("SKIP physical rear menu device=" + physicalDevice);
            return;
        }
        if (INSTALLED.contains(cl)) return;
        INSTALLED.add(cl);
        loader = cl;
        try {
            installPhysicalCapabilities(cl, physicalDevice);
            nativeMenu = allocateStatelessController(cl, "De.c");
            nativeTop = allocateStatelessController(cl, "p9.t");
            installNativeProviderChain(cl);
            installDimensions(cl);
            installMenuPresentation(cl);
            installRearSelectionTints(cl);
            installPaletteStackGuard(cl);
            installEspDiagnostics(cl);
            installEspControl(cl);
            log("READY native rear menu device=" + physicalDevice + " S4=" + physicalS4 +
                    " nativeThreeColumnProvider=true; size is OEM/native, no whole-menu scaling");
        } catch (Throwable error) {
            log("INSTALL_FAILED " + error.getClass().getSimpleName() + ":" + error.getMessage());
        }
    }

    static boolean supportsRearHardware(String device) {
        return "pandora".equals(device) || "popsicle".equals(device);
    }

    private static boolean rearMode() {
        try {
            return (Boolean) XposedHelpers.callStaticMethod(XposedHelpers.findClass("K2.b", loader), "a0");
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static boolean onDisplay(View view, int displayId) {
        if (view == null || !view.isAttachedToWindow()) return false;
        Display display = view.getDisplay();
        return display != null && display.getDisplayId() == displayId;
    }

    private static boolean rearView(View view) {
        if (!rearMode() || view == null) return false;
        Display display = view.getDisplay();
        if (display != null) return display.getDisplayId() != MAIN_DISPLAY;
        return rearContext(view.getContext());
    }

    private static boolean rearContext(Context context) {
        if (context == null || !rearMode()) return false;
        Display display = context.getDisplay();
        return display != null && display.getDisplayId() != MAIN_DISPLAY;
    }

    private static Object allocateStatelessController(ClassLoader cl, String exactClassName) throws Exception {
        if (!("De.c".equals(exactClassName) || "p9.t".equals(exactClassName) ||
                "p9.v".equals(exactClassName) || "j2.c".equals(exactClassName)))
            throw new IllegalArgumentException("Unsafe allocation is restricted to verified OEM controllers");
        Class<?> type = XposedHelpers.findClass(exactClassName, cl);
        if (type.getDeclaredFields().length != 0)
            throw new IllegalStateException("OEM controller acquired fields: " + exactClassName);
        Class<?> unsafeType = Class.forName("sun.misc.Unsafe");
        Field unsafeField = unsafeType.getDeclaredField("theUnsafe");
        unsafeField.setAccessible(true);
        Object unsafe = unsafeField.get(null);
        Object result = unsafeType.getMethod("allocateInstance", Class.class).invoke(unsafe, type);
        log("VERIFIED_STATELESS_CONTROLLER " + exactClassName + " declaredFields=0");
        return result;
    }

    private static void installNativeProviderChain(final ClassLoader cl) throws Exception {
        final Object stickerProvider = allocateStatelessController(cl, "p9.v");
        final Object portraitProvider = allocateStatelessController(cl, "j2.c");
        final Class<?> stickerInterface = XposedHelpers.findClass("p9.w", cl);
        final Class<?> portraitInterface = XposedHelpers.findClass("j2.d", cl);
        if (!stickerInterface.isInstance(stickerProvider))
            throw new IllegalStateException("p9.v does not implement p9.w");
        if (!portraitInterface.isInstance(portraitProvider))
            throw new IllegalStateException("j2.c does not implement j2.d");
        final Method stickerSource = XposedHelpers.findClass("y9.c", cl).getDeclaredMethod("a");
        final Method portraitSource = XposedHelpers.findClass("k2.a", cl).getDeclaredMethod("c");
        if (stickerSource.getParameterTypes().length != 0 || stickerSource.getReturnType() != stickerInterface ||
                !stickerSource.getReturnType().isInstance(stickerProvider))
            throw new IllegalStateException("Unexpected y9.c.a() provider ABI");
        if (portraitSource.getParameterTypes().length != 0 || portraitSource.getReturnType() != portraitInterface ||
                !portraitSource.getReturnType().isInstance(portraitProvider))
            throw new IllegalStateException("Unexpected k2.a.c() provider ABI");
        XposedBridge.hookMethod(stickerSource, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (rearMode()) p.setResult(stickerProvider);
            }
        });
        XposedBridge.hookMethod(portraitSource, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (rearMode()) p.setResult(portraitProvider);
            }
        });
        XposedHelpers.findAndHookMethod("y9.c", cl, "r", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (rearMode()) p.setResult(nativeMenu);
            }
        });
        XposedHelpers.findAndHookMethod("y9.u", cl, "E", Context.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                if (!rearContext((Context) p.args[0])) return;
                p.setResult(invokeNativeTop("E", new Class<?>[]{Context.class}, p.args));
            }
        });
        XposedHelpers.findAndHookMethod("y9.u", cl, "i", Context.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                if (!rearContext((Context) p.args[0])) return;
                Object value = invokeNativeTop("i", new Class<?>[]{Context.class}, p.args);
                if (value instanceof Size) p.setResult(value);
            }
        });
        XposedHelpers.findAndHookMethod("y9.u", cl, "n", View.class, int.class, int.class, int.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                if (!rearView((View) p.args[0])) return;
                invokeNativeTop("n", new Class<?>[]{View.class, int.class, int.class, int.class}, p.args);
                p.setResult(null);
            }
        });
    }

    private static Object invokeNativeTop(String name, Class<?>[] types, Object[] args) throws Exception {
        Method method = nativeTop.getClass().getDeclaredMethod(name, types);
        method.setAccessible(true);
        return method.invoke(nativeTop, args);
    }

    private static void installDimensions(ClassLoader cl) {
        for (final String operation : new String[]{"getDimensionPixelSize", "getDimensionPixelOffset"}) {
            XposedHelpers.findAndHookMethod(Resources.class, operation, int.class, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    Resources res = (Resources) p.thisObject;
                    int id = (Integer) p.args[0];
                    if (!isMenuDimension(id)) return;
                    if (!rearMode()) return;
                    int smallestWidth = res.getConfiguration().smallestScreenWidthDp;
                    float dp;
                    if (id == 2131171321 || id == 2131171298) dp = smallestWidth >= 210 ? 80f : 77f;
                    else if (id == 2131171301) dp = 0f;
                    else if (id == 2131170520) dp = smallestWidth >= 210 ? 41f : 40f;
                    else return;
                    p.setResult(Math.round(dp * res.getDisplayMetrics().density));
                }
            });
        }
    }

    private static boolean isMenuDimension(int id) {
        return id == 2131171321 || id == 2131171298 || id == 2131171301 ||
                id == 2131170520;
    }

    private static void installMenuPresentation(final ClassLoader cl) {
        XposedHelpers.findAndHookMethod("o5.G", cl, "Dr", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                View root = menuRoot(p.thisObject);
                if (!rearView(root)) return;
                try { replaceMenuBackground(p.thisObject); p.setResult(null); }
                catch (Throwable error) { log("MENU_BACKGROUND_FAILED " + error.getClass().getSimpleName()); }
            }
        });
        XposedHelpers.findAndHookMethod("o5.I", cl, "Zq", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                View root = fragmentRoot(p.thisObject);
                if (!rearView(root)) return;
                try { p.setResult(menuBorder(root.getResources())); }
                catch (Throwable error) { log("MENU_BORDER_FAILED " + error.getClass().getSimpleName()); }
            }
        });
        XposedBridge.hookAllMethods(XposedHelpers.findClass("o5.c", cl), "onBindViewHolder", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable() || p.args.length < 1) return;
                View row = itemView(p.args[0]);
                if (!rearView(row)) return;
                View border = row.findViewById(2131428359);
                if (border == null) return;
                ViewGroup.LayoutParams lp = border.getLayoutParams();
                if (lp == null) return;
                int width = row.getResources().getDimensionPixelSize(2131171321) -
                        Math.round(8f * row.getResources().getDisplayMetrics().density);
                if (width > 0 && lp.width != width) { lp.width = width; border.setLayoutParams(lp); }
            }
        });
        XposedHelpers.findAndHookConstructor("o5.N", cl, Context.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                final View card = viewField(p.thisObject, "t");
                if (card == null) return;
                card.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
                    @Override public void onViewAttachedToWindow(View v) { styleMenuCard(card); card.removeOnAttachStateChangeListener(this); }
                    @Override public void onViewDetachedFromWindow(View v) { card.removeOnAttachStateChangeListener(this); }
                });
            }
        });
        for (final String name : new String[]{"er", "Gr"}) {
            XposedBridge.hookAllMethods(XposedHelpers.findClass("o5.G", cl), name, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    View root = menuRoot(p.thisObject);
                    if (!rearView(root)) return;
                    try {
                        replaceMenuBackground(p.thisObject);
                        View blur = viewField(p.thisObject, "o");
                        if (blur != null && rearView(blur)) blur.setVisibility(View.GONE);
                        View container = viewField(p.thisObject, "c");
                        if (container != null && rearView(container) && container.getLayoutParams() instanceof ViewGroup.MarginLayoutParams) {
                            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) container.getLayoutParams();
                            lp.leftMargin = 0;
                            lp.rightMargin = Math.round(16f * container.getResources().getDisplayMetrics().density);
                            container.setLayoutParams(lp);
                        }
                    } catch (Throwable error) { log("MENU_LAYOUT_FAILED " + error.getClass().getSimpleName()); }
                }
            });
        }
        XposedBridge.hookAllMethods(XposedHelpers.findClass("o5.G", cl), "Yq", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                View menu = viewField(p.thisObject, "m");
                if (!rearView(menu) || !(menu.getLayoutParams() instanceof ViewGroup.MarginLayoutParams)) return;
                ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) menu.getLayoutParams();
                int right = Math.round(16f * menu.getResources().getDisplayMetrics().density);
                if (lp.rightMargin != right) { lp.rightMargin = right; menu.setLayoutParams(lp); }
            }
        });
    }

    private static void installRearSelectionTints(ClassLoader cl) {
        try {
            XposedHelpers.findAndHookMethod("O9.i", cl, "Lr", new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable()) return;
                    View indicator = viewField(p.thisObject, "O");
                    tintRearIndicator(indicator);
                }
            });
        } catch (Throwable error) {
            log("FILTER_INDICATOR_HOOK_UNAVAILABLE " + error.getClass().getSimpleName());
        }

        try {
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.capture.i0", cl, "g",
                    ImageView.class, XposedHelpers.findClass("Y4.a", cl), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || p.args.length < 1 || !(p.args[0] instanceof ImageView)) return;
                    tintRearEffectPreview((ImageView) p.args[0]);
                }
            });
        } catch (Throwable error) {
            log("FILTER_PREVIEW_HOOK_UNAVAILABLE " + error.getClass().getSimpleName());
        }
    }

    private static boolean isPopupRightTipImage(ImageView image) {
        try {
            return "popup_right_tip_image".equals(
                    image.getResources().getResourceEntryName(image.getId()));
        } catch (Throwable ignored) { return false; }
    }

    private static void tintRearIndicator(View indicator) {
        if (!(indicator instanceof ImageView) || !rearView(indicator)) return;
        applyLcSelectionTint((ImageView) indicator, "FILTER_INDICATOR");
    }

    private static void tintRearEffectPreview(ImageView image) {
        if (image == null || !rearView(image) || !image.isSelected() || !isPopupRightTipImage(image)) return;
        applyLcSelectionTint(image, "FILTER_PREVIEW");
    }

    private static void applyLcSelectionTint(ImageView image, String source) {
        try {
            int color = image.getResources().getColor(2131102301, null);
            image.setColorFilter(color, android.graphics.PorterDuff.Mode.SRC_IN);
        } catch (Throwable error) {
            log(source + "_TINT_FAILED " + error.getClass().getSimpleName());
        }
    }

    private static View menuRoot(Object menu) {
        View root = viewField(menu, "n");
        if (root == null) root = viewField(menu, "c");
        if (root == null) root = fragmentRoot(menu);
        return root;
    }

    private static View fragmentRoot(Object fragment) {
        if (fragment instanceof View) return (View) fragment;
        try {
            Object view = XposedHelpers.callMethod(fragment, "getView");
            return view instanceof View ? (View) view : null;
        } catch (Throwable ignored) { return null; }
    }

    private static View viewField(Object target, String name) {
        if (target == null) return null;
        try {
            Object value = XposedHelpers.getObjectField(target, name);
            return value instanceof View ? (View) value : null;
        } catch (Throwable ignored) { return null; }
    }

    private static View itemView(Object holder) {
        try {
            Object value = XposedHelpers.getObjectField(holder, "itemView");
            return value instanceof View ? (View) value : null;
        } catch (Throwable ignored) { return null; }
    }

    private static void styleMenuCard(View card) {
        if (!rearView(card)) return;
        View root = card;
        ViewGroup.LayoutParams lp = root.getLayoutParams();
        if (lp == null) return;
        int height = root.getResources().getDimensionPixelSize(2131171298);
        int width = root.getResources().getDimensionPixelSize(2131171321);
        if (height <= 0 || width <= 0) return;
        if (lp.height != height || lp.width != width) { lp.height = height; lp.width = width; root.setLayoutParams(lp); }
        View label = findById(root, 2131429642);
        if (label != null && label.getTag(0x7f0ffff3) == null && label.getLayoutParams() instanceof ViewGroup.MarginLayoutParams) {
            ViewGroup.MarginLayoutParams textLp = (ViewGroup.MarginLayoutParams) label.getLayoutParams();
            textLp.topMargin += Math.round(4f * root.getResources().getDisplayMetrics().density);
            label.setLayoutParams(textLp);
            label.setTag(0x7f0ffff3, Boolean.TRUE);
        }
    }

    private static View findById(View root, int id) {
        return root == null ? null : root.findViewById(id);
    }

    private static void replaceMenuBackground(Object menu) {
        View base = viewField(menu, "n"), blur = viewField(menu, "o");
        if (!rearView(base)) return;
        int color = (Integer) XposedHelpers.callStaticMethod(XposedHelpers.findClass("f2.b", loader), "a", 2131100061);
        base.setBackgroundColor(color);
        base.setClipToOutline(false);
        if (blur != null && rearView(blur)) {
            XposedHelpers.callMethod(blur, "setEnableBlur", false);
            blur.setBackground(null);
            blur.setVisibility(View.GONE);
        }
    }

    private static Drawable menuBorder(Resources resources) {
        Drawable drawable = resources.getDrawable(2131233525, null).mutate();
        if (!(drawable instanceof GradientDrawable)) return drawable;
        int color = (Integer) XposedHelpers.callStaticMethod(XposedHelpers.findClass("f2.b", loader), "a", 2131102692);
        ((GradientDrawable) drawable).setStroke(resources.getDimensionPixelSize(2131171323), color);
        return drawable;
    }

    private static void installPaletteStackGuard(ClassLoader cl) {
        XposedHelpers.findAndHookMethod("Je.b", cl, "V", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (Looper.myLooper() != Looper.getMainLooper() || !rearMode()) return;
                for (StackTraceElement frame : Thread.currentThread().getStackTrace()) {
                    String name = frame.getClassName();
                    if ("o5.G".equals(name) || "o5.N".equals(name) || "o5.c".equals(name) ||
                            "com.android.camera2.compat.theme.custom.mm.top.MenuExpendViewMM".equals(name)) {
                        p.setResult(false);
                        return;
                    }
                }
            }
        });
    }

    private static void installPhysicalCapabilities(ClassLoader cl, String device) throws Exception {
        String physicalName = LeicaFlavor.physicalLensFeature(device);
        if (physicalName == null) throw new IllegalStateException("No physical feature mapping");
        physicalFeature = XposedHelpers.newInstance(XposedHelpers.findClass(physicalName, cl));
        XposedHelpers.getStaticBooleanField(XposedHelpers.findClass("Je.b", cl), "k");
        log("OUTER_INITIALIZED Je.b.k");
        final Object feature = XposedHelpers.getObjectField(
                XposedHelpers.getStaticObjectField(XposedHelpers.findClass("Je.b$b", cl), "a"), "e");
        if (feature == null) throw new IllegalStateException("OEM active feature singleton unavailable");
        Class<?> featureClass = feature.getClass();
        final Method sourceS4 = XposedHelpers.findMethodBestMatch(featureClass, "S4");
        final Method actualS4 = XposedHelpers.findMethodBestMatch(physicalFeature.getClass(), "S4");
        final boolean sourceValue = (Boolean) sourceS4.invoke(feature);
        physicalS4 = (Boolean) actualS4.invoke(physicalFeature);
        log("PHYSICAL_CAPABILITY device=" + device + " S4 original=" + sourceValue + " physical=" + physicalS4 +
                " class=" + physicalFeature.getClass().getName());
        XposedBridge.hookMethod(sourceS4, new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.thisObject == feature) p.setResult(physicalS4);
            }
        });
        final Method sourceM5 = XposedHelpers.findMethodBestMatch(featureClass, "m5");
        final Method actualM5 = XposedHelpers.findMethodBestMatch(physicalFeature.getClass(), "m5");
        final boolean sourceM5Value = (Boolean) sourceM5.invoke(feature);
        physicalM5 = (Boolean) actualM5.invoke(physicalFeature);
        log("PHYSICAL_CAPABILITY device=" + device + " m5 original=" + sourceM5Value + " physical=" + physicalM5 +
                " class=" + physicalFeature.getClass().getName());
        XposedBridge.hookMethod(sourceM5, new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.thisObject == feature) p.setResult(physicalM5);
            }
        });
        for (String capability : new String[]{"S6", "I5", "w1"})
            hookPhysicalCapability(device, feature, featureClass, physicalFeature, capability);
        final Method j3 = XposedHelpers.findMethodBestMatch(featureClass, "j3");
        XposedBridge.hookMethod(j3, new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.thisObject == feature && rearMode()) p.setResult(Boolean.TRUE);
            }
        });
    }

    private static void hookPhysicalCapability(String device, final Object feature, Class<?> featureClass,
            final Object physicalFeature, String capability) throws Exception {
        final Method source = XposedHelpers.findMethodBestMatch(featureClass, capability);
        final Method actual = XposedHelpers.findMethodBestMatch(physicalFeature.getClass(), capability);
        if (source.getParameterTypes().length != 0 || actual.getParameterTypes().length != 0 ||
                source.getReturnType() != actual.getReturnType())
            throw new IllegalStateException("Unexpected physical capability ABI " + capability +
                    " source=" + source + " physical=" + actual);
        Object sourceValue = source.invoke(feature);
        Object physicalValue = actual.invoke(physicalFeature);
        log("PHYSICAL_CAPABILITY device=" + device + " " + capability + " original=" + sourceValue +
                " physical=" + physicalValue + " return=" + source.getReturnType().getName());
        XposedBridge.hookMethod(source, new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                if (p.thisObject == feature && rearMode()) p.setResult(actual.invoke(physicalFeature));
            }
        });
    }

    private static void installEspDiagnostics(ClassLoader cl) {
        XposedHelpers.findAndHookMethod("r2.q", cl, "R", Object.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                synchronized (RearMenu.class) {
                    if (diagnosticCount >= 8) return;
                    diagnosticCount++;
                }
                String mode = fieldOrValue(p.args.length == 0 ? null : p.args[0], "a");
                String value = fieldOrValue(p.thisObject, "a");
                log("ESP_STATE_DIAG count=" + diagnosticCount + " rear=" + rearMode() + " mode=" + mode + " fieldA=" + value);
            }
        });
    }

    private static String fieldOrValue(Object target, String field) {
        if (target == null) return "null";
        if (target instanceof Number) return String.valueOf(((Number) target).intValue());
        try { return String.valueOf(XposedHelpers.getIntField(target, field)); }
        catch (Throwable ignored) { return target.getClass().getName(); }
    }

    private static void installEspControl(ClassLoader cl) {
        installEspOwnerTracker(cl);
        XposedHelpers.findAndHookMethod("com.android.camera.a", cl, "onResume", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (!(p.thisObject instanceof Activity) || !p.thisObject.getClass().getName().equals("com.android.camera.Camera")) return;
                Activity activity = (Activity) p.thisObject;
                if (activity.isFinishing() || activity.isDestroyed() || activity.getWindow() == null) return;
                View decor = activity.getWindow().getDecorView();
                Display display = activity.getDisplay();
                if (decor == null || display == null || display.getDisplayId() != MAIN_DISPLAY || rearMode() || !physicalS4) return;
                attachEspWatcher(activity, decor);
            }
        });
    }

    private static void installEspOwnerTracker(ClassLoader cl) {
        Class<?> holderType = XposedHelpers.findClass("androidx.recyclerview.widget.RecyclerView$B", cl);
        XposedHelpers.findAndHookMethod("X9.g", cl, "onBindViewHolder", holderType, int.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                try {
                    View itemView = boundItemView(p.args[0]);
                    if (itemView == null) throw new IllegalStateException("ExtraTopBar holder has no itemView");
                    itemView.setTag(OEM_ESP_OWNER_TAG, null);
                } catch (Throwable error) {
                    espOwnerTrackerHealthy = false;
                    log("ESP_OWNER_BIND_CLEAR_FAILED " + error.getClass().getSimpleName());
                }
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                try {
                    Object rawItems = XposedHelpers.getObjectField(p.thisObject, "d");
                    if (!(rawItems instanceof List) || p.args.length < 2 || !(p.args[1] instanceof Number))
                        throw new IllegalStateException("Unexpected ExtraTopBar adapter data");
                    List<?> items = (List<?>) rawItems;
                    int position = ((Number) p.args[1]).intValue();
                    if (position < 0 || position >= items.size()) return;
                    if (!isExactEspDescriptor(items.get(position))) return;
                    View itemView = boundItemView(p.args[0]);
                    if (itemView == null) throw new IllegalStateException("ExtraTopBar holder has no itemView");
                    itemView.setTag(OEM_ESP_OWNER_TAG, Boolean.TRUE);
                } catch (Throwable error) {
                    espOwnerTrackerHealthy = false;
                    log("ESP_OWNER_BIND_MARK_FAILED " + error.getClass().getSimpleName());
                }
            }
        });
        espOwnerTrackerHealthy = true;
        espOwnerTrackerReady = true;
        log("ESP_OWNER_TRACKER_READY X9.g.onBindViewHolder(RecyclerView$B,int)");
    }

    private static View boundItemView(Object holder) {
        if (holder == null) return null;
        Object value = XposedHelpers.getObjectField(holder, "itemView");
        return value instanceof View ? (View) value : null;
    }

    private static boolean isExactEspDescriptor(Object descriptor) {
        if (descriptor == null || !"a5.j".equals(descriptor.getClass().getName())) return false;
        try { return XposedHelpers.getIntField(descriptor, "c") == ESP_ACTION; }
        catch (Throwable ignored) { return false; }
    }

    private static void attachEspWatcher(final Activity activity, final View decor) {
        if (decor.getTag(WATCHER_TAG) instanceof ViewTreeObserver.OnPreDrawListener) return;
        ViewTreeObserver.OnPreDrawListener listener = new ViewTreeObserver.OnPreDrawListener() {
            @Override public boolean onPreDraw() {
                if (activity.isFinishing() || activity.isDestroyed() || !decor.isAttachedToWindow()) {
                    removeEspWatcher(decor, this);
                    return true;
                }
                try { updateEspControl(activity, decor); }
                catch (Throwable error) { hideEspControl(decor); log("ESP_CONTROL_HIDDEN " + error.getClass().getSimpleName()); }
                return true;
            }
        };
        decor.setTag(WATCHER_TAG, listener);
        decor.getViewTreeObserver().addOnPreDrawListener(listener);
        decor.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) {}
            @Override public void onViewDetachedFromWindow(View v) {
                Object value = decor.getTag(WATCHER_TAG);
                ViewTreeObserver.OnPreDrawListener current = value instanceof ViewTreeObserver.OnPreDrawListener ?
                        (ViewTreeObserver.OnPreDrawListener) value : null;
                if (current != null && decor.getViewTreeObserver().isAlive()) decor.getViewTreeObserver().removeOnPreDrawListener(current);
                decor.setTag(WATCHER_TAG, null);
                decor.removeOnAttachStateChangeListener(this);
            }
        });
    }

    private static void removeEspWatcher(View decor, ViewTreeObserver.OnPreDrawListener listener) {
        decor.setTag(WATCHER_TAG, null);
        ViewTreeObserver observer = decor.getViewTreeObserver();
        if (observer.isAlive()) observer.removeOnPreDrawListener(listener);
    }

    private static void updateEspControl(Activity activity, View decor) throws Exception {
        if (activity.getDisplay() == null || activity.getDisplay().getDisplayId() != MAIN_DISPLAY || rearMode()) {
            hideEspControl(decor); return;
        }
        if (!espOwnerTrackerReady || !espOwnerTrackerHealthy) {
            hideEspControl(decor);
            return;
        }
        ViewGroup host = findNamedView(decor, "top_bar_container") instanceof ViewGroup ?
                (ViewGroup) findNamedView(decor, "top_bar_container") : null;
        View bar = findNamedView(decor, "top_bar_view");
        if (!(host instanceof FrameLayout) || bar == null || !onDisplay(host, MAIN_DISPLAY) || !onDisplay(bar, MAIN_DISPLAY)) {
            hideEspControl(decor); return;
        }
        View button = findPreviewButton(host);
        if (hasVisibleNativeEspOwner(decor)) {
            if (button != null) button.setVisibility(View.GONE);
            return;
        }
        View flash = findTaggedView(bar, FLASH_ACTION);
        View motion = findTaggedView(bar, MOTION_ACTION);
        if (flash == null || !flash.isShown() || flash.getWidth() <= 0 || flash.getHeight() <= 0 ||
                !onDisplay(flash, MAIN_DISPLAY) || flash.isLayoutRequested() || bar.isLayoutRequested()) {
            if (button != null) button.setVisibility(View.GONE);
            return;
        }
        Object component = espComponent();
        int state = XposedHelpers.getIntField(component, "a");
        int mode = XposedHelpers.getStaticIntField(XposedHelpers.findClass("com.android.camera.module.Y", loader), "a");
        boolean motionExact = motion != null && motion.isShown() && motion.getWidth() > 0 && motion.getHeight() > 0 &&
                onDisplay(motion, MAIN_DISPLAY) && !motion.isLayoutRequested();
        if (!previewGate(activity.getDisplay().getDisplayId(), rearMode(), state, mode, flash != null)) {
            if (button != null) button.setVisibility(View.GONE);
            return;
        }
        if (button == null) {
            button = makeEspButton(activity);
            if (button == null) return;
            FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(flash.getWidth(), flash.getHeight(), Gravity.TOP | Gravity.LEFT);
            button.setVisibility(View.INVISIBLE);
            host.addView(button, params);
        }
        if (!(button.getLayoutParams() instanceof FrameLayout.LayoutParams)) { button.setVisibility(View.GONE); return; }
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) button.getLayoutParams();
        float[] flashOrigin = layoutOriginInHost(flash, host);
        int nextX, nextY;
        if (motionExact) {
            float[] motionOrigin = layoutOriginInHost(motion, host);
            nextX = extrapolateNextSlot(Math.round(flashOrigin[0]), Math.round(motionOrigin[0]));
            nextY = Math.round(motionOrigin[1] + (motionOrigin[1] - flashOrigin[1]));
        } else {
            int spacing = Math.round(8f * flash.getResources().getDisplayMetrics().density);
            boolean rtl = bar.getLayoutDirection() == View.LAYOUT_DIRECTION_RTL;
            nextX = adjacentSlotFromFlash(Math.round(flashOrigin[0]), flash.getWidth(), spacing, rtl);
            nextY = Math.round(flashOrigin[1]);
        }
        int width = flash.getWidth(), height = flash.getHeight();
        if (!positionWithinHost(nextX, nextY, width, height, host.getWidth(), host.getHeight())) {
            button.setVisibility(View.GONE); return;
        }
        if (lp.width != width || lp.height != height) {
            lp.width = width; lp.height = height;
            button.setLayoutParams(lp);
            button.setVisibility(View.INVISIBLE);
            return;
        }
        if (button.getWidth() != width || button.getHeight() != height || button.isLayoutRequested() ||
                host.isLayoutRequested() || bar.isLayoutRequested() || flash.isLayoutRequested()) {
            button.setVisibility(View.INVISIBLE);
            return;
        }
        button.setTranslationX(nextX - button.getLeft());
        button.setTranslationY(nextY - button.getTop());
        button.setPivotX(width / 2f);
        button.setPivotY(height / 2f);
        button.setRotation(flash.getRotation());
        if (!(button instanceof ImageView) || !refreshEspGlyph((ImageView) button, mode)) {
            button.setVisibility(View.GONE); return;
        }
        button.setSelected((Boolean) XposedHelpers.callStaticMethod(XposedHelpers.findClass("com.android.camera.data.data.m", loader), "P"));
        button.setVisibility(View.VISIBLE);
    }

    private static float[] layoutOriginInHost(View child, ViewGroup host) {
        float x = 0f, y = 0f;
        View current = child;
        while (current != host) {
            x += current.getLeft() + current.getTranslationX();
            y += current.getTop() + current.getTranslationY();
            ViewParent parent = current.getParent();
            if (!(parent instanceof ViewGroup)) throw new IllegalArgumentException("anchor is outside ESP host");
            ViewGroup group = (ViewGroup) parent;
            x -= group.getScrollX();
            y -= group.getScrollY();
            current = group;
        }
        return new float[]{x, y};
    }

    private static View makeEspButton(Activity activity) {
        try {
            Object action = XposedHelpers.callStaticMethod(XposedHelpers.findClass("V9.H5", loader), "D", ESP_ACTION);
            if (action == null || !"a5.j".equals(action.getClass().getName()) || XposedHelpers.getIntField(action, "c") != ESP_ACTION)
                return null;
            Object listener = XposedHelpers.getObjectField(action, "i");
            Object iconProvider = XposedHelpers.getObjectField(action, "g");
            int mode = XposedHelpers.getStaticIntField(XposedHelpers.findClass("com.android.camera.module.Y", loader), "a");
            if (!(listener instanceof View.OnClickListener) || iconProvider == null || mode <= 0) return null;
            Object icon = XposedHelpers.callMethod(iconProvider, "b", mode);
            if (icon == null) return null;
            int resource = XposedHelpers.getIntField(icon, "a");
            if (resource == 0) return null;
            ImageView button = new ImageView(activity);
            button.setTag(action);
            button.setTag(0x7f0ffff2, PREVIEW_TAG);
            button.setScaleType(ImageView.ScaleType.FIT_CENTER);
            button.setImageResource(resource);
            button.setTag(ESP_MODE_TAG, mode);
            button.setBackground(null);
            button.setPadding(0, 0, 0, 0);
            button.setOnClickListener((View.OnClickListener) listener);
            return button;
        } catch (Throwable error) {
            log("OEM_ESP_ACTION_UNAVAILABLE " + error.getClass().getSimpleName());
            return null;
        }
    }

    private static Object espComponent() {
        Object repository = XposedHelpers.callStaticMethod(XposedHelpers.findClass("g2.a", loader), "a");
        return XposedHelpers.callMethod(repository, "x", XposedHelpers.findClass("r2.q", loader));
    }

    private static void hideEspControl(View decor) {
        View button = findPreviewButton(decor);
        if (button != null) button.setVisibility(View.GONE);
    }

    private static View findPreviewButton(View root) {
        if (root == null) return null;
        if (PREVIEW_TAG.equals(root.getTag(0x7f0ffff2))) return root;
        if (root instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) root;
            for (int i = 0; i < group.getChildCount(); i++) {
                View found = findPreviewButton(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }

    private static boolean hasVisibleNativeEspOwner(View root) {
        if (root == null) return false;
        boolean previewSelf = PREVIEW_TAG.equals(root.getTag(0x7f0ffff2));
        boolean markedOwner = Boolean.TRUE.equals(root.getTag(OEM_ESP_OWNER_TAG));
        int actionId = taggedEspActionId(root);
        if (!previewSelf && (markedOwner || actionId == ESP_ACTION) &&
                onDisplay(root, MAIN_DISPLAY) && root.isShown()) return true;
        if (root instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) root;
            for (int i = 0; i < group.getChildCount(); i++) {
                if (hasVisibleNativeEspOwner(group.getChildAt(i))) return true;
            }
        }
        return false;
    }

    private static int taggedEspActionId(View view) {
        Object tag = view == null ? null : view.getTag();
        if (tag == null || !"a5.j".equals(tag.getClass().getName())) return -1;
        try { return XposedHelpers.getIntField(tag, "c"); }
        catch (Throwable ignored) { return -1; }
    }

    private static View findTaggedView(View root, int actionId) {
        if (root == null) return null;
        Object tag = root.getTag();
        if (tag != null && "a5.j".equals(tag.getClass().getName())) {
            try { if (XposedHelpers.getIntField(tag, "c") == actionId) return root; }
            catch (Throwable ignored) {}
        }
        if (root instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) root;
            for (int i = 0; i < group.getChildCount(); i++) {
                View found = findTaggedView(group.getChildAt(i), actionId);
                if (found != null) return found;
            }
        }
        return null;
    }

    private static View findNamedView(View root, String name) {
        if (root == null) return null;
        try {
            int id = root.getResources().getIdentifier(name, "id", "com.android.camera");
            return id == 0 ? null : root.findViewById(id);
        } catch (Throwable ignored) { return null; }
    }

    private static boolean positionWithinHost(int left, int top, int width, int height, int hostWidth, int hostHeight) {
        return left >= 0 && top >= 0 && width > 0 && height > 0 && left + width <= hostWidth && top + height <= hostHeight;
    }

    private static int adjacentSlotFromFlash(int flashLeft, int width, int gap, boolean rtl) {
        return rtl ? flashLeft - width - gap : flashLeft + width + gap;
    }

    private static boolean refreshEspGlyph(ImageView button, int mode) {
        Object prior = button.getTag(ESP_MODE_TAG);
        if (prior instanceof Integer && ((Integer) prior) == mode) return true;
        try {
            Object action = button.getTag();
            Object provider = XposedHelpers.getObjectField(action, "g");
            Object icon = XposedHelpers.callMethod(provider, "b", mode);
            if (icon == null) return false;
            int resource = XposedHelpers.getIntField(icon, "a");
            if (resource == 0) return false;
            button.setImageResource(resource);
            button.setTag(ESP_MODE_TAG, mode);
            return true;
        } catch (Throwable error) {
            log("OEM_ESP_MODE_ICON_UNAVAILABLE mode=" + mode + " error=" + error.getClass().getSimpleName());
            return false;
        }
    }

    private static boolean previewGate(int displayId, boolean secondScreenMode, int componentState,
                                       int currentMode, boolean flashExact) {
        return displayId == MAIN_DISPLAY && !secondScreenMode && componentState != 0 && currentMode > 0 && flashExact;
    }

    private static int extrapolateNextSlot(int flash, int motion) {
        return motion + (motion - flash);
    }

    static void check() {
        if (!supportsRearHardware("pandora") || !supportsRearHardware("popsicle") ||
                supportsRearHardware("pudding") || supportsRearHardware("unknown") || supportsRearHardware(null))
            throw new AssertionError("rear physical admission");
        if (!previewGate(0, false, 1, 167, true) || previewGate(1, false, 1, 167, true) ||
                previewGate(0, true, 1, 167, true) || previewGate(0, false, 0, 167, true) ||
                previewGate(0, false, 1, 0, true) || previewGate(0, false, 1, 167, false))
            throw new AssertionError("ESP physical/mode/flash-tag gate");
        for (int mode : new int[]{162, 167, 171}) {
            if (!previewGate(0, false, 1, mode, true))
                throw new AssertionError("ESP mode transition " + mode);
        }
        if (extrapolateNextSlot(100, 132) != 164 || !positionWithinHost(164, 10, 30, 30, 220, 80) ||
                positionWithinHost(-1, 10, 30, 30, 220, 80) || positionWithinHost(190, 10, 31, 30, 220, 80))
            throw new AssertionError("ESP measured layout boundaries");
        if (adjacentSlotFromFlash(100, 30, 8, false) != 138 || adjacentSlotFromFlash(100, 30, 8, true) != 62)
            throw new AssertionError("ESP direction-aware flash fallback");
        System.out.println("PASS: pandora/popsicle rear admission; pudding/unknown rejected; ESP main-display/state/mode gates; video/pro/portrait mode gates; measured slot bounds");
    }

    private static void log(String message) {
        LeicaFlavor.log("REAR_" + message);
    }
}
