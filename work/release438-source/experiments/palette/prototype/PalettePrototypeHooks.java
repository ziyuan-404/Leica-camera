package com.kobbin.leicaflavor;

import java.lang.reflect.Field;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedHelpers;

/**
 * Prototype hooks to unlock the built-in Color Palette ("调色盘" / "滤镜全面升级")
 * in signed stock Mi 17 Ultra Camera (6.7.000500.0 / 670005000)
 * and Gallery Editor (2.10.43.1.4 / 210994314).
 *
 * Integration points:
 * - Camera: call PalettePrototypeHooks.installCamera(loader) from UltraCameraCompatibility.install(loader)
 * - Editor: call PalettePrototypeHooks.installEditor(loader) from EditorLeicaIdentity.installCurrent(loader)
 */
final class PalettePrototypeHooks {
    private static final int STYLE_VERSION_PALETTE = 2;

    /**
     * Unlocks CamStyle / Color Palette in com.android.camera 6.7.000500.0 (670005000).
     *
     * Gate chain verified in 6.7.000500.0:
     *   Te.b.j() -> returns styleVersion (reads "camera.feature.styleVersion", default 0)
     *   -> w2.g0.r(mode) checks Te.b.j() >= 2
     *   -> com.android.camera.data.data.E.S0() returns w2.g0.a
     *   -> com.android.camera.features.mode.capture.r.f() opens 2993/2994 (FragmentCamStyleRear/FrontWorkspace)
     *   -> P.ov()/pv() opens 3136 (FragmentNewFilterStyle + ColorCardView) & 3539 (FragmentFilterCard)
     *   -> w2.g0.O() populates all 8 parameters (Vibrance, Tone, SoftLight, Temp, Tint, Noise, Sharpness, Vignette)
     *   -> w6.a resets all 8 parameter components when Te.b.j() >= 2
     *   -> Pf.c (MagicStringResources) automatically decrypts the 99 masked strings at runtime.
     */
    static void installCamera(ClassLoader loader) {
        try {
            XposedHelpers.findAndHookMethod("Te.b", loader, "j", new XC_MethodHook() {
                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    Object res = param.getResult();
                    int current = (res instanceof Integer) ? (Integer) res : 0;
                    if (current < STYLE_VERSION_PALETTE) {
                        param.setResult(STYLE_VERSION_PALETTE);
                    }
                }
            });
            // Fix Kotlin TODO() crash (pv.i: NotImplementedError) in EffectNameImageStyle.h(String)
            // when binding custom recipes / non-official CamStyle items in capture.C3370g.I().
            XposedHelpers.findAndHookMethod("com.android.camera.fragment.G", loader,
                    "h", String.class, XC_MethodReplacement.returnConstant(null));
            LeicaFlavor.log("PALETTE_CAMERA_READY version=670005000 styleVersion=" + STYLE_VERSION_PALETTE + " crashFix=G.h");
        } catch (Throwable failure) {
            LeicaFlavor.log("PALETTE_CAMERA_UNAVAILABLE " + failure);
        }
        try {
            PaletteFilterHooks.install(loader);
        } catch (RuntimeException | LinkageError failure) {
            LeicaFlavor.log("PALETTE_PHOTO_FILTERS_UNAVAILABLE " + failure);
        }
    }

    /**
     * Unlocks Color Palette ("滤镜全面升级" / ColorCardView) in com.miui.mediaeditor 2.10.43.1.4 (210994314).
     *
     * Gate chain verified in 210994314:
     *   ht.a.d (String[]) decodes to ["madrid", "venice", "hongkong"] (Xiaomi 18 series)
     *   bz.i0.e(String[]) checks if Build.DEVICE is in the array.
     *   ht.a.d is only used in 4 call sites:
     *     - h00.d.d0(a00.i)      : allows opening palette panel (a00.i.c)
     *     - d00.g.s(a00.f)       : shows palette edit icon on selected filter (collapsed)
     *     - e00.u.s(a00.f)       : shows palette edit icon on selected filter (expanded)
     *     - j00.j2$a$a.b(...)    : shows "滤镜全面升级" feature guide
     *
     * Matching by exact reference (param.args[0] == paletteDevices) ensures zero side effects
     * on other device arrays in ht.a (a, b, c).
     */
    static void installEditor(ClassLoader loader) {
        try {
            Class<?> deviceListClass = XposedHelpers.findClass("ht.a", loader);
            Field field = deviceListClass.getDeclaredField("d");
            field.setAccessible(true);
            final String[] paletteDevices = (String[]) field.get(null);
            if (paletteDevices == null) {
                LeicaFlavor.log("PALETTE_EDITOR_UNAVAILABLE ht.a.d is null");
                return;
            }
            XposedHelpers.findAndHookMethod("bz.i0", loader, "e", String[].class, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    if (param.args != null && param.args.length == 1 && param.args[0] == paletteDevices) {
                        param.setResult(Boolean.TRUE);
                    }
                }
            });
            LeicaFlavor.log("PALETTE_EDITOR_READY version=210994314 gatedCount=" + paletteDevices.length);
        } catch (Throwable failure) {
            LeicaFlavor.log("PALETTE_EDITOR_UNAVAILABLE " + failure);
        }
    }
}
