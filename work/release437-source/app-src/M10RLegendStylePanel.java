package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.Intent;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.AttributeSet;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.view.Window;
import android.widget.ImageView;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.PopupWindow;
import android.widget.TextView;
import com.kobbin.leicaflavor.hkbottomcandidate.resources.R;

import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;

/** 319 source-integration candidate: original mode-256 transaction plus gated M10R selection. */
public final class M10RLegendStylePanel {
    private static final String PACKAGE = "com.android.camera";
    private static final String CAMERA_APK_SHA = "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0";
    public static final boolean CANDIDATE_INTEGRATION_ENABLED = true;
    private static final boolean BOTTOM_CONTROL_HOOK_GATE = true;
    private static final boolean BOTTOM_CONTROL_CALLSITE_GATE = true;
    static final boolean M10R_CAPTURE_GATE = true;
    private static final String LEGENDARY_MODULE_CLASS = "com.android.camera.features.mode.legendary.LegendaryModule";
    private static final int PICKER_TAG_KEY = 0x7f0b0840;
    private static final int PICKER_TAG_VALUE = 0xd3;
    private static final int MODE = 256;
    private static final int ROOT = 0x7f0e0139, CARD = 0x7f0e013a;
    private static final String[] LABELS = {"M3", "M10R", "M9"};
    private static final String[] ALIASES = {"LEICA", "LEICA", "LEICA"};
    private static final int[] IMAGES = {0x7f080b27, 0x7f080b22, 0x7f080b2c};
    private static final Map<Activity, Panel> PANELS = Collections.synchronizedMap(new WeakHashMap<>());
    private static final Map<ViewGroup, java.lang.ref.WeakReference<View.OnClickListener>> BOTTOM_CALLBACKS =
            Collections.synchronizedMap(new WeakHashMap<>());
    private static final Handler PICKER_HANDLER = new Handler(Looper.getMainLooper());
    private static final M10RPickerOpenRequests PENDING_PICKERS = new M10RPickerOpenRequests(
            new M10RPickerOpenRequests.Scheduler() {
                @Override public boolean postDelayed(Runnable callback, long delayMillis) {
                    return PICKER_HANDLER.postDelayed(callback, delayMillis);
                }
                @Override public void removeCallbacks(Runnable callback) {
                    PICKER_HANDLER.removeCallbacks(callback);
                }
            }, M10RLegendStylePanel::onPickerOpenTimeout);
    private static final List<XC_MethodHook.Unhook> HOOKS = new ArrayList<>();
    private static final List<String> EVENTS = new ArrayList<>();

    private static ClassLoader cameraLoader;
    private static Class<?> cameraClass, moduleClass, moduleInterfaceClass, pickerClass, componentClass,
            repositoryClass, startClass, shutterActionClass, bottomBinderClass;
    private static boolean installed;
    private static boolean installComplete;
    private static boolean closing;
    private static String initialChoice, baselineOutcome = "not-captured", baselineReadback = "unknown";
    private static java.lang.ref.WeakReference<Activity> baselineActivity;
    private static boolean baselineConfirmed;
    private static M10RSelectionState selectionState;
    private static boolean supportedProfile;
    private static boolean producerInstalled;

    private static final class Panel {
        final PopupWindow window;
        final View root;
        final View[] cards;
        final java.lang.ref.WeakReference<Object> module;
        final boolean m10rEnabled;
        boolean choicesEnabled = true;
        boolean explicitCloseRequested;
        Panel(PopupWindow window, View root, View[] cards, Object module, boolean m10rEnabled) {
            this.window = window; this.root = root; this.cards = cards;
            this.module = new java.lang.ref.WeakReference<>(module); this.m10rEnabled = m10rEnabled;
        }
    }

    private M10RLegendStylePanel() {}

    private static synchronized void event(String type, String before, String target, String readback,
            String outcome, String detail) {
        if (EVENTS.size() == 32) EVENTS.remove(0);
        EVENTS.add("{\"type\":\"" + type + "\",\"before\":\"" + safe(before)
                + "\",\"target\":\"" + safe(target) + "\",\"readback\":\"" + safe(readback)
                + "\",\"outcome\":\"" + escape(outcome) + "\",\"detail\":\"" + escape(detail)
                + "\",\"persistencePath\":\"not-inspected\",\"durability\":\"unknown\"}");
    }
    private static String safe(String value) {
        if ("M3".equals(value) || "M9".equals(value) || "M10R".equals(value)) return value;
        return "unknown";
    }
    private static String escape(String value) {
        if (value == null) return "unknown";
        return value.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ").replace("\r", " ");
    }
    public static synchronized String drainEvents() {
        StringBuilder out = new StringBuilder("[");
        for (int i = 0; i < EVENTS.size(); i++) {
            if (i > 0) out.append(',');
            out.append(EVENTS.get(i));
        }
        EVENTS.clear();
        return out.append(']').toString();
    }
    public static synchronized boolean hasHooksInstalled() { return !HOOKS.isEmpty(); }
    public static synchronized String baselineReceipt() {
        return "{\"initial\":\"" + safe(initialChoice) + "\",\"outcome\":\"" + escape(baselineOutcome)
                + "\",\"readback\":\"" + safe(baselineReadback) + "\",\"confirmed\":"
                + (initialChoice == null || baselineConfirmed) + ",\"candidateSelected\":\""
                + safe(selectionState == null ? null : selectionState.selected())
                + "\",\"m10rRouteReady\":false,\"m10rCaptureBlocked\":"
                + (selectionState != null && selectionState.captureBlocked()) + "}";
    }
    public static synchronized boolean isClosed() {
        return closing && !installed && HOOKS.isEmpty() && PANELS.isEmpty()
                && BOTTOM_CALLBACKS.isEmpty()
                && PENDING_PICKERS.isEmpty()
                && (initialChoice == null || baselineConfirmed)
                && (selectionState == null || initialChoice.equals(selectionState.selected()))
                && (!producerInstalled || M10RComponent256Byte3Producer.isClosed());
    }

    static String choiceAt(int cardIndex) {
        if (cardIndex == 0) return "M3";
        if (cardIndex == 1) return "M10R";
        if (cardIndex == 2) return "M9";
        return null;
    }

    static boolean choiceEnabledAt(int cardIndex) { return cardIndex == 0 || cardIndex == 2; }

    static boolean choiceEnabledAt(int cardIndex, boolean supported, boolean producerReady) {
        return cardIndex == 0 || cardIndex == 2 || (cardIndex == 1 && supported && producerReady);
    }

    static boolean bottomControlGatesOpen() {
        return CANDIDATE_INTEGRATION_ENABLED && BOTTOM_CONTROL_HOOK_GATE
                && BOTTOM_CONTROL_CALLSITE_GATE && LegendaryBottomControlCandidate.GATE_ENABLED;
    }

    static String bottomDisplayChoice(String actualReadback, boolean supported) {
        if ("M10R".equals(actualReadback)) return supported ? "M10R" : null;
        return M10RSelectionState.isOriginal(actualReadback) ? actualReadback : null;
    }

    static String cardLabelAt(int cardIndex, boolean supported) {
        if (cardIndex < 0 || cardIndex > 2) return null;
        return cardIndex == 1 && !supported ? "M10R（未适配）" : choiceAt(cardIndex);
    }

    private static void afterBottomBind(XC_MethodHook.MethodHookParam param, String moduleArchivePath) {
        if (!bottomControlGatesOpen() || closing || Looper.myLooper() != Looper.getMainLooper()
                || param == null || param.hasThrowable() || param.thisObject == null
                || param.thisObject.getClass() != bottomBinderClass || param.args == null
                || param.args.length != 6 || !(param.args[2] instanceof Integer)) return;
        ViewGroup parent;
        View ordinary;
        try {
            parent = (ViewGroup)XposedHelpers.getObjectField(param.thisObject, "a");
            ordinary = (View)XposedHelpers.getObjectField(param.thisObject, "b");
        } catch (Throwable ignored) { return; }
        int type = (Integer)param.args[2];
        if (!validBottomPicker(parent, ordinary)) return;
        if (type != PICKER_TAG_VALUE) {
            LegendaryBottomControlCandidate.ReleaseStatus status = LegendaryBottomControlCandidate.releaseForParent(parent);
            recordBottomRelease(parent, status);
            if (status != LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN) BOTTOM_CALLBACKS.remove(parent);
            return;
        }
        if (!(param.args[4] instanceof View.OnClickListener)
                || !Integer.valueOf(PICKER_TAG_VALUE).equals(parent.getTag(PICKER_TAG_KEY))) {
            LegendaryBottomControlCandidate.ReleaseStatus status = LegendaryBottomControlCandidate.releaseForParent(parent);
            recordBottomRelease(parent, status);
            if (status != LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN) BOTTOM_CALLBACKS.remove(parent);
            return;
        }
        Activity activity = activityFrom(parent.getContext());
        Object module = currentLegendaryOwner(activity);
        if (activity == null || module == null || !parent.isAttachedToWindow() || !parent.isShown()) {
            LegendaryBottomControlCandidate.ReleaseStatus status = LegendaryBottomControlCandidate.releaseForParent(parent);
            recordBottomRelease(parent, status);
            if (status != LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN) BOTTOM_CALLBACKS.remove(parent);
            return;
        }
        BOTTOM_CALLBACKS.put(parent, new java.lang.ref.WeakReference<>((View.OnClickListener)param.args[4]));
        if (!refreshBottomControl(activity, module)) prepareBottomResources(activity, moduleArchivePath);
    }

    private static void restoreBottomControl(Activity activity, String moduleArchivePath) {
        if (!bottomControlGatesOpen() || closing || Looper.myLooper() != Looper.getMainLooper()) return;
        Object module = currentLegendaryOwner(activity);
        if (module == null) return;
        View candidate = activity.findViewById(0x7f0b0bbc);
        View ordinary = activity.findViewById(0x7f0b0bba);
        if (!(candidate instanceof ViewGroup) || !validBottomPicker((ViewGroup)candidate, ordinary)
                || !Integer.valueOf(PICKER_TAG_VALUE).equals(candidate.getTag(PICKER_TAG_KEY))) return;
        try {
            // Resume can reuse the native picker without running its bottom binder again.
            Object info = XposedHelpers.getObjectField(candidate, "mListenerInfo");
            Object callback = info == null ? null : XposedHelpers.getObjectField(info, "mOnClickListener");
            if (!(callback instanceof View.OnClickListener) || callback.getClass() != pickerClass
                    || callback.getClass().getClassLoader() != cameraLoader
                    || !validOwner(candidate, callback, module)) return;
            BOTTOM_CALLBACKS.put((ViewGroup)candidate,
                    new java.lang.ref.WeakReference<>((View.OnClickListener)callback));
            if (!refreshBottomControl(activity, module)) prepareBottomResources(activity, moduleArchivePath);
        } catch (Throwable ignored) { }
    }

    private static boolean validBottomPicker(ViewGroup parent, View ordinary) {
        return parent != null && ordinary != null && parent.getId() == 0x7f0b0bbc
                && ordinary.getId() == 0x7f0b0bba && ordinary.getParent() == parent
                && parent.findViewById(0x7f0b0bba) == ordinary;
    }

    private static Activity activityFrom(Context context) {
        Context current = context;
        for (int depth = 0; depth < 8 && current != null; depth++) {
            if (current instanceof Activity) return (Activity)current;
            if (!(current instanceof ContextWrapper)) return null;
            Context next = ((ContextWrapper)current).getBaseContext();
            if (next == current) return null;
            current = next;
        }
        return null;
    }

    private static Object currentLegendaryOwner(Activity activity) {
        if (activity == null || cameraClass == null || activity.getClass() != cameraClass
                || activity.getClass().getClassLoader() != cameraLoader || activity.isFinishing()
                || activity.isDestroyed()) return null;
        try {
            Object model = XposedHelpers.callMethod(activity, "Lq");
            Object module = XposedHelpers.getObjectField(model, "o");
            if (!ExactModuleContract.matches(module, moduleClass, moduleInterfaceClass,
                    cameraLoader, LEGENDARY_MODULE_CLASS)
                    || XposedHelpers.callMethod(module, "getActivity") != activity
                    || (Integer)XposedHelpers.callMethod(module, "getModuleIndex") != MODE) return null;
            return module;
        } catch (Throwable ignored) { return null; }
    }

    private static void prepareBottomResources(Activity activity, String moduleArchivePath) {
        if (activity == null || cameraLoader == null || !bottomControlGatesOpen()) return;
        M10RResourceArchiveBootstrap.ResourceArchive archive =
                M10RResourceArchiveBootstrap.readyArchive(activity, moduleArchivePath, cameraLoader);
        if (archive == null) {
            M10RResourceArchiveBootstrap.prepareAsync(activity, moduleArchivePath, cameraLoader);
            return;
        }
        if (M10RResourceCarrier.bottomControlResourcesFile(activity, cameraLoader) == null)
            M10RResourceCarrier.prepareAsync(activity, archive.path.getAbsolutePath(),
                    M10RResourceArchiveBootstrap.archiveSha256(), archive.identity, cameraLoader);
    }

    private static boolean pickerOwnerStillValid(Activity activity, Object picker, View button,
            Object module, ClassLoader loader) {
        try {
            return !closing && activity != null && loader == cameraLoader && picker != null
                    && picker.getClass() == pickerClass && picker.getClass().getClassLoader() == loader
                    && button != null && Integer.valueOf(PICKER_TAG_VALUE).equals(button.getTag(PICKER_TAG_KEY))
                    && button.isEnabled()
                    && validOwner(button, picker, module) && currentLegendaryOwner(activity) == module;
        } catch (Throwable ignored) { return false; }
    }

    private static boolean pendingPickerOwnerStillValid(M10RPickerOpenRequests.Request request,
            Activity activity, Object module, boolean requireCurrent) {
        if (request == null || activity == null) return false;
        Object picker = request.picker(), buttonValue = request.button();
        if (!(buttonValue instanceof View)) return false;
        View button = (View)buttonValue;
        ClassLoader loader = request.loader() instanceof ClassLoader ? (ClassLoader)request.loader() : null;
        if (requireCurrent && !PENDING_PICKERS.isCurrent(activity, request)) return false;
        return request.matches(activity, picker, button, module, loader, request.archivePath())
                && pickerOwnerStillValid(activity, picker, button, module, loader);
    }

    private static void cancelPendingPicker(Activity activity) {
        if (activity == null) return;
        M10RPickerOpenRequests.Request request = PENDING_PICKERS.get(activity);
        if (request != null && PENDING_PICKERS.cancel(activity, request))
            event("display", "unknown", "unknown", "unknown", "pending-cancelled", "Camera lifecycle or panel dismissal");
    }

    private static void cancelPendingPicker(Activity activity, Object picker, View button,
            Object module, ClassLoader loader, String moduleArchivePath) {
        if (activity == null) return;
        M10RPickerOpenRequests.Request request = PENDING_PICKERS.get(activity);
        if (request != null && request.matches(activity, picker, button, module, loader, moduleArchivePath))
            PENDING_PICKERS.cancel(activity, request);
    }

    private static void requestPickerOpen(Activity activity, Object picker, View button,
            Object module, String moduleArchivePath) {
        String current = "unknown";
        try {
            if (!pickerOwnerStillValid(activity, picker, button, module, cameraLoader)) {
                cancelPendingPicker(activity, picker, button, module, cameraLoader, moduleArchivePath);
                event("display", "unknown", "unknown", "unknown", "stale-owner-cancelled",
                        "exact M256 picker owner, button, or Camera loader changed");
                return;
            }
            if (Boolean.TRUE.equals(XposedHelpers.callStaticMethod(
                    XposedHelpers.findClass("U6.a", cameraLoader), "b"))
                    || Boolean.TRUE.equals(XposedHelpers.getBooleanField(picker, "L"))) {
                cancelPendingPicker(activity);
                event("display", "unknown", "unknown", "unknown", "busy-consumed-no-fallback",
                        "exact M256 picker is busy; original picker was consumed without opening another panel");
                return;
            }
            current = readChoice(cameraLoader);
            if (!M3M9StyleTransaction.allowed(current))
                throw new IllegalStateException("Mode-256 choice is not supported by the picker");

            M10RResourceArchiveBootstrap.ResourceArchive archive =
                    M10RResourceArchiveBootstrap.readyArchive(activity, moduleArchivePath, cameraLoader);
            if (archive == null) {
                M10RPickerOpenRequests.Registration registration = PENDING_PICKERS.register(
                        activity, picker, button, module, cameraLoader, moduleArchivePath);
                if (registration.created) {
                    android.widget.Toast.makeText(activity, "正在准备相机风格资源", android.widget.Toast.LENGTH_SHORT).show();
                    event("display", current, "unknown", current, "resources-pending-no-fallback",
                            "verified R4 archive is preparing; the OEM picker remains consumed");
                }
                M10RResourceArchiveBootstrap.prepareAsync(activity, moduleArchivePath, cameraLoader,
                        () -> reopenCurrentPicker(registration.request, M10RPickerOpenRequests.ResourceStage.ARCHIVE));
                return;
            }

            File carrier = M10RResourceCarrier.readyFile(activity, cameraLoader);
            if (carrier == null) {
                M10RPickerOpenRequests.Registration registration = PENDING_PICKERS.register(
                        activity, picker, button, module, cameraLoader, moduleArchivePath);
                if (registration.created) {
                    android.widget.Toast.makeText(activity, "正在准备相机风格资源", android.widget.Toast.LENGTH_SHORT).show();
                    event("display", current, "unknown", current, "resources-pending-no-fallback",
                            "verified stock carrier and bottom sidecar are preparing; the OEM picker remains consumed");
                }
                M10RResourceCarrier.prepareAsync(activity, archive.path.getAbsolutePath(),
                        M10RResourceArchiveBootstrap.archiveSha256(), archive.identity, cameraLoader,
                        () -> reopenCurrentPicker(registration.request, M10RPickerOpenRequests.ResourceStage.CARRIER));
                return;
            }

            refreshBottomControl(activity, module);
            if (!captureBaseline(activity, module, current))
                throw new IllegalStateException("mode-256 baseline could not be confirmed");
            if (selectionState == null) throw new IllegalStateException("mode-256 selection state is unavailable");
            selectionState.confirmSelection(current);
            boolean shown = show(activity, module, current, carrier.getAbsolutePath());
            cancelPendingPicker(activity, picker, button, module, cameraLoader, moduleArchivePath);
            if (!shown) {
                showPickerOpenFailure(activity, "resource-or-view-contract-failed");
                return;
            }
            event("display", current, "unknown", current, "selector-shown", "17U stock selector opened");
        } catch (Throwable error) {
            cancelPendingPicker(activity, picker, button, module, cameraLoader, moduleArchivePath);
            showPickerOpenFailure(activity, "picker-open-failed:" + error.getClass().getSimpleName());
        }
    }

    private static void reopenCurrentPicker(M10RPickerOpenRequests.Request request,
            M10RPickerOpenRequests.ResourceStage handoff) {
        Activity activity = request.activity() instanceof Activity ? (Activity)request.activity() : null;
        Object module = currentLegendaryOwner(activity);
        if (pendingPickerOwnerStillValid(request, activity, module, true)
                && (handoff == null || request.claimResourceHandoff(handoff)))
            requestPickerOpen(activity, request.picker(), (View)request.button(), module,
                    request.archivePath());
    }

    static void onResourceArchiveReady(Context context, ClassLoader loader, String moduleArchivePath) {
        if (!bottomControlGatesOpen() || Looper.myLooper() != Looper.getMainLooper()
                || loader != cameraLoader || !(context instanceof Activity)) return;
        Activity activity = (Activity)context;
        M10RPickerOpenRequests.Request request = PENDING_PICKERS.get(activity);
        if (request != null) reopenCurrentPicker(request, null);
        else prepareBottomResources(activity, moduleArchivePath);
    }

    private static void showPickerOpenFailure(Activity activity, String reason) {
        String current = safeReadback();
        event("display", current, "unknown", current, "failed-no-fallback", reason);
        android.util.Log.w("LeicaFlavor", "M3M9_PANEL failed without OEM picker fallback: " + reason);
        if (activity != null && !activity.isFinishing() && !activity.isDestroyed()) {
            try { android.widget.Toast.makeText(activity, "相机风格选择加载失败，请稍后重试",
                    android.widget.Toast.LENGTH_SHORT).show(); }
            catch (Throwable toastError) {
                android.util.Log.w("LeicaFlavor", "M3M9_PANEL failure toast unavailable",
                        toastError);
            }
        }
    }

    private static void onPickerOpenTimeout(M10RPickerOpenRequests.Request request) {
        Activity activity = request != null && request.activity() instanceof Activity
                ? (Activity)request.activity() : null;
        Object module = currentLegendaryOwner(activity);
        if (!pendingPickerOwnerStillValid(request, activity, module, false)) {
            event("display", "unknown", "unknown", "unknown", "timeout-stale-owner-no-popup",
                    "pending owner was no longer current when the 30-second deadline elapsed");
            return;
        }
        showPickerOpenFailure(activity, "resource-prepare-timeout");
    }

    private static boolean refreshBottomControl(Activity activity, Object module) {
        if (!bottomControlGatesOpen() || Looper.myLooper() != Looper.getMainLooper()
                || activity == null || module == null || currentLegendaryOwner(activity) != module) return false;
        View parentView = activity.findViewById(0x7f0b0bbc);
        View ordinary = activity.findViewById(0x7f0b0bba);
        if (!(parentView instanceof ViewGroup) || !validBottomPicker((ViewGroup)parentView, ordinary)) return false;
        ViewGroup parent = (ViewGroup)parentView;
        java.lang.ref.WeakReference<View.OnClickListener> callbackRef = BOTTOM_CALLBACKS.get(parent);
        View.OnClickListener callback = callbackRef == null ? null : callbackRef.get();
        if (callback == null || !Integer.valueOf(PICKER_TAG_VALUE).equals(parent.getTag(PICKER_TAG_KEY))) return false;
        File resourceCarrier = M10RResourceCarrier.readyFile(activity, cameraLoader);
        if (resourceCarrier == null) return false;
        String original = safeReadback();
        String selected = bottomDisplayChoice(original, supportedProfile);
        if (selected == null) return false;
        try {
            Context resources = bottomOverlayResourceContext(activity, resourceCarrier);
            LegendaryBottomControlCandidate.CallbackGuard callbackGuard = clickedParent -> {
                java.lang.ref.WeakReference<View.OnClickListener> latestRef = BOTTOM_CALLBACKS.get(parent);
                boolean valid = clickedParent == parent && !closing
                        && Looper.myLooper() == Looper.getMainLooper()
                        && currentLegendaryOwner(activity) == module
                        && validBottomPicker(parent, ordinary)
                        && Integer.valueOf(PICKER_TAG_VALUE).equals(parent.getTag(PICKER_TAG_KEY))
                        && latestRef != null && latestRef.get() == callback;
                if (!valid) event("bottom-overlay", selected, selected, "unknown",
                        "center-click-refused-owner-changed", "current M256 owner, parent, picker callback, or d3 tag changed");
                return valid;
            };
            return LegendaryBottomControlCandidate.inflateAndBind(parent, ordinary, resources,
                    PICKER_TAG_VALUE, selected, callback, callbackGuard, BOTTOM_CONTROL_CALLSITE_GATE);
        } catch (Throwable ignored) { return false; }
    }

    /** Called after the six-member Camera-cache snapshot commits; it has no writer capability. */
    static void onBottomResourcesReady(Context context, ClassLoader loader) {
        if (!bottomControlGatesOpen() || Looper.myLooper() != Looper.getMainLooper()
                || loader != cameraLoader || !(context instanceof Activity)) return;
        Activity activity = (Activity)context;
        Object module = currentLegendaryOwner(activity);
        if (module != null) refreshBottomControl(activity, module);
        M10RPickerOpenRequests.Request request = PENDING_PICKERS.get(activity);
        if (request == null) return;
        if (!pendingPickerOwnerStillValid(request, activity, module, true)) {
            PENDING_PICKERS.cancel(activity, request);
            event("display", "unknown", "unknown", "unknown", "stale-owner-cancelled",
                    "resource-ready callback no longer owns the same M256 picker");
            return;
        }
        requestPickerOpen(activity, request.picker(), (View)request.button(), module,
                request.archivePath());
    }

    private static void recordBottomRelease(ViewGroup parent,
            LegendaryBottomControlCandidate.ReleaseStatus status) {
        if (status == LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN
                || status == LegendaryBottomControlCandidate.ReleaseStatus.RELEASED_FROM_FOREIGN_PARENT)
            event("bottom-overlay-release", "unknown", "unknown", "unknown",
                    status == LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN
                            ? "ownership-uncertain-preserved" : "owned-overlay-removed-from-unexpected-parent",
                    "status=" + status + ";pickerParent=" + (parent == null ? "unknown" : parent.getId()));
    }

    private static boolean releaseAllBottomControls() {
        boolean certain = true;
        for (ViewGroup parent : new ArrayList<>(BOTTOM_CALLBACKS.keySet())) {
            LegendaryBottomControlCandidate.ReleaseStatus status =
                    LegendaryBottomControlCandidate.releaseForParent(parent);
            recordBottomRelease(parent, status);
            if (status == LegendaryBottomControlCandidate.ReleaseStatus.UNCERTAIN) certain = false;
            else BOTTOM_CALLBACKS.remove(parent);
        }
        return certain;
    }

    /** Called from the exact 319 Nezha source branch; candidate remains disabled in this tree. */
    public static synchronized boolean install(ClassLoader loader, String packageName, String processName,
            String actualCameraSha, boolean requested, String moduleArchivePath) {
        if (!mayInstall(requested) || closing) return false;
        if (installed) return cameraLoader == loader && installComplete;
        if (loader == null || !PACKAGE.equals(packageName) || !PACKAGE.equals(processName)
                || !CAMERA_APK_SHA.equals(actualCameraSha)
                || !M10RResourceArchiveBootstrap.moduleSourceMatches(
                        moduleArchivePath, M10RLegendStylePanel.class.getClassLoader())) return false;

        supportedProfile = M10RDeviceSupport.detect();
        producerInstalled = false;

        List<XC_MethodHook.Unhook> hooks = new ArrayList<>();
        try {
            Class<?> camera = Class.forName("com.android.camera.Camera", false, loader);
            Class<?> moduleInterface = Class.forName("com.android.camera.module.W", false, loader);
            Class<?> module = Class.forName(LEGENDARY_MODULE_CLASS, false, loader);
            Class<?> picker = Class.forName("z4.z", false, loader);
            Class<?> component = Class.forName("r2.A", false, loader);
            Class<?> repository = Class.forName("g2.a", false, loader);
            Class<?> data = Class.forName("com.android.camera.data.data.c", false, loader);
            Class<?> start = Class.forName("com.android.camera.module.loader.base.StartControl", false, loader);
            if (camera.getClassLoader() != loader
                    || !ExactModuleContract.validClass(module, moduleInterface, loader, LEGENDARY_MODULE_CLASS)
                    || picker.getClassLoader() != loader || component.getClassLoader() != loader
                    || repository.getClassLoader() != loader || data.getClassLoader() != loader
                    || start.getClassLoader() != loader || !data.isAssignableFrom(component)) return false;
            if (data.getMethod("getComponentValue", int.class).getReturnType() != String.class
                    || data.getMethod("setComponentValue", int.class, String.class).getReturnType() != void.class)
                return false;
            repository.getDeclaredMethod("a");
            camera.getDeclaredMethod("J7", start);
            for (String name : new String[]{"setViewConfigType", "setResetType"}) start.getDeclaredMethod(name, int.class);
            for (String name : new String[]{"setNeedBlurAnimation", "setNeedSwitch"}) start.getDeclaredMethod(name, boolean.class);
            Method pickerClick = picker.getDeclaredMethod("zr", View.class, moduleInterface, boolean.class);
            Class<?> legacyActivity = Class.forName(M10RLegacyPickerPolicy.LEGACY_ACTIVITY, false, loader);
            if (legacyActivity.getClassLoader() != loader)
                throw new IllegalStateException("Legacy selector Activity loader mismatch");
            Method startActivity = Activity.class.getDeclaredMethod("startActivity", Intent.class);
            Method startActivityForResult = Activity.class.getDeclaredMethod(
                    "startActivityForResult", Intent.class, int.class, Bundle.class);
            Method pause = XposedHelpers.findMethodBestMatch(camera, "onPause");
            Method resume = XposedHelpers.findMethodBestMatch(camera, "onResume");
            Class<?> bottomBinder = Class.forName("z4.F", false, loader);
            if (bottomBinder.getClassLoader() != loader)
                throw new IllegalStateException("Bottom binder loader mismatch");
            Field bottomParentField = bottomBinder.getDeclaredField("a");
            Field bottomOrdinaryField = bottomBinder.getDeclaredField("b");
            Class<?> lottie = Class.forName("com.airbnb.lottie.LottieAnimationView", false, loader);
            if (bottomParentField.getType() != ViewGroup.class || bottomOrdinaryField.getType() != lottie
                    || lottie.getClassLoader() != loader)
                throw new IllegalStateException("Bottom binder view field contract mismatch");
            Method bottomBind = bottomBinder.getDeclaredMethod("b", List.class, boolean.class,
                    int.class, boolean.class, View.OnClickListener.class, int.class);
            if (bottomBind.getReturnType() != void.class)
                throw new IllegalStateException("Bottom binder return contract mismatch");
            XposedHelpers.findClass("U6.a", loader).getDeclaredMethod("b");
            Class<?> shutterAction = Class.forName("l6.f", false, loader);
            if (shutterAction.getClassLoader() != loader) throw new IllegalStateException("Shutter action loader mismatch");
            Method shutterClick = shutterAction.getDeclaredMethod("onShutterButtonClick", int.class);
            if (shutterClick.getReturnType() != boolean.class) throw new IllegalStateException("Shutter method return contract mismatch");
            Class<?> legendaryAction = Class.forName(
                    "com.android.camera.features.mode.legendary.LegendaryModule$a", false, loader);
            if (legendaryAction.getClassLoader() != loader || !shutterAction.isAssignableFrom(legendaryAction)
                    || legendaryAction.getDeclaredField("g").getType() != module)
                throw new IllegalStateException("Legendary shutter action/owner contract mismatch");

            cameraLoader = loader; cameraClass = camera; moduleClass = module; pickerClass = picker;
            moduleInterfaceClass = moduleInterface; componentClass = component; repositoryClass = repository;
            startClass = start; shutterActionClass = legendaryAction; bottomBinderClass = bottomBinder;
            hooks.add(XposedBridge.hookMethod(pickerClick, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || p.thisObject == null || p.args == null || p.args.length != 3
                            || !(p.args[0] instanceof View)) return;
                    View button = (View)p.args[0];
                    if (p.thisObject.getClass() != pickerClass
                            || p.thisObject.getClass().getClassLoader() != cameraLoader
                            || !Integer.valueOf(PICKER_TAG_VALUE).equals(button.getTag(PICKER_TAG_KEY))) return;
                    p.setResult(null);
                    Activity activity = null;
                    try {
                        if (closing) {
                            event("display", "unknown", "unknown", "unknown", "d3-consumed-while-closing",
                                    "exact source picker/tag consumed during teardown");
                            return;
                        }
                        if (!ExactModuleContract.matches(p.args[1], moduleClass, moduleInterfaceClass,
                                    cameraLoader, LEGENDARY_MODULE_CLASS)
                                || !validOwner(button, p.thisObject, p.args[1])) {
                            event("display", "unknown", "unknown", "unknown", "d3-consumed-owner-refused",
                                    "exact source picker/tag matched but the current mode-256 owner did not");
                            return;
                        }
                        activity = (Activity)XposedHelpers.callMethod(p.args[1], "getActivity");
                        requestPickerOpen(activity, p.thisObject, button, p.args[1], moduleArchivePath);
                    } catch (Throwable error) {
                        cancelPendingPicker(activity, p.thisObject, button, p.args[1], loader, moduleArchivePath);
                        if (activity != null && currentLegendaryOwner(activity) == p.args[1])
                            showPickerOpenFailure(activity, "picker-open-exception:" + error.getClass().getSimpleName());
                        else android.util.Log.w("LeicaFlavor", "M3M9_PANEL consumed picker owner failure", error);
                    }
                }
            }));
            XC_MethodHook legacyPickerLaunchGuard = new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || !(p.thisObject instanceof Activity) || p.args == null
                            || (p.args.length != 1 && p.args.length != 3)
                            || !(p.args[0] instanceof Intent)) return;
                    Activity caller = (Activity)p.thisObject;
                    Intent intent = (Intent)p.args[0];
                    ComponentName component = intent.getComponent();
                    if (!M10RLegacyPickerPolicy.shouldBlock(caller.getPackageName(),
                            caller.getClass().getClassLoader() == cameraLoader,
                            component == null ? null : component.getPackageName(),
                            component == null ? null : component.getClassName())) return;
                    p.setResult(null);
                    event("legacy-entry", "unknown", "unknown", "unknown", "legacy-entry-disabled",
                            "exact Camera loader/package requested the private OEM picker Activity");
                    Object owner = currentLegendaryOwner(caller);
                    if (owner != null) showPickerOpenFailure(caller, "legacy-picker-entry-disabled");
                    else android.util.Log.i("LeicaFlavor", "M3M9_PANEL blocked exact private legacy picker entry");
                }
            };
            hooks.add(XposedBridge.hookMethod(startActivity, legacyPickerLaunchGuard));
            hooks.add(XposedBridge.hookMethod(startActivityForResult, legacyPickerLaunchGuard));
            if (bottomControlGatesOpen()) {
                hooks.add(XposedBridge.hookMethod(bottomBind, new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam p) {
                        afterBottomBind(p, moduleArchivePath);
                    }
                }));
            }
            hooks.add(XposedBridge.hookMethod(resume, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || p.thisObject == null || p.thisObject.getClass() != cameraClass) return;
                    Activity activity = (Activity)p.thisObject;
                    activity.getWindow().getDecorView().post(() -> restoreBottomControl(activity, moduleArchivePath));
                }
            }));
            hooks.add(XposedBridge.hookMethod(pause, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.thisObject.getClass() == cameraClass) {
                        Activity activity = (Activity)p.thisObject;
                        cancelPendingPicker(activity);
                        boolean bottomReleased = releaseAllBottomControls();
                        if (bottomReleased) {
                            M10RResourceArchiveBootstrap.invalidate(activity, cameraLoader);
                            M10RResourceCarrier.invalidate(activity, cameraLoader);
                        } else event("bottom-overlay-release", "unknown", "unknown", "unknown",
                                "lifecycle-release-uncertain", "sidecar snapshots retained until exact owner cleanup");
                        dismiss(activity);
                    }
                }
            }));
            hooks.add(XposedBridge.hookMethod(shutterClick, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || p.thisObject == null
                            || p.thisObject.getClass() != shutterActionClass || selectionState == null
                            || !selectionState.isM10RSelected()) return;
                    try {
                        Object owner = exactLegendaryShutterOwner(p.thisObject);
                        Activity activity = (Activity)XposedHelpers.callMethod(owner, "getActivity");
                        if (activity == null || activity.getClass() != cameraClass || activity.isFinishing()
                                || activity.isDestroyed() || XposedHelpers.callMethod(activity, "Lq") == null
                                || XposedHelpers.getObjectField(XposedHelpers.callMethod(activity, "Lq"), "o") != owner
                                || (Integer)XposedHelpers.callMethod(owner, "getModuleIndex") != MODE) {
                            event("capture-block", "M10R", "M10R", "unknown", "blocked-owner-mismatch",
                                    "M10R route not ready; exact LegendaryModule owner did not match");
                            p.setResult(Boolean.FALSE);
                            return;
                        }
                        String storedOriginal = readChoice(cameraLoader);
                        if (M10RSelectionState.isOriginal(storedOriginal)) {
                            selectionState.confirmOriginalSelection(storedOriginal);
                            refreshBottomControl(activity, owner);
                            event("selection-reconcile", "M10R", storedOriginal, storedOriginal,
                                    "original-mode-readback-confirmed",
                                    "external original M3/M9 selection observed; candidate cleared without a write");
                            return;
                        }
                        selectionState.confirmM10RSelection();
                        if (M10R_CAPTURE_GATE && !selectionState.captureBlocked() && M10RDeviceSupport.ready()) {
                            event("capture", "M10R", "M10R", storedOriginal, "delegate-original-shutter",
                                    "exact LegendaryModule owner and mode-256 M10R readback confirmed; capture gate and route readiness open");
                            return;
                        }
                        event("capture-block", "M10R", "M10R", storedOriginal, "blocked-route-not-ready",
                                "exact owner and M10R readback confirmed, but capture gate or route readiness is closed");
                        p.setResult(Boolean.FALSE);
                    } catch (Throwable error) {
                        // Fail closed for the exact hooked shutter handler while the M10R candidate is active.
                        event("capture-block", "M10R", "M10R", "unknown", "blocked-guard-error",
                                error.getClass().getSimpleName());
                        p.setResult(Boolean.FALSE);
                    }
                }
            }));
            producerInstalled = supportedProfile && M10RComponent256Byte3Producer.install(
                    loader, packageName, processName, actualCameraSha,
                    CANDIDATE_INTEGRATION_ENABLED && M10RComponent256Byte3Producer.CANDIDATE_INTEGRATION_ENABLED);
            HOOKS.addAll(hooks);
            installed = true;
            installComplete = true;
            event("installed", "unknown", "unknown", "unknown", "active",
                    "exact-picker-pause-and-gated-M10R-shutter-block-hooks");
            return true;
        } catch (Throwable error) {
            List<XC_MethodHook.Unhook> remaining = new ArrayList<>();
            for (XC_MethodHook.Unhook hook : hooks) try { hook.unhook(); } catch (Throwable ignored) { remaining.add(hook); }
            HOOKS.addAll(remaining); installed = !HOOKS.isEmpty();
            installComplete = false;
            if (HOOKS.isEmpty()) {
                cameraLoader = null; cameraClass = null; moduleClass = null; moduleInterfaceClass = null;
                pickerClass = null; componentClass = null; repositoryClass = null; startClass = null;
                shutterActionClass = null; bottomBinderClass = null;
            }
            event("install", "unknown", "unknown", "unknown", HOOKS.isEmpty()?"rejected":"partial-hooks-retained",
                    error.getClass().getSimpleName());
            android.util.Log.w("LeicaFlavor", "M3M9_PANEL install fallback=" + error.getClass().getSimpleName());
            return false;
        }
    }

    static boolean mayInstall(boolean requested) { return requested && CANDIDATE_INTEGRATION_ENABLED; }

    /** Run on the Camera main thread and confirm isClosed() before detaching Frida. */
    public static synchronized void close() {
        closing = true;
        PENDING_PICKERS.cancelAll();
        if (Looper.myLooper() != Looper.getMainLooper()) throw new IllegalStateException("close requires main thread");
        if (!releaseAllBottomControls()) {
            event("close", "unknown", "unknown", "unknown", "unconfirmed", "bottom overlay ownership is uncertain");
            throw new IllegalStateException("bottom overlay ownership is uncertain");
        }
        if (!restoreBaseline()) {
            for (Activity activity : new ArrayList<>(PANELS.keySet())) try { dismissWindowOnly(activity); } catch (Throwable ignored) {}
            event("baseline", initialChoice, initialChoice, baselineReadback, "unconfirmed", baselineOutcome);
            throw new IllegalStateException("starting M3/M9 value was not confirmed");
        }
        if (producerInstalled && !M10RComponent256Byte3Producer.close()) {
            event("close", "unknown", "unknown", "unknown", "unconfirmed", "component producer drain failed");
            throw new IllegalStateException("component producer hooks did not drain");
        }
        boolean failed = false;
        for (Map.Entry<Activity, Panel> entry : new ArrayList<>(PANELS.entrySet())) {
            Panel panel = entry.getValue();
            try { if (panel.window.isShowing()) panel.window.dismiss(); }
            catch (Throwable ignored) { failed = true; }
            if (panel.window.isShowing()) failed = true;
            else PANELS.remove(entry.getKey());
        }
        List<XC_MethodHook.Unhook> remaining = new ArrayList<>();
        for (XC_MethodHook.Unhook hook : new ArrayList<>(HOOKS)) {
            try { hook.unhook(); } catch (Throwable ignored) { remaining.add(hook); failed = true; }
        }
        HOOKS.clear(); HOOKS.addAll(remaining); installed = !HOOKS.isEmpty(); installComplete = false;
        if (failed || !PANELS.isEmpty() || !HOOKS.isEmpty()) {
            event("close", "unknown", "unknown", "unknown", "unconfirmed", "dismiss-or-unhook-failed");
            throw new IllegalStateException("Legend UI/hooks did not fully close");
        }
        cameraLoader = null; cameraClass = null; moduleClass = null; moduleInterfaceClass = null;
        pickerClass = null; componentClass = null; repositoryClass = null; startClass = null;
        shutterActionClass = null; bottomBinderClass = null;
        event("closed", "unknown", "unknown", "unknown", "unhooked", "panels-dismissed;hooks-unhooked;baseline-confirmed");
    }

    private static synchronized boolean captureBaseline(Activity activity, Object module, String current) {
        if (!M3M9StyleTransaction.allowed(current) || activity == null || module == null
                || currentLegendaryOwner(activity) != module) return false;
        if (initialChoice == null) {
            initialChoice = current; baselineActivity = new java.lang.ref.WeakReference<>(activity);
            baselineOutcome = "captured"; baselineReadback = current; baselineConfirmed = false;
            selectionState = new M10RSelectionState(current);
            event("baseline", current, "unknown", current, "captured", "first-valid-mode256-picker-call");
            return true;
        }
        Activity previous = baselineActivity == null ? null : baselineActivity.get();
        if (activity == previous) return true;

        boolean previousUnavailable = previous == null;
        boolean previousHasFocus = false;
        Panel previousPanel = previous == null ? null : PANELS.get(previous);
        if (previous != null) {
            try {
                previousUnavailable = previous.isFinishing() || previous.isDestroyed();
                previousHasFocus = previous.hasWindowFocus();
            } catch (Throwable error) {
                previousHasFocus = true;
            }
        }
        boolean previousPanelShowing = panelStillShowing(previousPanel);
        if (previousPanel != null && (previousUnavailable || !previousPanelShowing)) {
            try {
                dismiss(previous);
                previousPanelShowing = panelStillShowing(previousPanel);
                if (previousPanelShowing) throw new IllegalStateException("previous panel is still visible");
            } catch (Throwable error) {
                if (panelStillShowing(previousPanel)) PANELS.put(previous, previousPanel);
                baselineOutcome = "owner-rebind-panel-dismiss-failed:" + error.getClass().getSimpleName();
                baselineConfirmed = false;
                event("baseline-owner-rebind", initialChoice, current, safeReadback(),
                        "rejected-panel-dismiss-failed", baselineOutcome);
                return false;
            }
        }
        if (!M10RPickerBaselineRebind.allowed(previousUnavailable, previousHasFocus,
                previousPanelShowing)) {
            baselineOutcome = "owner-rebind-rejected-active-previous-owner";
            event("baseline-owner-rebind", initialChoice, current, safeReadback(),
                    "rejected-active-previous-owner", baselineOutcome);
            return false;
        }

        cancelPendingPicker(previous);
        baselineActivity = new java.lang.ref.WeakReference<>(activity);
        selectionState = M10RPickerBaselineRebind.selectionForReboundOwner(initialChoice, current);
        baselineReadback = current;
        baselineConfirmed = false;
        baselineOutcome = "owner-rebound-unconfirmed";
        event("baseline-owner-rebound", initialChoice, current, current,
                "rebound-unconfirmed", "original restore target preserved; no component write");
        return true;
    }

    private static boolean panelStillShowing(Panel panel) {
        if (panel == null) return false;
        try { return panel.window.isShowing(); }
        catch (Throwable ignored) { return true; }
    }

    private static synchronized boolean restoreBaseline() {
        if (initialChoice == null) {
            baselineConfirmed = true; baselineOutcome = "not-needed"; selectionState = null; return true;
        }
        Activity activity = baselineActivity == null ? null : baselineActivity.get();
        try {
            if (activity == null || activity.getClass() != cameraClass || activity.isFinishing() || activity.isDestroyed())
                throw new IllegalStateException("baseline Camera Activity unavailable");
            Object module = XposedHelpers.getObjectField(XposedHelpers.callMethod(activity, "Lq"), "o");
            if (!ExactModuleContract.matches(module, moduleClass, moduleInterfaceClass,
                    cameraLoader, LEGENDARY_MODULE_CLASS)
                    || (Integer)XposedHelpers.callMethod(module, "getModuleIndex") != MODE
                    || XposedHelpers.callMethod(module, "getActivity") != activity)
                throw new IllegalStateException("current owner is not LegendaryModule/256");
            String before = readChoice(cameraLoader);
            if (initialChoice.equals(before)) {
                if (selectionState != null && !selectionState.confirmBaselineRestored(before))
                    throw new IllegalStateException("candidate state rejected confirmed baseline");
                baselineReadback=before;baselineConfirmed=true;baselineOutcome="already-initial-readback";
                event("baseline",before,initialChoice,before,baselineOutcome,"no-write");
                return true;
            }
            try { XposedHelpers.callMethod(component(cameraLoader), "setComponentValue", MODE, initialChoice); }
            catch (Throwable setterError) {
                String afterError=safeReadback();baselineReadback=afterError;
                if (initialChoice.equals(afterError)) {
                    if (selectionState != null && !selectionState.confirmBaselineRestored(afterError))
                        throw new IllegalStateException("candidate state rejected setter-error baseline readback");
                    baselineConfirmed=true;baselineOutcome="restored-readback-after-setter-error";
                    event("baseline",before,initialChoice,afterError,baselineOutcome,setterError.getClass().getSimpleName());
                    return true;
                }
                baselineConfirmed=false;baselineOutcome="setter-error:"+setterError.getClass().getSimpleName();
                event("baseline",before,initialChoice,afterError,"unconfirmed",baselineOutcome);
                return false;
            }
            baselineReadback=readChoice(cameraLoader);
            baselineConfirmed=initialChoice.equals(baselineReadback);
            if (baselineConfirmed && selectionState != null
                    && !selectionState.confirmBaselineRestored(baselineReadback))
                throw new IllegalStateException("candidate state rejected restored baseline");
            baselineOutcome=baselineConfirmed?"restored-readback":"restore-readback-mismatch";
            event("baseline",before,initialChoice,baselineReadback,baselineConfirmed?"restored":"unconfirmed","original-setter-called");
            return baselineConfirmed;
        } catch (Throwable error) {
            baselineReadback=safeReadback();baselineConfirmed=false;baselineOutcome="owner-or-read-failed:"+error.getClass().getSimpleName();
            event("baseline",initialChoice,initialChoice,baselineReadback,"unconfirmed",baselineOutcome);
            return false;
        }
    }

    private static boolean validOwner(View button, Object picker, Object module) {
        if (Looper.myLooper() != Looper.getMainLooper() || cameraLoader == null
                || !ExactModuleContract.matches(module, moduleClass, moduleInterfaceClass,
                    cameraLoader, LEGENDARY_MODULE_CLASS)
                || !button.isAttachedToWindow() || !button.isShown() || button.getWindowToken() == null) return false;
        if ((Integer)XposedHelpers.callMethod(module, "getModuleIndex") != MODE) return false;
        Activity fromModule = (Activity)XposedHelpers.callMethod(module, "getActivity");
        Activity fromPicker = (Activity)XposedHelpers.callMethod(picker, "getActivity");
        if (fromModule == null || fromModule != fromPicker || fromModule.getClass() != cameraClass
                || fromModule.getClass().getClassLoader() != cameraLoader || fromModule.isFinishing()
                || fromModule.isDestroyed()) return false;
        Object currentModel = XposedHelpers.callMethod(fromModule, "Lq");
        return XposedHelpers.getObjectField(currentModel, "o") == module;
    }

    private static Object exactLegendaryShutterOwner(Object action) {
        if (action == null || shutterActionClass == null || action.getClass() != shutterActionClass
                || action.getClass().getClassLoader() != cameraLoader)
            throw new IllegalStateException("shutter action is not exact LegendaryModule$a from Camera loader");
        Object owner = XposedHelpers.getObjectField(action, "g");
        if (!ExactModuleContract.matches(owner, moduleClass, moduleInterfaceClass,
                cameraLoader, LEGENDARY_MODULE_CLASS))
            throw new IllegalStateException("LegendaryModule$a.g is not the exact current LegendaryModule");
        return owner;
    }

    private static Resources source(Activity activity, String resourceApk) throws Exception {
        if (!M10RResourceCarrier.isReady(activity, resourceApk, cameraLoader))
            throw new SecurityException("Resource carrier was not prepared and verified off the UI thread");
        AssetManager assets = (AssetManager)XposedHelpers.newInstance(AssetManager.class);
        if ((Integer)XposedHelpers.callMethod(assets, "addAssetPath", resourceApk) == 0)
            throw new IllegalStateException("Pinned resource carrier rejected");
        @SuppressWarnings("deprecation") Resources r = new Resources(assets,
                activity.getResources().getDisplayMetrics(), activity.getResources().getConfiguration());
        if (!"f66".equals(r.getResourceEntryName(ROOT)) || !"f67".equals(r.getResourceEntryName(CARD)))
            throw new IllegalStateException("Pinned selector layouts do not match");
        requireStockResource(r, 0x7f080b27, "drawable", "legendary_m3_leica");
        requireStockResource(r, 0x7f080b22, "drawable", "legendary_m10r_leica");
        requireStockResource(r, 0x7f080b2c, "drawable", "legendary_m9_leica");
        requireStockResource(r, 0x7f080b0c, "drawable", "legendary_camera_item_select_bg");
        requireStockResource(r, 0x7f080b30, "drawable", "legendary_not_select_camera_item_leica_bg");
        return r;
    }

    private static Context themed(Activity activity, Resources resources) {
        Resources.Theme theme = resources.newTheme();
        theme.applyStyle(0x7f15042f, true);
        return new ContextWrapper(activity) {
            @Override public Resources.Theme getTheme() { return theme; }
            @Override public Resources getResources() { return resources; }
            @Override public AssetManager getAssets() { return resources.getAssets(); }
            @Override public ClassLoader getClassLoader() { return cameraLoader; }
        };
    }

    private static Context bottomOverlayResourceContext(Activity activity, File resourceCarrier) throws Exception {
        if (activity == null || resourceCarrier == null
                || !M10RResourceCarrier.isReady(activity, resourceCarrier.getAbsolutePath(), cameraLoader))
            throw new SecurityException("Verified 17U stock resource carrier is not ready");
        File sidecar = M10RResourceCarrier.bottomControlResourcesFile(activity, cameraLoader);
        if (sidecar == null) throw new SecurityException("Verified bottom-control sidecar is not ready");
        BottomControlResourcesContract.verify(sidecar == null ? null : sidecar.getAbsolutePath());
        AssetManager assets = (AssetManager)XposedHelpers.newInstance(AssetManager.class);
        if ((Integer)XposedHelpers.callMethod(assets, "addAssetPath", resourceCarrier.getAbsolutePath()) == 0)
            throw new IllegalStateException("Pinned 17U stock resource carrier rejected");
        if ((Integer)XposedHelpers.callMethod(assets, "addAssetPath", sidecar.getAbsolutePath()) == 0)
            throw new IllegalStateException("Pinned bottom-control resource sidecar rejected");
        @SuppressWarnings("deprecation") Resources resources = new Resources(assets,
                activity.getResources().getDisplayMetrics(), activity.getResources().getConfiguration());
        Resources.Theme theme = SidecarThemeContract.create(resources);
        requireStockResource(resources, 0x7f080b28, "drawable", "legendary_m3_leica_state");
        requireStockResource(resources, 0x7f080b2d, "drawable", "legendary_m9_leica_state");
        requireStockResource(resources, 0x7f080b23, "drawable", "legendary_m10r_leica_state");
        requireSidecarResource(resources, R.layout.hk_legendary_bottom_overlay_candidate,
                "layout", "hk_legendary_bottom_overlay_candidate");
        requireSidecarResource(resources, R.id.hk_candidate_bottom_owner_tag,
                "id", "hk_candidate_bottom_owner_tag");
        requireSidecarResource(resources, R.id.hk_candidate_legendary_bottom_overlay,
                "id", "hk_candidate_legendary_bottom_overlay");
        requireSidecarResource(resources, R.id.hk_candidate_legendary_center,
                "id", "hk_candidate_legendary_center");
        requireSidecarResource(resources, R.id.hk_candidate_legendary_icon,
                "id", "hk_candidate_legendary_icon");
        requireSidecarResource(resources, R.drawable.hk_candidate_m3_state,
                "drawable", "hk_candidate_m3_state");
        requireSidecarResource(resources, R.drawable.hk_candidate_m9_state,
                "drawable", "hk_candidate_m9_state");
        requireSidecarResource(resources, R.drawable.hk_candidate_m10r_state,
                "drawable", "hk_candidate_m10r_state");
        return new ContextWrapper(activity) {
            @Override public Resources getResources() { return resources; }
            @Override public AssetManager getAssets() { return resources.getAssets(); }
            @Override public Resources.Theme getTheme() { return theme; }
            @Override public ClassLoader getClassLoader() { return cameraLoader; }
        };
    }

    private static void requireSidecarResource(Resources resources, int id, String type, String name) {
        if ((id >>> 24) != 0x80 || !type.equals(resources.getResourceTypeName(id))
                || !name.equals(resources.getResourceEntryName(id)))
            throw new IllegalStateException("Bottom sidecar resource ID/name changed: " + name);
    }

    private static void requireStockResource(Resources resources, int id, String type, String name) {
        if ((id >>> 24) != 0x7f || !type.equals(resources.getResourceTypeName(id))
                || !name.equals(resources.getResourceEntryName(id)))
            throw new IllegalStateException("17U stock resource ID/name changed: " + name);
    }

    private static LayoutInflater inflater(Context context) {
        LayoutInflater inflater = new LayoutInflater(context) {
            @Override public LayoutInflater cloneInContext(Context next) { return inflater(next); }
            @Override protected View onCreateView(String name, AttributeSet attrs) throws ClassNotFoundException {
                try { return createView(name, "android.widget.", attrs); }
                catch (ClassNotFoundException error) { return super.onCreateView(name, attrs); }
            }
        };
        inflater.setFactory2(new LayoutInflater.Factory2() {
            @Override public View onCreateView(View parent, String name, Context c, AttributeSet attrs) {
                return onCreateView(name, c, attrs);
            }
            @Override public View onCreateView(String name, Context c, AttributeSet attrs) {
                if ("com.android.camera.widget.StrokeTextView".equals(name)) return new OriginalStrokeTextView(c, attrs);
                if ("androidx.recyclerview.widget.RecyclerView".equals(name)) {
                    LinearLayout row = new LinearLayout(c, attrs); row.setOrientation(LinearLayout.HORIZONTAL); return row;
                }
                return null;
            }
        });
        return inflater;
    }

    private static final class OriginalStrokeTextView extends TextView {
        private final int stroke;
        OriginalStrokeTextView(Context context, AttributeSet attrs) {
            super(context, attrs, android.R.attr.textViewStyle); stroke = context.getColor(0x7f060029);
        }
        @Override protected void onDraw(android.graphics.Canvas canvas) {
            int fill = getCurrentTextColor(); getPaint().setStyle(Paint.Style.STROKE); getPaint().setStrokeWidth(2f);
            setTextColor(stroke); super.onDraw(canvas); getPaint().setStyle(Paint.Style.FILL); getPaint().setStrokeWidth(0f);
            setTextColor(fill); super.onDraw(canvas);
        }
    }

    private static <T extends View> T required(View root, int id, Class<T> type) {
        View value = root.findViewById(id);
        if (!type.isInstance(value)) throw new IllegalStateException("Selector view contract missing: " + id);
        return type.cast(value);
    }
    private static void setText(View root, int id, CharSequence text) { required(root, id, TextView.class).setText(text); }
    private static void round(View view, float radius) {
        view.setOutlineProvider(new ViewOutlineProvider() {
            @Override public void getOutline(View v, Outline outline) {
                outline.setRoundRect(0, 0, v.getWidth(), v.getHeight(), radius);
            }
        });
        view.setClipToOutline(true);
    }
    private static void removeClicks(View view) {
        view.setOnClickListener(null); view.setOnLongClickListener(null); view.setClickable(false);
        view.setLongClickable(false); view.setFocusable(false);
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup)view;
            for (int i = 0; i < group.getChildCount(); i++) removeClicks(group.getChildAt(i));
        }
    }
    private static void recordPanelClosed(Panel panel, boolean explicit) {
        if (closing || selectionState == null || !selectionState.isM10RSelected()) return;
        selectionState.panelClosedPreservingSelection();
        event("selection", "M10R", "M10R", "unknown",
                explicit ? "candidate-panel-closed-preserved" : "candidate-panel-dismissed-preserved",
                explicit ? "explicit-close-button" : "outside-or-window-dismiss");
    }

    private static void closePickerPreservingSelection(Activity activity, Panel panel, Object module) {
        if (closing || Looper.myLooper() != Looper.getMainLooper() || activity == null
                || PANELS.get(activity) != panel || !panel.window.isShowing()
                || !windowStillOwns(activity, panel, module)) return;
        panel.explicitCloseRequested = true;
        cancelPendingPicker(activity);
        try { panel.window.dismiss(); }
        catch (Throwable error) {
            panel.explicitCloseRequested = false;
            event("selection", "M10R", "M10R", "unknown", "candidate-panel-close-unconfirmed",
                    error.getClass().getSimpleName());
            return;
        }
        if (panel.window.isShowing()) {
            panel.explicitCloseRequested = false;
            event("selection", "M10R", "M10R", "unknown", "candidate-panel-close-unconfirmed",
                    "popup-window-still-showing");
            return;
        }
        if (PANELS.get(activity) == panel) {
            PANELS.remove(activity);
            recordPanelClosed(panel, true);
        }
    }

    private static void dismiss(Activity activity) {
        cancelPendingPicker(activity);
        Panel panel = PANELS.remove(activity);
        if (panel != null) {
            recordPanelClosed(panel, false);
            if (panel.window.isShowing()) panel.window.dismiss();
        }
    }
    private static void dismissWindowOnly(Activity activity) {
        cancelPendingPicker(activity);
        Panel panel = PANELS.remove(activity);
        if (panel != null && panel.window.isShowing()) panel.window.dismiss();
    }

    private static int indexOf(String choice) {
        if ("M3".equals(choice)) return 0;
        if ("M10R".equals(choice)) return 1;
        if ("M9".equals(choice)) return 2;
        return -1;
    }
    // Exact 17U Leica adapter e6/f.u: white selected card, black idle card,
    // Leica text colors and bottom-left pivot at -5 degrees (LLk/o case 5).
    private static void renderLeicaCard(View card, boolean checked) {
        card.setSelected(checked);
        ImageView background = required(card, 0x7f0b05a8, ImageView.class);
        background.setBackgroundResource(checked ? 0x7f080b0c : 0x7f080b30);
        background.setAlpha(1f);
        required(card, 0x7f0b05a9, ImageView.class).setBackground(null);
        int color = card.getResources().getColor(checked ? 0x7f0601b9 : 0x7f0601b8);
        required(card, 0x7f0b062d, TextView.class).setTextColor(color);
        required(card, 0x7f0b062c, TextView.class).setTextColor(color);
        View body = required(card, 0x7f0b05b2, android.widget.RelativeLayout.class);
        body.post(() -> {
            if (card.isSelected() != checked) return;
            body.setPivotX(0f); body.setPivotY(body.getHeight());
            body.setRotation(checked ? -5f : 0f);
        });
    }

    private static void renderSelection(Panel panel, String choice) {
        int selected = indexOf(choice);
        if (selected < 0) throw new IllegalStateException("Unsupported candidate style");
        for (int n = 0; n < panel.cards.length; n++) {
            View card = panel.cards[n];
            if (card == null) throw new IllegalStateException("Selector card was not constructed");
            boolean checked = n == selected;
            renderLeicaCard(card, checked);
            card.setContentDescription(LABELS[n] + ", " + ALIASES[n] + (checked ? ", selected" : ""));
        }
    }

    private static void showLeicaInformation(Activity activity, Context sourceContext) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        android.widget.ScrollView scroll = new android.widget.ScrollView(activity);
        LinearLayout contents = new LinearLayout(activity);
        contents.setOrientation(LinearLayout.VERTICAL);
        int padding = Math.round(20f * activity.getResources().getDisplayMetrics().density);
        contents.setPadding(padding, padding, padding, padding);
        scroll.addView(contents);
        // Text transcribed from the pinned 17U firmware's legendary_mode_m*_intro
        // resource values; only the dialog host is adapted to the older Camera ABI.
        String[] introductions = {
            "徕卡M3相机搭载徕卡Monopan 50胶片，提供鲜明的单色、浓郁的黑色、明亮的高光，以及标志性的银盐颗粒",
            "徕卡M10R相机风格，根据场景自动匹配最佳的白平衡参数，将柔和的影调、通透的色彩、自然的质感融入每一个珍贵的画面",
            "徕卡M9相机风格，以鲜活色彩、清晰的细节、浓郁的日光色温，打造CCD标志性的质感，将日常场景定格为永恒的瞬间"
        };
        for (int n = 0; n < LABELS.length; n++) {
            ImageView camera = new ImageView(sourceContext);
            camera.setImageResource(IMAGES[n]); camera.setAdjustViewBounds(true);
            camera.setScaleType(ImageView.ScaleType.FIT_CENTER);
            contents.addView(camera, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                    Math.round(100f * activity.getResources().getDisplayMetrics().density)));
            TextView text = new TextView(activity);
            text.setText("LEICA " + LABELS[n] + "\n" + introductions[n]); text.setTextSize(16f);
            text.setPadding(0, padding / 2, 0, padding);
            contents.addView(text);
        }
        new android.app.AlertDialog.Builder(activity).setTitle("相机模拟说明")
                .setView(scroll).setPositiveButton("关闭", (dialog, which) -> dialog.dismiss()).show();
    }

    private static boolean show(Activity activity, Object module, String selected, String resourceApk) {
        if (Looper.myLooper() != Looper.getMainLooper() || activity == null || activity.isFinishing()
                || activity.isDestroyed() || activity.getClass() != cameraClass
                || activity.getClass().getClassLoader() != cameraLoader) return false;
        Panel existing = PANELS.get(activity);
        if (existing != null && existing.window.isShowing()) return true;
        try {
            Resources resources = source(activity, resourceApk);
            Context context = themed(activity, resources);
            LayoutInflater inflater = inflater(context);
            View root = inflater.inflate(resources.getLayout(ROOT), null, false);
            LinearLayout row = required(root, 0x7f0b0624, LinearLayout.class);
            setText(root, 0x7f0b0626, "相机模拟选择");
            required(root, 0x7f0b0627, TextView.class).setVisibility(View.GONE);
            View information = root.findViewById(0x7f0b062a);
            if (information == null) throw new IllegalStateException("Selector information view missing");
            information.setVisibility(View.VISIBLE);
            information.setContentDescription("相机模拟说明");
            information.setOnClickListener(v -> showLeicaInformation(activity, context));
            String activeSelection = selectionState == null ? selected : selectionState.selected();
            int selectedCard = indexOf(activeSelection);
            if (selectedCard < 0) return false;
            View[] cards = new View[3];
            FrameLayout content = new FrameLayout(context);
            content.addView(root, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT));
            PopupWindow window = new PopupWindow(content, ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT, true);
            window.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(0));
            window.setOutsideTouchable(true);
            boolean m10rEnabled = choiceEnabledAt(1, supportedProfile,
                    producerInstalled && M10RDeviceSupport.ready());
            Panel panel = new Panel(window, content, cards, module, m10rEnabled);
            window.setOnDismissListener(() -> {
                if (PANELS.get(activity) == panel) {
                    PANELS.remove(activity);
                    cancelPendingPicker(activity);
                    recordPanelClosed(panel, panel.explicitCloseRequested);
                }
            });
            for (int n = 0; n < 3; n++) {
                View card = inflater.inflate(resources.getLayout(CARD), row, false);
                cards[n] = card;
                row.addView(card, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
                required(card, 0x7f0b0b56, TextView.class).setVisibility(View.GONE);
                required(card, 0x7f0b0b4e, TextView.class).setVisibility(View.GONE);
                setText(card, 0x7f0b062d, "LEICA");
                setText(card, 0x7f0b062c, n == 1 && !supportedProfile ? "M10R（未适配）" :
                        n == 1 && !m10rEnabled ? "M10R（待启用）" : LABELS[n]);
                ImageView camera = required(card, 0x7f0b0629, ImageView.class);
                camera.setImageResource(IMAGES[n]); camera.setVisibility(View.VISIBLE);
                for (int id : new int[]{0x7f0b062d, 0x7f0b062c})
                    required(card, id, TextView.class).setVisibility(View.VISIBLE);
                required(card, 0x7f0b05b4, ImageView.class).setVisibility(View.GONE);
                // e6/f.v + A5/q case14: both background layers follow item_content_layout.
                for (int id : new int[]{0x7f0b05a8, 0x7f0b05a9}) {
                    ImageView background = required(card, id, ImageView.class);
                    android.widget.RelativeLayout.LayoutParams params =
                            (android.widget.RelativeLayout.LayoutParams)background.getLayoutParams();
                    for (int rule : new int[]{android.widget.RelativeLayout.ALIGN_START,
                            android.widget.RelativeLayout.ALIGN_END, android.widget.RelativeLayout.ALIGN_TOP,
                            android.widget.RelativeLayout.ALIGN_BOTTOM}) params.addRule(rule, 0x7f0b05ab);
                    background.setLayoutParams(params);
                    background.setScaleType(ImageView.ScaleType.FIT_XY);
                }
                View body = required(card, 0x7f0b096e, android.widget.RelativeLayout.class);
                round(body, resources.getDimension(0x7f0705dd));
                renderLeicaCard(card, n == selectedCard);
                card.setContentDescription(n == 1 && !supportedProfile ? "M10R，未适配此设备" :
                        (LABELS[n] + ", " + ALIASES[n]));
                removeClicks(card);
                boolean enabled = n != 1 || m10rEnabled;
                card.setEnabled(enabled); card.setClickable(enabled); card.setAlpha(enabled ? 1f : 0.52f);
                final String choice = choiceAt(n);
                if (enabled) card.setOnClickListener(v -> select(activity, panel, module, choice, resourceApk));
            }
            Window ownerWindow = activity.getWindow();
            View decor = ownerWindow == null ? null : ownerWindow.getDecorView();
            if (decor == null || !decor.isAttachedToWindow() || decor.getWindowToken() == null) return false;
            PANELS.put(activity, panel);
            window.showAtLocation(decor, Gravity.BOTTOM, 0, 0);
            if (!window.isShowing()) { dismiss(activity); return false; }
            return true;
        } catch (Throwable error) {
            dismiss(activity);
            android.util.Log.w("LeicaFlavor", "M3M9_PANEL resource/show failed=" + error.getClass().getSimpleName());
            return false;
        }
    }

    private static Object component(ClassLoader loader) {
        Object repository = XposedHelpers.callStaticMethod(repositoryClass, "a");
        Object value = XposedHelpers.callMethod(repository, "x", componentClass);
        if (value == null || value.getClass() != componentClass || value.getClass().getClassLoader() != loader)
            throw new IllegalStateException("Original mode-256 preference component unavailable");
        return value;
    }
    private static String readChoice(ClassLoader loader) {
        String value = (String)XposedHelpers.callMethod(component(loader), "getComponentValue", MODE);
        if (!M3M9StyleTransaction.allowed(value) || ("M10R".equals(value) && !supportedProfile))
            throw new IllegalStateException("Mode-256 readback is unsupported for this profile");
        return value;
    }
    private static Object newStartControl() {
        Object start = XposedHelpers.callStaticMethod(startClass, "create", MODE);
        if (start == null || start.getClass() != startClass) throw new IllegalStateException("Original 256 StartControl unavailable");
        XposedHelpers.callMethod(start, "setViewConfigType", 1);
        XposedHelpers.callMethod(start, "setNeedBlurAnimation", true);
        XposedHelpers.callMethod(start, "setNeedSwitch", true);
        XposedHelpers.callMethod(start, "setResetType", 4);
        return start;
    }
    private static void select(Activity activity, Panel panel, Object module, String choice, String resourceApk) {
        if (closing || !panel.choicesEnabled || indexOf(choice) < 0 || selectionState == null
                || Looper.myLooper() != Looper.getMainLooper() || activity.isFinishing() || activity.isDestroyed()
                || panel.module.get() != module || activity.getClass() != cameraClass
                || !windowStillOwns(activity, panel, module)) return;
        if (!M3M9StyleTransaction.allowed(choice)
                || ("M10R".equals(choice) && (!panel.m10rEnabled || !producerInstalled
                        || !M10RDeviceSupport.ready()))) return;
        final String before;
        try {
            before = readChoice(cameraLoader);
            if (choice.equals(before)) {
                boolean returningFromM10R = selectionState.isM10RSelected() && !"M10R".equals(choice);
                selectionState.confirmSelection(choice);
                renderSelection(panel, choice);
                refreshBottomControl(activity, module);
                event("selection", before, choice, before,
                        returningFromM10R ? "M10R-returned-to-original-no-write" : "same-value-no-write",
                        "actual mode-256 component value already matches; no setter or navigation");
                dismiss(activity); return;
            }
        } catch (Throwable error) {
            event("selection", "unknown", choice, "unknown", "rejected-no-write", "preference-read-failed");
            disableChoices(panel); android.util.Log.w("LeicaFlavor", "M3M9_PANEL preference read failed"); return;
        }
        final Object start;
        try { start = newStartControl(); }
        catch (Throwable error) {
            event("selection", before, choice, safeReadback(), "rejected-no-write", "navigation-preflight-failed");
            disableChoices(panel); android.util.Log.w("LeicaFlavor", "M3M9_PANEL nav preflight failed"); return;
        }
        M3M9StyleTransaction.Result result = M3M9StyleTransaction.select(new M3M9StyleTransaction.Store() {
            @Override public String read() { return readChoice(cameraLoader); }
            @Override public void write(String value) {
                if (!M3M9StyleTransaction.allowed(value)
                        || ("M10R".equals(value) && !value.equals(before)
                                && (!producerInstalled || !M10RDeviceSupport.ready())))
                    throw new IllegalArgumentException("Mode-256 target is unavailable for this profile");
                XposedHelpers.callMethod(component(cameraLoader), "setComponentValue", MODE, value);
            }
        }, choice, () -> {
            if (!windowStillOwns(activity, panel, module)) throw new IllegalStateException("Module owner changed before navigation");
            XposedHelpers.callMethod(activity, "J7", start);
        });
        event("selection", result.before, choice, result.readback, result.outcome, result.detail);
        if ("applied".equals(result.outcome) || "same-value-no-write".equals(result.outcome)) {
            selectionState.confirmSelection(choice);
            refreshBottomControl(activity, module);
            dismiss(activity);
        } else if ("rollback-unconfirmed".equals(result.outcome)
                || "rejected-no-write".equals(result.outcome)) {
            disableChoices(panel);
            android.util.Log.e("LeicaFlavor", "M3M9_PANEL selection state uncertain; navigation suppressed");
        } else {
            android.util.Log.w("LeicaFlavor", "M3M9_PANEL selection failed; original choice restored");
        }
    }
    private static String safeReadback() { try { return readChoice(cameraLoader); } catch (Throwable ignored) { return "unknown"; } }
    private static boolean windowStillOwns(Activity activity, Panel panel, Object module) {
        if (!panel.window.isShowing() || PANELS.get(activity) != panel || module == null
                || activity.getClass() != cameraClass || activity.getClass().getClassLoader() != cameraLoader
                || !ExactModuleContract.matches(module, moduleClass, moduleInterfaceClass,
                    cameraLoader, LEGENDARY_MODULE_CLASS)) return false;
        try {
            if ((Integer)XposedHelpers.callMethod(module, "getModuleIndex") == MODE
                    && XposedHelpers.callMethod(module, "getActivity") == activity) {
                Object active = XposedHelpers.getObjectField(XposedHelpers.callMethod(activity, "Lq"), "o");
                return active == module;
            }
        } catch (Throwable ignored) {}
        return false;
    }
    private static void disableChoices(Panel panel) {
        panel.choicesEnabled = false;
        for (int n : new int[]{0, 1, 2}) {
            View card = panel.cards[n];
            if (card != null) { removeClicks(card); card.setEnabled(false); }
        }
    }

    public static void main(String[] args) {
        if (!"M3".equals(choiceAt(0)) || !"M10R".equals(choiceAt(1)) || !"M9".equals(choiceAt(2))
                || !choiceEnabledAt(0) || choiceEnabledAt(1) || !choiceEnabledAt(2)
                || !"M10R（未适配）".equals(cardLabelAt(1, false))
                || !choiceEnabledAt(1, true, true))
            throw new AssertionError("Three-mode mapping/support gate mismatch");
        if (!M10RSelectionState.M10R_ROUTE_READY)
            System.out.println("PASS 3-mode mapping: M10R is Pandora4050-only; unsupported profile is visibly disabled; capture remains blocked");
    }
}
