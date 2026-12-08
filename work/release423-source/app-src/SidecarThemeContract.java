package com.kobbin.leicaflavor;

import android.content.res.Resources;

/** Builds a framework-initialized theme owned by the exact sidecar Resources object. */
final class SidecarThemeContract {
    private SidecarThemeContract() {}

    static Resources.Theme create(Resources resources) {
        if (resources == null) throw new IllegalArgumentException("sidecar Resources is null");
        Resources.Theme theme = resources.newTheme();
        requireSameSource(resources, theme);
        theme.applyStyle(android.R.style.Theme_Material, true);
        requireSameSource(resources, theme);
        return theme;
    }

    static void requireSameSource(Resources resources, Resources.Theme theme) {
        if (resources == null || theme == null || theme.getResources() != resources)
            throw new IllegalStateException("Theme is not owned by the sidecar Resources");
    }
}
