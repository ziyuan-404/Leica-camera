package com.kobbin.leicaflavor;
import android.content.Context;
public class M10RLegendStylePanel {
    static int archives, carriers;
    static void onResourceArchiveReady(Context context, ClassLoader loader, String modulePath) { archives++; }
    static void onBottomResourcesReady(Context context, ClassLoader loader) { carriers++; }
}
