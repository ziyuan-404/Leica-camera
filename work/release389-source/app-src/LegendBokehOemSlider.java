package com.kobbin.leicaflavor;

import android.app.Activity;
import android.util.AttributeSet;
import android.view.View;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.function.BiConsumer;

/** Uses the camera's real OEM tick renderer and gesture engine; no Canvas substitute. */
final class LegendBokehOemSlider {
    final View view;
    private final Object adapter;
    private final Class<?> parameters;
    private final BiConsumer<Integer, Boolean> listener;
    private boolean updating;
    private int count, selected;
    private float spacing;
    private boolean configured;

    LegendBokehOemSlider(Activity activity, int spacingPx, int color,
            BiConsumer<Integer, Boolean> listener) throws Exception {
        this.listener = listener; spacing = spacingPx;
        ClassLoader loader = activity.getClass().getClassLoader();
        Class<?> tick = Class.forName("com.android.camera.ui.TickSeekbar", false, loader);
        Class<?> base = Class.forName("micamx.compat.ui.widget.seekbar.e", false, loader);
        Class<?> draw = Class.forName("micamx.compat.ui.widget.seekbar.d", false, loader);
        Class<?> drawBase = Class.forName("micamx.compat.ui.widget.seekbar.e$a", false, loader);
        Class<?> style = Class.forName("micamx.compat.ui.widget.seekbar.d$a", false, loader);
        Class<?> change = Class.forName("micamx.compat.ui.widget.seekbar.a$a", false, loader);
        parameters = Class.forName("Ww.c", false, loader);
        if (!base.isAssignableFrom(tick) || draw.getSuperclass() != drawBase
                || !style.isInterface() || !change.isInterface()) throw new IllegalStateException("OEM slider ABI mismatch");
        view = (View)tick.getConstructor(android.content.Context.class, AttributeSet.class).newInstance(activity, null);
        adapter = draw.getConstructor().newInstance();
        drawBase.getField("a").set(adapter, parameters.getConstructor(float.class, float.class, int.class, int.class, int.class, int.class)
                .newInstance(1f, spacing, 0, 1, 0, 17));
        final float density = activity.getResources().getDisplayMetrics().density;
        Object tickStyle = Proxy.newProxyInstance(loader, new Class<?>[]{style}, (proxy, method, args) -> {
            switch (method.getName()) {
                case "a": return Boolean.FALSE;
                case "b": return 0.0f;
                case "c": return 0x99ffffff;
                case "d": return (((Integer)args[0]) % 3 == 0 ? 15f : 10f) * density;
                case "hashCode": return System.identityHashCode(proxy);
                case "equals": return proxy == args[0];
                case "toString": return "LegendOEMTickStyle";
                default: throw new IllegalStateException(method.getName());
            }
        });
        draw.getField("c").set(adapter, tickStyle);
        call("setIndicatorColor", int.class, color);
        call("setIndicatorWidth", float.class, 1.5f * density);
        call("setIndicatorHeight", float.class, 20f * density);
        call("setTickWidth", float.class, density);
        call("setTickHeight", float.class, 10f * density);
        call("setTickBottom", float.class, 0f);
        call("setTickColor", int.class, 0x99ffffff);
        call("setShowIndicator", boolean.class, true);
        call("setSupportAdsorption", boolean.class, false);
        Object changes = Proxy.newProxyInstance(loader, new Class<?>[]{change}, (proxy, method, args) -> {
            String name = method.getName();
            if ("hashCode".equals(name)) return System.identityHashCode(proxy);
            if ("equals".equals(name)) return proxy == args[0];
            if ("toString".equals(name)) return "LegendOEMTickListener";
            if (updating || count == 0) return null;
            if ("b".equals(name) || "c".equals(name)) {
                int index = Math.max(0, Math.min(count - 1, Math.round(((Number)args[1]).floatValue() / 3f)));
                if (index != selected) { selected = index; listener.accept(index, false); }
            } else if ("d".equals(name)) {
                setSelection(selected); listener.accept(selected, true);
            }
            return null;
        });
        base.getMethod("setAdapter", drawBase).invoke(view, adapter);
        view.getClass().getMethod("setOnSeekBarChangeListener", change).invoke(view, changes);
        view.setContentDescription("光圈调节");
    }

    void setValues(int count, int selected, int spacingPx) throws Exception {
        if (count < 1 || selected < 0 || selected >= count) throw new IllegalArgumentException("OEM aperture indices");
        if (configured && this.count == count && this.spacing == spacingPx) {
            if (this.selected != selected) setSelection(selected);
            return;
        }
        this.count = count; this.selected = selected; this.spacing = spacingPx;
        Object config = parameters.getConstructor(float.class, float.class, int.class, int.class, int.class, int.class)
                .newInstance(1f, spacing, 0, Math.max(1, (count - 1) * 3), selected * 3, 17);
        Class<?> type = adapter.getClass().getSuperclass();
        type.getField("a").set(adapter, config);
        updating = true;
        try {
            view.getClass().getMethod("setAdapter", type).invoke(view, adapter);
            call("setProgress", int.class, selected * 3);
        } finally { updating = false; }
        configured = true;
        view.invalidate();
    }

    void setSelection(int index) throws Exception {
        if (index < 0 || index >= count) return;
        selected = index; updating = true;
        try { call("setProgress", int.class, index * 3); }
        finally { updating = false; }
    }

    private void call(String name, Class<?> argument, Object value) throws Exception {
        Method method = view.getClass().getMethod(name, argument); method.invoke(view, value);
    }
}
