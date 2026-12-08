package com.kobbin.leicaflavor;

import android.graphics.Bitmap;
import android.graphics.ColorSpace;
import android.os.Build;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.callbacks.XC_LoadPackage;
import java.util.Arrays;
import tv.b;
import tv.l;
import tv.u;
import tv.v;

final class GuardCheck {
    static final int SIZE = 240;
    static final int[] LIGHT = {44, 72, 111, 151, 195, 222};
    static byte[] source;

    static void require(boolean ok, String scenario) {
        if (!ok) throw new AssertionError(scenario);
    }

    static Bitmap image(int[] light, double red, double blue, boolean colors) {
        byte[] data = new byte[SIZE * SIZE * 4];
        for (int y = 0; y < SIZE; y++) {
            for (int x = 0; x < SIZE; x++) {
                int value = light[y * light.length / SIZE];
                int p = (y * SIZE + x) * 4;
                double sourceRed = colors && x >= SIZE / 2 ? 1.38 : 1.0;
                double sourceBlue = colors && x >= SIZE / 2 ? .72 : 1.0;
                data[p] = (byte) Math.min(255, Math.round(value * sourceRed * red));
                data[p + 1] = (byte) value;
                data[p + 2] = (byte) Math.min(255, Math.round(value * sourceBlue * blue));
                data[p + 3] = (byte) 255;
            }
        }
        return new Bitmap(SIZE, SIZE, ColorSpace.COMMON_RGB, data);
    }

    static M9NeutralCorrection.Model estimate(Bitmap original, Bitmap enhanced) {
        return M9NeutralCorrection.estimateMeasured(original, enhanced, SIZE, SIZE);
    }

    static double error(byte[] rgb, int channel) {
        double total = 0;
        for (int i = 0; i < rgb.length; i += 4)
            total += Math.abs((rgb[i + channel] & 255) / (double) (rgb[i + 1] & 255) - 1);
        return total / (rgb.length / 4);
    }

    static byte[] pixels(Bitmap image) {
        byte[] data = new byte[image.getByteCount()];
        image.copyPixelsToBuffer(java.nio.ByteBuffer.wrap(data));
        return data;
    }

    static void checkMeasured() {
        Bitmap neutral = image(LIGHT, 1, 1, false);
        Bitmap red = image(LIGHT, 1.23, 1, false);
        Bitmap blue = image(LIGHT, 1, .82, false);
        M9NeutralCorrection.Model redModel = estimate(neutral, red);
        M9NeutralCorrection.Model blueModel = estimate(neutral, blue);
        require(redModel.activeBins >= 3 && redModel.red[2] < -.1 && redModel.blue[2] == 0, "red excess");
        require(blueModel.activeBins >= 3 && blueModel.red[2] == 0 && blueModel.blue[2] > .1, "blue loss");
        redModel.sensorType = 2;
        blueModel.sensorType = 3;
        blueModel.teleDaylight = true;
        M9NeutralCorrection.apply(red, SIZE, redModel, 1);
        M9NeutralCorrection.apply(blue, SIZE, blueModel, 1);
        require(error(pixels(red), 0) < .015 && error(pixels(red), 2) < .015, "red reduced without side tint");
        require(error(pixels(blue), 2) < .015 && error(pixels(blue), 0) < .015, "blue restored without tele tint");
        require(estimate(neutral, image(LIGHT, 1, 1, false)).activeBins == 0, "neutral unchanged");
        Bitmap mixed = image(LIGHT, 1, 1, true);
        require(estimate(mixed, image(LIGHT, 1, 1, true)).activeBins == 0, "mixed scene unchanged");
        require(estimate(mixed, image(LIGHT, 1.23, 1, true)).activeBins >= 3, "mixed scene red excess");
        int[] twoBands = {68, 143};
        require(estimate(image(twoBands, 1, 1, false), image(twoBands, 1.23, 1, false)).activeBins == 0,
                "two sampled bins insufficient");
        Bitmap saturated = image(LIGHT, 1.38, .72, false);
        reject(saturated, saturated, "no neutral samples");
        byte[] few = pixels(saturated);
        for (int y = 0; y < 18; y++) {
            for (int x = 0; x < 18; x++) {
                int p = (y * SIZE + x) * 4;
                few[p] = few[p + 1];
                few[p + 2] = few[p + 1];
            }
        }
        reject(new Bitmap(SIZE, SIZE, ColorSpace.COMMON_RGB, few),
                image(LIGHT, 1.23, 1, false), "neutral samples below spatial and count limits");
        int[] low = {12, 19, 24};
        reject(image(low, 1, 1, false), image(low, 1.23, 1, false), "low neutral samples");
    }

    static void reject(Bitmap source, Bitmap enhanced, String scenario) {
        try {
            estimate(source, enhanced);
            throw new AssertionError(scenario);
        } catch (IllegalArgumentException expected) {
            require("insufficient neutral reference".equals(expected.getMessage()), scenario);
        }
    }

    static byte[] render(b owner) {
        Bitmap originalResult = image(LIGHT, 1.23, 1, false);
        byte[] before = pixels(originalResult);
        XC_MethodHook.MethodHookParam param = new XC_MethodHook.MethodHookParam(owner, originalResult);
        XposedBridge.hook.run(param);
        byte[] after = pixels((Bitmap) param.getResult());
        return Arrays.equals(before, after) ? null : after;
    }

    public static void main(String[] args) {
        checkMeasured();
        source = pixels(image(LIGHT, 1, 1, false));
        String[] profiles = {"pandora", "pandora-os4020", "pandora-os4050", "pandora-os4060",
                "popsicle", "popsicle-os4020", "popsicle-os4050", "popsicle-os4060",
                "pudding", "pudding-os4020", "pudding-os4040", "pudding-os4050", "pudding-os4060",
                "myron-os4040", "myron-os4050", "myron-os4060"};
        for (String profile : profiles) {
            Build.DEVICE = profile.split("-")[0];
            StartupProperties.profile = profile;
            XposedBridge.hook = null;
            M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
            require(XposedBridge.hook != null, "hook " + profile);
            for (int sensor = 1; sensor <= 3; sensor++) {
                require(render(new u("Legend.M9", sensor)) != null, "V1 M9 " + profile + "/" + sensor);
            }
            require(render(new l("Legend.M9", 1)) != null, "M10R using V1 M9 container");
            require(render(new v("Legend.M9", 2)) == null, "V2 renderer excluded");
            require(render(new u("Legend.M10R", 2)) == null, "non-M9 container excluded");
            require(render(new u(null, 2)) == null, "missing descriptor excluded");
            require(render(new u("Legend.M9", 0)) == null, "missing sensor meta excluded");
            require(render(new u("Legend.M9", 4)) == null, "unknown sensor meta excluded");
        }
        // The historical Pandora routes require actual version and known AWB,
        // which the profile-name-only loop above does not exercise.
        Build.DEVICE = "pandora";
        for (String version : new String[]{"OS4.0.4.0.XBLCNXM", "OS4.0.6.0.XBLCNXM"}) {
            Build.VERSION.INCREMENTAL = version;
            StartupProperties.profile = "pandora-os4060";
            TestInputs.awbRed = 1.602259f;
            TestInputs.awbBlue = 1.729611f;
            XposedBridge.hook = null;
            M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
            require(XposedBridge.hook != null, "Pandora legacy hook " + version);
            require(render(new u("Legend.M9", 3)) != null, "Pandora known-AWB tele " + version);
        }
        TestInputs.awbRed = 1.56f;
        TestInputs.awbBlue = 1.76f;
        Build.VERSION.INCREMENTAL = "MOCK";
        Build.DEVICE = "nezha";
        XposedBridge.hook = null;
        M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
        require(XposedBridge.hook == null, "unsupported device");
        Build.DEVICE = "pudding";
        LeicaFlavor.sha = "different-editor";
        M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
        require(XposedBridge.hook == null, "wrong editor signature");
        System.out.println("PASS measured RGB gates, mocked four-device routing and historical Pandora tele branches");
    }
}
