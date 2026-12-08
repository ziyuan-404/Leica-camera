package com.kobbin.leicaflavor;

import tv.u;

final class FallbackCheck {
    static void test(String version) {
        TeleRoutingCheck.hook("pandora", version, "pandora-os4060", 1.602259f, 1.729611f);
        byte[] source = new byte[GuardCheck.SIZE * GuardCheck.SIZE * 4];
        for (int pos = 0; pos < source.length; pos += 4) {
            source[pos] = (byte) 180; source[pos + 1] = (byte) 140;
            source[pos + 2] = (byte) 95; source[pos + 3] = (byte) 255;
        }
        GuardCheck.source = source;
        int fallback = M9NeutralCorrection.testFallbackCalls;
        int tele = M9NeutralCorrection.testTeleCalls;
        GuardCheck.render(new u("Legend.M9", 3));
        GuardCheck.require(M9NeutralCorrection.testFallbackCalls > fallback, "tele fallback missing " + version);
        GuardCheck.require(M9NeutralCorrection.testTeleCalls == tele + 1, "tele residual missing " + version);
        fallback = M9NeutralCorrection.testFallbackCalls;
        tele = M9NeutralCorrection.testTeleCalls;
        GuardCheck.require(GuardCheck.render(new u("Legend.M9", 1)) == null, "main should remain unchanged " + version);
        GuardCheck.require(GuardCheck.render(new u("Legend.M9", 2)) == null, "ultra should remain unchanged " + version);
        GuardCheck.require(GuardCheck.render(new u("Legend.M10R", 3)) == null, "non-V1 should remain unchanged " + version);
        GuardCheck.require(M9NeutralCorrection.testFallbackCalls == fallback, "non-tele fallback " + version);
        GuardCheck.require(M9NeutralCorrection.testTeleCalls == tele, "non-tele residual " + version);
    }
    public static void main(String[] args) {
        test("OS4.0.4.0.XBLCNXM");
        test("OS4.0.6.0.XBLCNXM");
        TeleRoutingCheck.hook("pudding", "MOCK", "pudding-os4060", 1.56f, 1.76f);
        android.graphics.Bitmap invalidGeometry = LandscapeCheck.image(120, 240, 115);
        byte[] before = GuardCheck.pixels(invalidGeometry);
        de.robv.android.xposed.XC_MethodHook.MethodHookParam param = new de.robv.android.xposed.XC_MethodHook.MethodHookParam(new u("Legend.M9", 3), invalidGeometry);
        int tele = M9NeutralCorrection.testTeleCalls;
        de.robv.android.xposed.XposedBridge.hook.run(param);
        GuardCheck.require(java.util.Arrays.equals(before, GuardCheck.pixels((android.graphics.Bitmap) param.getResult())), "invalid geometry changed image");
        GuardCheck.require(M9NeutralCorrection.testTeleCalls == tele, "invalid geometry reached tele processing");
        for (String version : new String[]{"OS4.0.4.0.XBLCNXM", "OS4.0.6.0.XBLCNXM"}) {
            TeleRoutingCheck.hook("pandora", version, "pandora-os4060", 1.602259f, 1.729611f);
            TestInputs.sourceColor = android.graphics.ColorSpace.OTHER_RGB;
            int calls = M9NeutralCorrection.testTeleCalls;
            int fallbacks = M9NeutralCorrection.testFallbackCalls;
            GuardCheck.require(GuardCheck.render(new u("Legend.M9", 3)) == null, "legacy mismatched RGB changed " + version);
            GuardCheck.require(M9NeutralCorrection.testTeleCalls == calls && M9NeutralCorrection.testFallbackCalls == fallbacks,
                    "legacy mismatched RGB allowed " + version);
        }
        TeleRoutingCheck.hook("pudding", "MOCK", "pudding-os4060", 1.56f, 1.76f);
        TestInputs.sourceColor = android.graphics.ColorSpace.NON_RGB;
        int calls = M9NeutralCorrection.testTeleCalls;
        int fallbacks = M9NeutralCorrection.testFallbackCalls;
        GuardCheck.require(GuardCheck.render(new u("Legend.M9", 3)) == null, "non-RGB source changed");
        GuardCheck.require(M9NeutralCorrection.testTeleCalls == calls && M9NeutralCorrection.testFallbackCalls == fallbacks,
                "non-RGB source allowed");
        TestInputs.sourceColor = android.graphics.ColorSpace.COMMON_RGB;
        System.out.println("PASS missing-neutral fallback; non-tele, geometry and color-space exceptions unchanged");
    }
}
