package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.res.Resources;
import android.graphics.PorterDuff;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import java.io.File;
import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;

/** Adapter for the signed 17 Ultra 6.7.000500.0 camera. */
final class UltraCameraCompatibility {
    private static final int VIDEO_MODE = 162;
    private static final int LEGENDARY_MODE = 256;
    private static final int STYLE_PICKER = 211;
    private static final int BOTTOM_PANEL = 7;
    private static final int STYLE_FRAGMENT = 3540;
    private static final String MOMENT_INTENT = "leica_original_moment";
    private static final int LEICA_MENU_BACKGROUND = 0x7f0601bd;
    private static final int LEICA_MENU_ITEM_FRAME = 0x7f080bb7;
    private static final int LEICA_MENU_BORDER_WIDTH = 0x7f07194e;
    private static final int LEICA_MENU_BORDER_COLOR = 0x7f060c09;
    private static final int LEICA_MENU_TEXT_COLOR = 0x7f060c10;
    private static final int LEICA_MENU_ICON_COLOR = 0x7f060c06;
    private static final int REAR_MENU_CELL_WIDTH = 0x7f07194c;
    private static final int REAR_MENU_LABEL_CONTAINER = 0x7f0b096a;
    private static final int LEICA_FILTER_SELECTION = 0x7f0601c0;
    private static final Set<String> ULTRA_LEICA_WATERMARKS = Set.of("88", "89", "90", "91", "92", "111");

    static void install(ClassLoader loader) {
        Class<?> feature = XposedHelpers.findClass(
                "럮럢럠랣럠럤랣럩럨럻럤럮럨랣럮럢럠럠럢럣랣럎럢럠럠럢럣", loader);
        installPhysicalFeatures(loader, feature);
        XposedHelpers.findAndHookMethod(feature, "i5", XC_MethodReplacement.returnConstant(true));
        XposedHelpers.findAndHookMethod("Te.b", loader, "V", XC_MethodReplacement.returnConstant(true));
        try {
            UltraCameraMenu.install(loader);
        } catch (RuntimeException | LinkageError failure) {
            LeicaFlavor.log("ULTRA_FRONT_MENU_UNAVAILABLE " + failure);
        }
        try {
            installPhysicalRearLayout(loader);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            LeicaFlavor.log("ULTRA_REAR_MENU_UNAVAILABLE " + failure);
        }
        try {
            installPhysicalRearFilters(loader);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            LeicaFlavor.log("ULTRA_REAR_FILTERS_UNAVAILABLE " + failure);
        }
        installWatermarkIdentity(loader);
        DisplayIdentity.installCurrentPhotoIdentity(loader);
        RawPhotoExif.install(loader);
        try {
            installUltraLeicaWatermarks(loader);
        } catch (RuntimeException | LinkageError failure) {
            LeicaFlavor.log("ULTRA_LEICA_WATERMARKS_UNAVAILABLE " + failure);
        }
        XposedHelpers.findAndHookMethod("com.android.camera.features.mode.legendary.LegendaryEnter",
                loader, "support", XC_MethodReplacement.returnConstant(true));
        LeicaFlavor.installLegendRequestKeys();
        LeicaFlavor.installM10RSaveExif(loader, true);
        LeicaFlavor.installCameraUpdatePolicy(loader, true);
        LeicaFlavor.installLegendSessionRepair(loader, true);
        LeicaFlavor.installMomentReadiness(loader);
        LeicaFlavor.installColorDiagnostics(loader);
        LeicaFlavor.installPuddingProVideoZoom(loader, PhysicalIdentity.actual(Build.DEVICE), true);
        installVideoMacroResolution(loader);
        installNativeStyles(loader);
        installSimulationGuide(loader);
        installLaunch(loader);
        CameraStartup.install(loader);
        LeicaFlavor.log("ULTRA_CAMERA_READY version=670005000 selector=native");
    }

    private static void installSimulationGuide(ClassLoader loader) {
        XposedHelpers.findAndHookMethod("E9.h", loader, "Gs", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                if (XposedHelpers.getIntField(param.thisObject, "s") == 0) return;
                // The Ultra picker only fills the card fields. Its separate guide needs a
                // description, a sample image, and an icon for each simulation.
                View title = (View) XposedHelpers.getObjectField(param.thisObject, "t");
                if (title == null) return;
                Context context = title.getContext();
                List<?> rows = (List<?>) XposedHelpers.getObjectField(param.thisObject, "R");
                if (rows == null) return;
                for (Object row : rows) {
                    String style = (String) XposedHelpers.getObjectField(row, "r");
                    if (style == null) continue;
                    int description = switch (style) {
                        case "M10R" -> 0x7f140933;
                        case "M3" -> 0x7f140934;
                        case "M9" -> 0x7f140935;
                        default -> 0;
                    };
                    if (description == 0) continue;
                    XposedHelpers.setObjectField(row, "n", description);
                }
                try {
                    UltraPickerResources.attach(context);
                    for (Object row : rows) {
                        String style = (String) XposedHelpers.getObjectField(row, "r");
                        if (style == null || !Set.of("M3", "M9", "M10R").contains(style)) continue;
                        String asset = style.toLowerCase(Locale.ROOT);
                        XposedHelpers.setObjectField(row, "h", UltraPickerResources.id(context, asset + "_example", "drawable"));
                        XposedHelpers.setObjectField(row, "i", UltraPickerResources.id(context, asset + "_icon", "drawable"));
                        XposedHelpers.setObjectField(row, "c", UltraPickerResources.id(context, asset + "_label_icon", "drawable"));
                    }
                } catch (Exception | LinkageError failure) {
                    LeicaFlavor.log("ULTRA_SIMULATION_GUIDE_IMAGES_UNAVAILABLE " + failure);
                }
            }
        });
    }

    private static void installPhysicalRearLayout(ClassLoader loader) throws ReflectiveOperationException {
        Class<?> layout = XposedHelpers.findClass("L2.c", loader);
        // The theme factory is cached before opening the rear activity. Use its
        // native standard menu fragment and item provider on the rear display.
        String stockMenu = XposedHelpers.findClass("q5.W", loader).getName();
        Class<?> stockItemsClass = XposedHelpers.findClass("t9.t", loader);
        Object stockItems = allocateStockProvider(stockItemsClass);
        XposedHelpers.findAndHookMethod("C9.o", loader, "a", rearProvider(layout, stockMenu));
        XposedHelpers.findAndHookMethod("C9.j", loader, "e", rearProvider(layout, stockItems));
        XposedHelpers.findAndHookMethod("q5.Q", loader, "configFragmentData",
                XposedHelpers.findClass("Z1.b", loader), new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam param) {
                        if (!param.hasThrowable() && Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0")))
                            XposedHelpers.callMethod(param.args[0], "a", 1, new int[]{241});
                    }
                });

        // Keep the second-screen grid and submenu hit targets from q5.W, and
        // restore the LC palette and card drawable through the native binders.
        Class<?> palette = XposedHelpers.findClass("g2.b", loader);
        XposedHelpers.findAndHookMethod("q5.Q", loader, "Gt", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                if (!Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) return;
                View panel = (View) XposedHelpers.getObjectField(param.thisObject, "o");
                View blur = (View) XposedHelpers.getObjectField(param.thisObject, "p");
                panel.setBackgroundColor((int) XposedHelpers.callStaticMethod(palette, "a", LEICA_MENU_BACKGROUND));
                panel.setClipToOutline(false);
                XposedHelpers.callMethod(blur, "setEnableBlur", false);
                blur.setBackground(null);
                blur.setVisibility(View.GONE);
                param.setResult(null);
            }
        });
        XposedHelpers.findAndHookMethod("q5.W", loader, "Zs", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || !Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) return;
                Resources res = (Resources) XposedHelpers.callMethod(param.thisObject, "getResources");
                GradientDrawable border = (GradientDrawable) res.getDrawable(LEICA_MENU_ITEM_FRAME, null).mutate();
                border.setStroke(res.getDimensionPixelSize(LEICA_MENU_BORDER_WIDTH),
                        (int) XposedHelpers.callStaticMethod(palette, "a", LEICA_MENU_BORDER_COLOR));
                param.setResult(border);
            }
        });
        Class<?> blurView = XposedHelpers.findClass("com.xiaomi.camera.ui.blur.BlurBackgroundView", loader);
        Class<?> menuCell = XposedHelpers.findClass("q5.b0", loader);
        XposedHelpers.findAndHookMethod("q5.c", loader, "v", ViewGroup.class, int.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || param.getResult() == null
                        || !Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) return;
                View cell = (View) XposedHelpers.getObjectField(param.getResult(), "itemView");
                if (!menuCell.isInstance(cell)) return;
                // Match the wide Leica frame in the standalone RearMenu patch.
                View frame = (View) XposedHelpers.callMethod(cell, "getBgLayout");
                View icon = (View) XposedHelpers.callMethod(cell, "getIcon");
                Resources resources = cell.getResources();
                float density = resources.getDisplayMetrics().density;
                ViewGroup.LayoutParams frameParams = frame.getLayoutParams();
                frameParams.width = resources.getDimensionPixelSize(REAR_MENU_CELL_WIDTH) - Math.round(8 * density);
                frameParams.height = Math.round(40 * density);
                frame.setLayoutParams(frameParams);
                int padding = Math.max(0, (frameParams.height - icon.getLayoutParams().height) / 2);
                frame.setPadding(frame.getPaddingLeft(), padding, frame.getPaddingRight(), padding);

                View label = cell.findViewById(REAR_MENU_LABEL_CONTAINER);
                ViewGroup.MarginLayoutParams labelParams = (ViewGroup.MarginLayoutParams) label.getLayoutParams();
                labelParams.topMargin += Math.round(4 * density);
                label.setLayoutParams(labelParams);
            }
        });
        XposedHelpers.findAndHookMethod("com.android.camera2.compat.theme.custom.mm.top.LabelItemViewMM", loader,
                "a", boolean.class, XposedHelpers.findClass("com.android.camera.data.data.d", loader),
                int.class, Drawable.class, XposedHelpers.findClass("c5.k", loader), int.class, new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam param) {
                        if (param.hasThrowable() || !(param.args[3] instanceof GradientDrawable)
                                || !Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) return;
                        View iconFrame = (View) XposedHelpers.getObjectField(param.thisObject, "b");
                        if (!blurView.isInstance(iconFrame)) return;
                        GradientDrawable border = (GradientDrawable) param.args[3];
                        XposedHelpers.callMethod(iconFrame, "setCornerRadius", border.getCornerRadius());
                        iconFrame.setClipToOutline(false);
                    }
                });
        for (String method : List.of("b", "t")) {
            XposedHelpers.findAndHookMethod(stockItemsClass, method, boolean.class, boolean.class,
                    new XC_MethodHook() {
                        @Override protected void afterHookedMethod(MethodHookParam param) {
                            if (param.thisObject == stockItems && !param.hasThrowable()) {
                                int color = method.equals("b") ? LEICA_MENU_TEXT_COLOR : LEICA_MENU_ICON_COLOR;
                                param.setResult(XposedHelpers.callStaticMethod(palette, "a", color));
                            }
                        }
                    });
        }
    }

    private static void installPhysicalRearFilters(ClassLoader loader) throws ReflectiveOperationException {
        Class<?> layout = XposedHelpers.findClass("L2.c", loader);
        Object stockEffects = allocateStockProvider(XposedHelpers.findClass("t9.v", loader));
        Object stockFilterData = allocateStockProvider(XposedHelpers.findClass("k2.c", loader));
        XposedHelpers.findAndHookMethod("C9.j", loader, "a", rearProvider(layout, stockEffects));
        XposedHelpers.findAndHookMethod("l2.a", loader, "c", rearProvider(layout, stockFilterData));
        XposedHelpers.findAndHookMethod("S9.g", loader, "Jt", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || !Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) return;
                ImageView indicator = (ImageView) XposedHelpers.getObjectField(param.thisObject, "N");
                if (indicator != null) {
                    indicator.setColorFilter(indicator.getContext().getColor(LEICA_FILTER_SELECTION), PorterDuff.Mode.SRC_IN);
                }
            }
        });
    }

    private static XC_MethodHook rearProvider(Class<?> layout, Object provider) {
        return new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                if (Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"))) param.setResult(provider);
            }
        };
    }

    private static Object allocateStockProvider(Class<?> provider) throws ReflectiveOperationException {
        // R8 inlines the constructors of these stateless providers into the factory.
        Class<?> allocator = Class.forName("sun.misc.Unsafe");
        Field instance = allocator.getDeclaredField("theUnsafe");
        instance.setAccessible(true);
        return allocator.getMethod("allocateInstance", Class.class).invoke(instance.get(null), provider);
    }

    private static void installWatermarkIdentity(ClassLoader loader) {
        Class<?> identity = XposedHelpers.findClass("Te.c", loader);
        XposedHelpers.findAndHookMethod("Te.b", loader, "x", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || !(param.getResult() instanceof String[])) return;
                String[] original = (String[]) param.getResult();
                // This is the same process-specific marketing name used by native EXIF.
                String market = (String) XposedHelpers.getStaticObjectField(identity, "h");
                param.setResult(LeicaFlavor.watermarkIdentity(original, market, Build.MODEL));
            }
        });
        DisplayIdentity.installCurrentLogo(loader, identity);
    }

    private static void installUltraLeicaWatermarks(ClassLoader loader) {
        Class<?> item = XposedHelpers.findClass("com.xiaomi.cam.watermark.a", loader);
        // The cloud ID filter and the LCC theme filter run independently.
        XC_MethodHook retainBundledTemplate = new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                Object template = param.args[0];
                if (!item.isInstance(template)) return;
                String id = (String) XposedHelpers.callMethod(template, "U");
                if (id == null || !ULTRA_LEICA_WATERMARKS.contains(id)) return;
                Path directory = (Path) XposedHelpers.getObjectField(template, "a");
                if (directory != null && directory.endsWith("watermarks/leica/" + id)) param.setResult(false);
            }
        };
        XposedHelpers.findAndHookMethod("Rg.v", loader, "invoke", Object.class, retainBundledTemplate);
        XposedHelpers.findAndHookMethod("Rg.B", loader, "invoke", Object.class, retainBundledTemplate);

        Class<?> assets = XposedHelpers.findClass("W8.a", loader);
        XposedHelpers.findAndHookMethod(assets, "k", Context.class, File.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || !(param.args[1] instanceof File directory)
                        || !"watermarks".equals(directory.getName()) || !directory.isDirectory()) return;
                Context context = (Context) param.args[0];
                // Keep the app's copy marker, cloud list, current selection and userData.
                synchronized (assets) {
                    for (String id : ULTRA_LEICA_WATERMARKS) {
                        String path = "leica/" + id;
                        File template = new File(directory, path);
                        boolean missing = !new File(template, "config.json").isFile();
                        XposedHelpers.callStaticMethod(assets, "b", context, "watermarks/" + path, template, false);
                        if (missing && new File(template, "config.json").isFile()) {
                            LeicaFlavor.log("ULTRA_LEICA_WATERMARK_RESTORED id=" + id);
                        }
                    }
                }
            }
        });
    }

    private static void installPhysicalFeatures(ClassLoader loader, Class<?> feature) {
        Class<?> factory = XposedHelpers.findClass("Av.c", loader);
        Class<?> resolver = XposedHelpers.findClass("eg.c", loader);
        XposedHelpers.findAndHookMethod(factory, "k", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                if (XposedHelpers.getStaticObjectField(factory, "b") != null) return;
                try {
                    String device = PhysicalIdentity.nativeGetprop("ro.product.device");
                    if (device == null || !Set.of("popsicle", "pandora", "pudding", "myron").contains(device)) return;
                    String name = device.substring(0, 1).toUpperCase(Locale.ROOT) + device.substring(1);
                    Class<?> hardware = (Class<?>) XposedHelpers.callStaticMethod(resolver, "a", "com.mi.device." + name);
                    if (!feature.isAssignableFrom(hardware) || hardware.getClassLoader() != loader) return;
                    Object configuration = XposedHelpers.newInstance(hardware);
                    XposedHelpers.setStaticObjectField(factory, "c", device);
                    XposedHelpers.setStaticObjectField(factory, "a", Boolean.FALSE);
                    XposedHelpers.setStaticObjectField(factory, "b", configuration);
                    param.setResult(configuration);
                    LeicaFlavor.log("ULTRA_CAMERA_HARDWARE device=" + device);
                } catch (Throwable failure) {
                    LeicaFlavor.log("ULTRA_CAMERA_HARDWARE unavailable: " + failure);
                }
            }
        });
    }

    private static void installVideoMacroResolution(ClassLoader loader) {
        Class<?> videoRouting = XposedHelpers.findClass("C2.c", loader);
        Class<?> cameraSettings = XposedHelpers.findClass("com.android.camera.data.data.j", loader);
        Class<?> cameras = XposedHelpers.findClass("x6.f", loader);
        XposedHelpers.findAndHookMethod(videoRouting, "c", int.class, int.class, boolean.class,
                new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam param) {
                        if (param.hasThrowable() || (int) param.args[0] != 0
                                || (int) param.args[1] != VIDEO_MODE || !Integer.valueOf(-1).equals(param.getResult())
                                || !Boolean.TRUE.equals(XposedHelpers.callStaticMethod(cameraSettings, "M0", VIDEO_MODE))) return;
                        Object adapter = XposedHelpers.callStaticMethod(cameras, "V");
                        int ultrawide = (int) XposedHelpers.callMethod(adapter, "l");
                        if (ultrawide >= 0 && XposedHelpers.callMethod(adapter, "Q", ultrawide) != null) {
                            param.setResult(ultrawide);
                            LeicaFlavor.log("VIDEO_MACRO_ULTRAWIDE id=" + ultrawide);
                        }
                    }
                });
    }

    private static void installNativeStyles(ClassLoader loader) {
        Class<?> item = XposedHelpers.findClass("com.android.camera.data.data.d", loader);
        // The native component implements the erased component-initialization interface.
        XposedHelpers.findAndHookMethod("s2.B", loader, "O", Object.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) throws Throwable {
                if (param.hasThrowable() || !m10rReady()) return;
                @SuppressWarnings("unchecked")
                List<Object> rows = (List<Object>) XposedHelpers.callMethod(param.thisObject, "getItems");
                if (rows == null || rows.size() != 2) return;
                Object m9 = rows.get(0);
                if (!"M9".equals(XposedHelpers.getObjectField(m9, "r"))
                        || !"M3".equals(XposedHelpers.getObjectField(rows.get(1), "r"))) return;
                Context context = (Context) XposedHelpers.callStaticMethod(
                        XposedHelpers.findClass("android.app.ActivityThread", null), "currentApplication");
                if (context == null) return;
                UltraPickerResources.attach(context);
                // The optimized APK builds its rows inline and omits a callable constructor.
                Object m10r;
                XposedHelpers.setObjectField(param.thisObject, "mItems", null);
                try {
                    XposedBridge.invokeOriginalMethod(param.method, param.thisObject, param.args);
                    m10r = ((List<?>) XposedHelpers.getObjectField(param.thisObject, "mItems")).get(0);
                } finally {
                    XposedHelpers.setObjectField(param.thisObject, "mItems", rows);
                }
                XposedHelpers.setObjectField(m10r, "r", "M10R");
                item.getField("g").setInt(m10r, UltraPickerResources.id(context, "m10r_photo", "drawable"));
                item.getField("l").setInt(m10r, UltraPickerResources.id(context, "m10r_name", "string"));
                rows.add(1, m10r);
            }
        });
        XposedHelpers.findAndHookMethod("e6.q", loader, "v", XposedHelpers.findClass("e6.q$a", loader),
                int.class, new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam param) throws IllegalAccessException,
                            NoSuchFieldException {
                        if (param.hasThrowable()) return;
                        List<?> rows = (List<?>) XposedHelpers.getObjectField(param.thisObject, "b");
                        Object row = rows.get((int) param.args[1]);
                        if (!"M10R".equals(XposedHelpers.getObjectField(row, "r"))) return;
                        boolean leica = XposedHelpers.getBooleanField(param.thisObject, "d");
                        ImageView photo = (ImageView) XposedHelpers.getObjectField(param.args[0], leica ? "j" : "e");
                        UltraPickerResources.alignPhoto(photo, item.getField("g").getInt(rows.get(0)));
                    }
                });
        XposedHelpers.findAndHookMethod("e6.m", loader, "initView", View.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) throws Exception {
                if (m10rReady()) UltraPickerResources.attach(((View) param.args[0]).getContext());
            }
        });
        Class<?> legendary = XposedHelpers.findClass("com.android.camera.features.mode.legendary.LegendaryModule", loader);
        Class<?> module = XposedHelpers.findClass("com.android.camera.module.X", loader);
        Class<?> panels = XposedHelpers.findClass("T6.j0", loader);
        Class<?> busy = XposedHelpers.findClass("X6.c", loader);
        XposedHelpers.findAndHookMethod("A4.v1", loader, "yt", View.class, module, boolean.class,
                new XC_MethodHook() {
                    @Override protected void beforeHookedMethod(MethodHookParam param) {
                        View button = (View) param.args[0];
                        Object owner = param.args[1];
                        if (owner == null || owner.getClass() != legendary || button == null) return;
                        int tag = button.getResources().getIdentifier("picker_type", "id", LeicaFlavor.PACKAGE);
                        if (tag == 0 || !Integer.valueOf(STYLE_PICKER).equals(button.getTag(tag))) return;
                        if (!button.isEnabled() || Boolean.TRUE.equals(XposedHelpers.callStaticMethod(busy, "b"))
                                || XposedHelpers.getBooleanField(param.thisObject, "O")) return;
                        Object controller = ((Optional<?>) XposedHelpers.callStaticMethod(panels, "a")).orElse(null);
                        if (controller == null) return;
                        boolean open = (boolean) XposedHelpers.callMethod(controller, "d", BOTTOM_PANEL, STYLE_FRAGMENT);
                        XposedHelpers.callMethod(controller, "g", BOTTOM_PANEL, STYLE_FRAGMENT, open ? 3 : 2);
                        param.setResult(null);
                    }
                });
    }

    private static boolean m10rReady() throws Exception {
        String profile = StartupProperties.read("sys.leica_camera.profile");
        if (profile.equals("pandora-os4050") || profile.equals("pandora-os4060")) return true;
        String runtime = StartupProperties.read("sys.leica_camera.runtime");
        if (profile.equals("pandora-os4080")) return runtime.matches("ready:[1-9][0-9]*");
        return M10RDeviceSupport.bridgeReady(profile, runtime,
                StartupProperties.read("sys.leica_camera.m10r_ready"));
    }

    private static void installLaunch(ClassLoader loader) {
        Class<?> camera = XposedHelpers.findClass("com.android.camera.Camera", loader);
        Class<?> start = XposedHelpers.findClass("com.android.camera.module.loader.base.StartControl", loader);
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera, "onResume"), new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.thisObject.getClass() == camera) selectMoment((Activity) param.thisObject, start);
            }
        });
        XposedHelpers.findAndHookMethod(camera, "onNewIntent", Intent.class, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                selectMoment((Activity) param.thisObject, start);
            }
        });
    }

    private static void selectMoment(Activity activity, Class<?> start) {
        Intent intent = activity.getIntent();
        if (intent == null || !intent.getBooleanExtra(MOMENT_INTENT, false)) return;
        View decor = activity.getWindow().peekDecorView();
        if (decor == null) return;
        intent.removeExtra(MOMENT_INTENT);
        decor.post(() -> {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            Object request = XposedHelpers.callStaticMethod(start, "create", LEGENDARY_MODE);
            XposedHelpers.callMethod(activity, "o8", request);
        });
    }
}
