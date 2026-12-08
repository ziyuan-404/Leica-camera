package com.kobbin.leicaflavor;

import android.os.Build;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.callbacks.XC_LoadPackage;
import tv.b;
import tv.u;
import tv.l;
import tv.v;

final class TeleRoutingCheck {
    static void hook(String device, String version, String profile, float red, float blue) {
        Build.DEVICE = device;
        Build.VERSION.INCREMENTAL = version;
        StartupProperties.profile = profile;
        TestInputs.awbRed = red;
        TestInputs.awbBlue = blue;
        XposedBridge.hook = null;
        M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
        GuardCheck.require(XposedBridge.hook != null, "missing editor hook " + device + "/" + version);
    }

    static void route(b owner, boolean expected, String name) {
        int before = M9NeutralCorrection.testTeleCalls;
        GuardCheck.render(owner);
        int calls = M9NeutralCorrection.testTeleCalls - before;
        GuardCheck.require(calls == (expected ? 1 : 0), name + " calls=" + calls);
    }

    static void negativeCases(String profile) {
        route(new u("Legend.M9", 1), false, profile + " main");
        route(new u("Legend.M9", 2), false, profile + " ultrawide");
        route(new u("Legend.M9", 0), false, profile + " missing sensor");
        route(new u("Legend.M9", 4), false, profile + " unsupported sensor");
        route(new u(null, 3), false, profile + " missing metadata");
        route(new u("Legend.M10R", 3), false, profile + " non M9 container");
        route(new v("Legend.M9", 3), false, profile + " non V1 renderer");
    }

    public static void main(String[] args) {
        GuardCheck.source = GuardCheck.pixels(GuardCheck.image(GuardCheck.LIGHT, 1, 1, false));
        for (String device : new String[]{"pandora", "pudding", "popsicle", "myron"}) {
            hook(device, "MOCK", device + "-os4060", 1.56f, 1.76f);
            route(new u("Legend.M9", 3), true, device + " V1 M9 tele");
            route(new l("Legend.M9", 3), true, device + " alternate V1 renderer");
            negativeCases(device);
        }
        for (String version : new String[]{"OS4.0.4.0.XBLCNXM", "OS4.0.6.0.XBLCNXM"}) {
            hook("pandora", version, "pandora-os4060", 1.602259f, 1.729611f);
            route(new u("Legend.M9", 3), true, "known-AWB tele " + version);
            negativeCases("known-AWB " + version);
            TestInputs.awbRed = 0;
            route(new u("Legend.M9", 3), false, "invalid AWB " + version);
        }
        LeicaFlavor.sha = "different-editor";
        XposedBridge.hook = null;
        M9NeutralPostprocess.install(new XC_LoadPackage.LoadPackageParam());
        GuardCheck.require(XposedBridge.hook == null, "wrong editor SHA accepted");
        System.out.println("PASS four-device tele-only routing, Pandora legacy/modern, invalid metadata and editor SHA");
    }
}
