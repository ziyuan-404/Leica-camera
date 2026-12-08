package com.kobbin.leicaflavor;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Rect;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CaptureRequest;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewConfiguration;
import android.view.Window;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import com.android.camera.legendbokehui.LegendBokehResources;

import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.concurrent.ConcurrentHashMap;

/** Experimental mode-256 UI and OEM bokeh request adapter. */
public final class LegendBokehControl {
    private static final String PACKAGE = "com.android.camera";
    private static final String CAMERA_SHA = "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0";
    private static final String CAPS_KEY = "com.xiaomi.legendMode.capsInfo";
    private static final String STREAM_KEY = "com.xiaomi.camera.bokehConfig.stream";
    private static final String REQUEST_KEY = "com.xiaomi.camera.bokehConfig.request";
    private static final String STYLE_KEY = "com.xiaomi.sessionparams.legendMode";
    private static final String MODULE_NAME = "com.android.camera.features.mode.legendary.LegendaryModule";
    private static final int MODE = 256;
    private static final int BUTTON_DP = 48;
    private static final int ZOOM_TOGGLE_ID = 0x7f0b0cf5;
    private static final String OFF_ZOOM_TOUCH_EXTRA = "leica.off-zoom-touch";
    private static final long OFF_ZOOM_TAP_MAX_MS = 650L;
    private static final long OFF_ZOOM_RETRY_MS = 50L;
    private static final int RED = 0xffd32f2f;
    private static final int WHITE = Color.WHITE;
    private static final int BLACK = 0xff111111;
    private static final int DIRECT_ROUTE = Integer.MIN_VALUE;
    private static final int MAX_LOGS = 24;
    private static final Map<Object, java.lang.ref.WeakReference<Object>> PARAM_OWNERS =
            Collections.synchronizedMap(new WeakHashMap<Object, java.lang.ref.WeakReference<Object>>());
    private static final Map<Object, java.lang.ref.WeakReference<Object>> DEVICE_OWNERS =
            Collections.synchronizedMap(new WeakHashMap<Object, java.lang.ref.WeakReference<Object>>());
    private static final Map<Activity, UiState> UI = Collections.synchronizedMap(new WeakHashMap<Activity, UiState>());
    private static final List<XC_MethodHook.Unhook> HOOKS = new ArrayList<>();
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final Object BUTTON_TAG = new Object();

    private static ClassLoader cameraLoader;
    private static String moduleArchive;
    private static Class<?> cameraClass, cameraBaseClass, moduleClass, moduleInterfaceClass,
            camera2ModuleClass, moduleBaseClass, moduleParamClass, baseParamClass, modeDeviceClass, baseModeDeviceClass, managerClass, legendManagerClass,
            managerInterfaceClass, capabilitiesClass, capabilityToolsClass, configManagerClass,
            cameraConfigClass, requestConfigClass, requestClass, requestCapsClass, keyClass,
            keyWrapperClass, streamKeyClass, requestKeyClass, styleKeyClass, shutterClass,
            legendaryActionClass, startControlClass, zoomInterfaceClass, zoomUiGateClass, portraitInfoClass,
            portraitEntryClass, componentClass, repositoryClass, activityModelClass,
            lensConfigClass, simpleModeClass, captureTaskClass, requestBuilderClass,
            requestBuilderToolsClass, factoryConsumerClass, legendZoomClass, baseZoomClass, imageZoomClass, zoomToggleClass, zoomTextClass;
    private static Field moduleDeviceField, moduleCameraManagerField, paramIndexField, paramFacingField,
            paramCameraIdField, paramCapsField, managerOwnerField, managerCapsField,
            configManagerConfigField, configManagerRequestField, requestConfigBokehField,
            requestMapField, capabilityCharacteristicsField, portraitEntriesField,
            portraitEntryStartField, portraitEntryEndField, portraitEntryFocalField,
            portraitEntryRolesField, portraitEntryDefaultRoleField, portraitEntryAperturesField,
            portraitEntryDefaultsField, portraitEntryZoomSupportedField,
            captureTaskCapField, captureTaskConfigManagerField;
    private static Object streamKey, requestKey, styleKey;
    private static CaptureRequest.Key<?> captureRequestBokehKey;
    private static boolean installed;
    private static boolean m10rSupported;
    private static int logCount;

    private LegendBokehControl() {}

    public static synchronized void install(ClassLoader loader, String pkg, String process,
            String cameraSha, String moduleArchivePath) {
        if (installed || loader == null || !PACKAGE.equals(pkg) || !PACKAGE.equals(process)
                || !CAMERA_SHA.equals(cameraSha)
                || !M10RResourceArchiveBootstrap.moduleSourceMatches(
                        moduleArchivePath, LegendBokehControl.class.getClassLoader())) return;
        List<XC_MethodHook.Unhook> staged = new ArrayList<>();
        try {
            resolveAndValidate(loader);
            m10rSupported = M10RDeviceSupport.detect();
            cameraLoader = loader;
            moduleArchive = moduleArchivePath;

            staged.add(XposedBridge.hookMethod(moduleBaseClass.getDeclaredMethod("onActive"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    try {
                        Object active = p.thisObject;
                        if (p.hasThrowable() || active == null || isExactModule(active)) return;
                        Activity a = moduleActivity(active);
                        if (a != null && a.getClass() == cameraClass && a.getClass().getClassLoader() == cameraLoader
                                && currentModelOwnerIs(a, active)) postCleanupUi(a, active);
                    } catch (Throwable ignored) {}
                }
            }));

            staged.add(XposedBridge.hookMethod(baseZoomClass.getDeclaredMethod("E6"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    try {
                        if (p.hasThrowable() || p.thisObject == null || p.thisObject.getClass() != legendZoomClass) return;
                        Object owner = XposedHelpers.getObjectField(p.thisObject, "o");
                        Activity activity = moduleActivity(owner);
                        if (!validOwner(activity, owner) || XposedHelpers.callMethod(owner, "getZoomManager") != p.thisObject) return;
                        int style = currentStyle(owner);
                        UiState ui = state(activity);
                        Setting setting = ui == null ? null : ui.settings.get(style);
                        if (setting == null || !setting.enabled || (style == 3 && !m10rSupported)) return;
                        Object manager = objectField(owner, moduleCameraManagerField);
                        if (!validManager(manager) || objectField(manager, managerOwnerField) != owner) return;
                        Object cap = XposedHelpers.callMethod(manager, "c");
                        Option option = findOption(readOptions(cap, style), setting);
                        float target = setting.targetZoom;
                        Object range = XposedHelpers.callMethod(p.thisObject, "E0");
                        if (option == null || !(range instanceof android.util.Range)
                                || !((android.util.Range)range).contains(Float.valueOf(target))
                                || !LegendBokehRoutePolicy.accepts(target, option.start, option.end,
                                        setting.aperture, option.apertures)) return;
                        // Mode rebuild resets native zoom before its session route is selected.
                        XposedHelpers.callMethod(p.thisObject, "setZoomRatio", Float.valueOf(target));
                        log("initialized selected focal=" + LegendBokehCaps.focalLabel(option.focal)
                                + " zoom=" + XposedHelpers.callMethod(p.thisObject, "L"));
                    } catch (Throwable error) { log("selected focal initialization refused " + errorText(error)); }
                }
            }));

            staged.add(XposedBridge.hookMethod(zoomToggleClass.getDeclaredMethod("onClick", View.class), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.thisObject == null || p.thisObject.getClass() != zoomToggleClass
                            || p.args == null || p.args.length != 1 || !(p.args[0] instanceof View)
                            || Looper.myLooper() != Looper.getMainLooper()) return;
                    ViewGroup toggle = (ViewGroup)p.thisObject;
                    View child = (View)p.args[0];
                    if (child.getClass() != zoomTextClass || child.getParent() != toggle
                            || !toggle.isAttachedToWindow() || !toggle.isShown() || !child.isShown()) return;
                    Activity activity = null; UiState ui = null;
                    synchronized (UI) {
                        for (Map.Entry<Activity, UiState> entry : UI.entrySet()) {
                            Activity candidate = entry.getKey();
                            if (candidate != null && candidate.findViewById(0x7f0b0cf5) == toggle) {
                                activity = candidate; ui = entry.getValue(); break;
                            }
                        }
                    }
                    Object owner = currentOwner(activity);
                    if (!validOwner(activity, owner) || ui == null) return;
                    int style = currentStyle(owner);
                    Setting selected = ui.settings.get(style);
                    if (selected == null || !selected.enabled) return;
                    p.setResult(null);
                    try {
                        if (intField(toggle, zoomToggleClass.getDeclaredField("q")) != MODE || !moduleReady(owner)) {
                            toast(activity, "相机状态暂不可应用"); return;
                        }
                        Object manager = objectField(owner, moduleCameraManagerField);
                        if (!validManager(manager) || objectField(manager, managerOwnerField) != owner) return;
                        float requested = ((Float)XposedHelpers.callMethod(child, "getZoomRatio")).floatValue();
                        List<Option> options = readOptions(XposedHelpers.callMethod(manager, "c"), style);
                        float[] starts = new float[options.size()];
                        for (int i = 0; i < starts.length; i++) starts[i] = options.get(i).start;
                        int index = LegendBokehRoutePolicy.nativePresetIndex(requested, starts);
                        if (index < 0) { toast(activity, "该倍率没有原厂虚化能力，请在虚化面板选择焦段"); return; }
                        Option option = options.get(index);
                        float aperture = contains(option.apertures, selected.aperture) ? selected.aperture : option.defaultAperture;
                        apply(activity, owner, style, null, true, option, aperture);
                    } catch (Throwable error) { log("native focal click refused " + errorText(error)); toast(activity, "当前虚化焦段暂不可应用"); }
                }
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    try { observeOffZoomNativeClickAfter(p); }
                    catch (Throwable error) { log("off zoom original click observer skipped " + errorText(error)); }
                }
            }));
            staged.add(XposedBridge.hookMethod(cameraClass.getDeclaredMethod("dispatchTouchEvent", MotionEvent.class), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    try { observeOffZoomTouch(p); }
                    catch (Throwable error) { log("off zoom touch observer skipped " + errorText(error)); }
                }
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!(p.thisObject instanceof Activity)
                            || ((Activity)p.thisObject).getClass() != cameraClass) return;
                    Object extra = p.getObjectExtra(OFF_ZOOM_TOUCH_EXTRA);
                    if (!(extra instanceof OffZoomTapGate.Intent)) return;
                    Activity a = (Activity)p.thisObject;
                    UiState ui = stateIfPresent(a);
                    if (ui == null || !ui.offZoomTap.isPending((OffZoomTapGate.Intent)extra)) return;
                    MAIN.post(new ZoomReplayPoll(new java.lang.ref.WeakReference<Activity>(a),
                            ui.offZoomTap, (OffZoomTapGate.Intent)extra));
                }
            }));
            staged.add(XposedBridge.hookMethod(imageZoomClass.getDeclaredMethod("v0", float.class, int.class), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    try {
                        if (p.thisObject == null || p.thisObject.getClass() != legendZoomClass) return;
                        Object owner = XposedHelpers.getObjectField(p.thisObject, "o");
                        Activity activity = moduleActivity(owner);
                        if (!validOwner(activity, owner) || XposedHelpers.callMethod(owner, "getZoomManager") != p.thisObject) return;
                        UiState ui = state(activity); Setting selected = ui == null ? null : ui.settings.get(currentStyle(owner));
                        if (selected == null || !selected.enabled) return;
                        // Animated/pinch updates bypass the bokeh stream transaction; fixed presets use apply() instead.
                        p.setResult(Boolean.FALSE);
                        long now = android.os.SystemClock.uptimeMillis();
                        if (now - ui.lastNativeZoomNoticeMs > 1500) {
                            ui.lastNativeZoomNoticeMs = now;
                            toast(activity, "虚化使用固定焦段，请点倍率按钮或在虚化面板选择");
                        }
                    } catch (Throwable error) { log("native zoom gesture guard refused " + errorText(error)); }
                }
            }));

            Method getParam = camera2ModuleClass.getDeclaredMethod("getModuleDeviceParam");
            staged.add(XposedBridge.hookMethod(getParam, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    try {
                        if (p.hasThrowable() || !isExactModule(p.thisObject) || p.getResult() == null
                                || p.getResult().getClass() != baseParamClass
                                || moduleIndex(p.thisObject) != MODE) return;
                        PARAM_OWNERS.put(p.getResult(), new java.lang.ref.WeakReference<Object>(p.thisObject));
                        Object device = objectField(p.thisObject, moduleDeviceField);
                        if (device != null && device.getClass() == modeDeviceClass)
                            DEVICE_OWNERS.put(device, new java.lang.ref.WeakReference<Object>(p.thisObject));
                    } catch (Throwable ignored) {}
                }
            }));

            staged.add(XposedBridge.hookMethod(baseModeDeviceClass.getDeclaredMethod("B"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    try {
                        if (p.hasThrowable() || p.thisObject == null || p.thisObject.getClass() != modeDeviceClass) return;
                        java.lang.ref.WeakReference<Object> ref = DEVICE_OWNERS.get(p.thisObject);
                        Object owner = ref == null ? null : ref.get();
                        if (!isExactModule(owner) || moduleIndex(owner) != MODE
                                || (Boolean)XposedHelpers.callMethod(owner, "isDeparted")) return;
                        Activity activity = moduleActivity(owner);
                        if (!validOwner(activity, owner) || objectField(owner, moduleDeviceField) != p.thisObject) return;
                        int style = currentStyle(owner);
                        UiState ui = state(activity);
                        Setting setting = ui == null ? null : ui.settings.get(style);
                        if (setting == null || !setting.enabled || setting.direct
                                || (style == 3 && !m10rSupported)) return;
                        Object manager = objectField(owner, moduleCameraManagerField);
                        if (!validManager(manager) || objectField(manager, managerOwnerField) != owner) return;
                        Object cap = XposedHelpers.callMethod(manager, "c");
                        if (!isCap(cap) || !(Boolean)XposedHelpers.callStaticMethod(capabilityToolsClass, "i5", cap)
                                || !hasBokehCapability(cap, style)) return;
                        Option option = findOption(readOptions(cap, style), setting);
                        float zoom = ((Float)XposedHelpers.callMethod(
                                XposedHelpers.callMethod(owner, "getZoomManager"), "L")).floatValue();
                        if (option == null || !LegendBokehRoutePolicy.accepts(zoom, option.start,
                                option.end, setting.aperture, option.apertures)
                                || (!option.zoomSupported && finitePositive(setting.targetZoom)
                                        && !near(zoom, setting.targetZoom))) return;
                        // Exact source PortraitModuleDevice.B() returns OEM bokeh-still scene 2.
                        p.setResult(Integer.valueOf(2));
                    } catch (Throwable error) { log("portrait scene selection refused " + errorText(error)); }
                }
            }));

            staged.add(XposedBridge.hookMethod(modeDeviceClass.getDeclaredMethod("E", baseParamClass),
                    new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    boolean requested = false;
                    try {
                        if (p.hasThrowable() || p.args == null || p.args.length != 1
                                || p.args[0] == null) return;
                        Object owner = ownerForParam(p.args[0]);
                        if (!isExactModule(owner) || moduleIndex(owner) != MODE
                                || intField(p.args[0], paramIndexField) != MODE) return;
                        int facing = intField(p.args[0], paramFacingField);
                        int cameraId = intField(p.args[0], paramCameraIdField);
                        Object cap = objectField(p.args[0], paramCapsField);
                        Activity activity = moduleActivity(owner);
                        int style = currentStyle(owner);
                        UiState ui = state(activity);
                        Setting selected = ui == null ? null : ui.settings.get(style);
                        if (style < 1 || style > 3 || selected == null || !selected.enabled
                                || activity == null || currentOwner(activity) != owner || !moduleAlive(owner)
                                || !hasBokehCapability(cap, style)) return;
                        requested = true;
                        Option option = findOption(readOptions(cap, style), selected);
                        Object zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
                        float zoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue();
                        if (option == null || !LegendBokehRoutePolicy.accepts(zoom, option.start,
                                option.end, selected.aperture, option.apertures)
                                || (!option.zoomSupported && finitePositive(selected.targetZoom)
                                && !near(zoom, selected.targetZoom))) return;
                        int route = resolveRoute(facing, cameraId, cap, style);
                        if (route != DIRECT_ROUTE && route >= 0) p.setResult(Integer.valueOf(route));
                        if (route >= 0 || route == DIRECT_ROUTE)
                            log("route owner=Legendary mode=256 id=" + cameraId + " route="
                                    + (route == DIRECT_ROUTE ? "legend-caps-preserved" : Integer.toHexString(route)));
                    } catch (Throwable t) {
                        if (requested) log("route rejected " + t.getClass().getSimpleName());
                    }
                }
            }));

            staged.add(XposedBridge.hookMethod(modeDeviceClass.getDeclaredMethod("d", managerInterfaceClass),
                    new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable() && p.args != null && p.args.length == 1)
                        buildOrClearRequest(p.args[0], "mode-device");
                }
            }));

            staged.add(XposedBridge.hookMethod(managerClass.getDeclaredMethod("k0"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable()) buildOrClearRequest(p.thisObject, "session-refresh");
                }
            }));

            staged.add(XposedBridge.hookMethod(captureTaskClass.getDeclaredMethod("E1", int.class,
                    requestBuilderClass), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable() && p.args != null && p.args.length == 2)
                        applyExactCaptureBokeh(p.thisObject, p.args[1]);
                }
            }));

            staged.add(XposedBridge.hookMethod(moduleClass.getDeclaredMethod("onActive"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable() && isExactModule(p.thisObject)) postBind(moduleActivity(p.thisObject), p.thisObject);
                }
            }));

            staged.add(XposedBridge.hookMethod(cameraBaseClass.getDeclaredMethod("onResume"), new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.thisObject instanceof Activity && ((Activity)p.thisObject).getClass() == cameraClass) {
                        Activity a = (Activity)p.thisObject;
                        Object owner = currentOwner(a);
                        if (owner != null) postBind(a, owner);
                    }
                }
            }));
            staged.add(XposedBridge.hookMethod(cameraBaseClass.getDeclaredMethod("onPause"), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (p.thisObject instanceof Activity && ((Activity)p.thisObject).getClass() == cameraClass)
                        cleanupUi((Activity)p.thisObject, true);
                }
            }));

            staged.add(XposedBridge.hookMethod(shutterClass.getDeclaredMethod("onShutterButtonClick", int.class),
                    new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    boolean requested = false;
                    try {
                        if (p.thisObject == null || p.thisObject.getClass() != legendaryActionClass) return;
                        Object owner = XposedHelpers.getObjectField(p.thisObject, "g");
                        if (!isExactModule(owner) || moduleIndex(owner) != MODE) return;
                        Activity a = moduleActivity(owner);
                        int style = currentStyle(owner);
                        if (style == 3 && !m10rSupported) return;
                        UiState s = state(a);
                        Setting setting = s == null ? null : s.settings.get(style);
                        requested = setting != null && setting.enabled;
                        Prepared prepared = s == null ? null : s.prepared.get(style);
                        boolean hasPrepared = prepared != null && prepared.owner.get() == owner;
                        boolean validPrepared = isPreparedNow(a, owner, style, setting, prepared);
                        boolean allowed = LegendBokehRoutePolicy.mayCapture(requested,
                                currentOwner(a) == owner, hasPrepared, validPrepared);
                        if (!allowed) {
                            p.setResult(Boolean.FALSE);
                            toast(a, "虚化请求尚未就绪，已阻止本次拍摄");
                            log("shutter blocked style=" + style + " prepared=false");
                        }
                    } catch (Throwable t) {
                        if (requested) {
                            p.setResult(Boolean.FALSE);
                            log("shutter guard failed closed " + t.getClass().getSimpleName());
                        }
                    }
                }
            }));

            HOOKS.addAll(staged);
            installed = true;
            log("hooks installed for exact Camera SHA and main process");
        } catch (Throwable t) {
            for (int i = staged.size() - 1; i >= 0; i--) try { staged.get(i).unhook(); } catch (Throwable ignored) {}
            clearResolved();
            log("install rejected " + t.getClass().getSimpleName());
        }
    }

    private static void resolveAndValidate(ClassLoader loader) throws Exception {
        Class<?> camera = load("com.android.camera.Camera", loader);
        Class<?> cameraBase = load("com.android.camera.a", loader);
        Class<?> module = load(MODULE_NAME, loader);
        Class<?> moduleInterface = load("com.android.camera.module.W", loader);
        Class<?> moduleBase = load("com.android.camera.module.r", loader);
        Class<?> camera2 = load("com.android.camera.module.Camera2Module", loader);
        Class<?> moduleParam = load("y3.t", loader);
        Class<?> baseParam = load("y3.f", loader);
        Class<?> modeDevice = load("T3.c", loader);
        Class<?> baseMode = load("y3.a", loader);
        Class<?> portraitDevice = load("com.android.camera.features.mode.portrait.j", loader);
        Class<?> manager = load("j6.e", loader);
        Class<?> legendManager = load("l6.g", loader);
        Class<?> managerInterface = load("j6.k", loader);
        Class<?> cap = load("j9.e", loader);
        Class<?> capTools = load("j9.f", loader);
        Class<?> configManager = load("j9.g0", loader);
        Class<?> cameraConfig = load("j9.h0", loader);
        Class<?> requestConfig = load("j9.C1", loader);
        Class<?> request = load("rh.c", loader);
        Class<?> portraitInfo = load("rh.a", loader);
        Class<?> portraitEntry = load("rh.b", loader);
        Class<?> keyWrapper = load("ga.C0", loader);
        Class<?> streamWrapper = load("ga.x0", loader);
        Class<?> requestWrapper = load("ga.z0", loader);
        Class<?> shutter = load("l6.f", loader);
        Class<?> legendaryAction = load("com.android.camera.features.mode.legendary.LegendaryModule$a", loader);
        Class<?> start = load("com.android.camera.module.loader.base.StartControl", loader);
        Class<?> zoom = load("f9.a", loader);
        Class<?> legendZoom = load("T3.a", loader);
        Class<?> imageZoom = load("h9.s", loader);
        Class<?> baseZoom = load("g9.h", loader);
        Class<?> zoomToggle = load("com.android.camera.ui.zoom.ZoomRatioToggleView", loader);
        Class<?> zoomText = load("com.android.camera.ui.zoom.ZoomTextImageView", loader);
        Class<?> zoomUiGate = load("V6.e", loader);
        Class<?> component = load("r2.A", loader);
        Class<?> repository = load("g2.a", loader);
        Class<?> activityModel = load("oh.b", loader);
        Class<?> lensConfig = load("u6.f", loader);
        Class<?> simpleMode = load("K2.b", loader);
        Class<?> captureTask = load("j9.y0", loader);
        Class<?> requestBuilder = CaptureRequest.Builder.class;
        Class<?> requestBuilderTools = load("j9.k0", loader);
        Class<?> factoryConsumer = load("j9.S", loader);
        if (captureTask.getDeclaredMethod("p0").getReturnType() != int.class
                || captureTask.getDeclaredMethod("r").getReturnType() != android.hardware.camera2.CameraCaptureSession.class
                || captureTask.getDeclaredMethod("C").getReturnType() != CaptureRequest.Builder.class
                || captureTask.getDeclaredField("s").getType() != android.os.Handler.class
                || captureTask.getDeclaredField("T").getType() != Object.class
                || manager.getDeclaredField("a").getType() != load("j9.a", loader))
            throw new IllegalStateException("OEM aperture submission ABI mismatch");
        Class<?> routePolicy = LegendBokehRoutePolicy.class;
        for (Class<?> type : new Class<?>[]{camera, cameraBase, module, moduleInterface, moduleBase, camera2, moduleParam,
                baseParam, modeDevice, baseMode, portraitDevice, manager, legendManager, managerInterface, cap, capTools, configManager, cameraConfig,
                requestConfig, request, portraitInfo, portraitEntry, keyWrapper, streamWrapper,
                requestWrapper, shutter, legendaryAction, start, zoom, legendZoom, imageZoom, baseZoom, zoomToggle, zoomText, zoomUiGate, component, repository, activityModel,
                lensConfig, simpleMode, captureTask, requestBuilderTools, factoryConsumer}) {
            if (type.getClassLoader() != loader) throw new IllegalStateException("OEM defining-loader mismatch: " + type.getName());
        }
        if (modeDevice.getSuperclass() != baseMode || portraitDevice.getSuperclass() != baseMode
                || baseMode.getDeclaredMethod("B").getReturnType() != int.class
                || portraitDevice.getDeclaredMethod("B").getReturnType() != int.class
                || capTools.getDeclaredMethod("i5", cap).getReturnType() != boolean.class)
            throw new IllegalStateException("portrait extended-scene source contract mismatch");
        if (legendManager.getSuperclass() != manager) throw new IllegalStateException("legend camera manager base mismatch");
        if (!ExactModuleContract.validClass(module, moduleInterface, loader, MODULE_NAME)
                || !moduleParam.isAssignableFrom(baseParam)
                || !moduleBase.isAssignableFrom(module)
                || !shutter.isAssignableFrom(legendaryAction)
                || legendaryAction.getDeclaredField("g").getType() != module
                || routePolicy.getClassLoader() != LegendBokehControl.class.getClassLoader())
            throw new IllegalStateException("mode owner or callback contract mismatch");

        Method getParam = camera2.getDeclaredMethod("getModuleDeviceParam");
        if (getParam.getReturnType() != moduleParam || modeDevice.getDeclaredMethod("E", baseParam).getReturnType() != int.class
                || modeDevice.getDeclaredMethod("d", managerInterface).getReturnType() != void.class
                || manager.getDeclaredMethod("k0").getReturnType() != void.class
                || module.getDeclaredMethod("onActive").getReturnType() != void.class
                || moduleBase.getDeclaredMethod("onActive").getReturnType() != void.class)
            throw new IllegalStateException("capture graph method signature mismatch");
        if (cameraBase.getDeclaredMethod("onResume").getReturnType() != void.class
                || cameraBase.getDeclaredMethod("onPause").getReturnType() != void.class
                || shutter.getDeclaredMethod("onShutterButtonClick", int.class).getReturnType() != boolean.class)
            throw new IllegalStateException("lifecycle or shutter signature mismatch");
        if (camera.getMethod("Lq").getReturnType() != activityModel
                || camera.getDeclaredMethod("dispatchTouchEvent", MotionEvent.class).getReturnType() != boolean.class
                || activityModel.getDeclaredField("o").getType() != moduleInterface
                || module.getMethod("isCreated").getReturnType() != boolean.class
                || module.getMethod("isDeparted").getReturnType() != boolean.class
                || module.getMethod("isBlockSnap").getReturnType() != boolean.class
                || module.getMethod("getModuleIndex").getReturnType() != int.class)
            throw new IllegalStateException("current owner lifecycle contract mismatch");
        if (captureTask.getDeclaredMethod("E1", int.class, requestBuilder).getReturnType() != void.class
                || captureTask.getDeclaredField("E").getType() != cap
                || captureTask.getDeclaredField("F").getType() != configManager
                || requestBuilderTools.getDeclaredMethod("z", requestBuilder, cap, cameraConfig).getReturnType() != void.class
                || !Modifier.isStatic(requestBuilderTools.getDeclaredMethod("z", requestBuilder, cap, cameraConfig).getModifiers())
                || configManager.getDeclaredMethod("d").getReturnType() != java.util.Optional.class
                || factoryConsumer.getDeclaredConstructor(configManager, int.class).getParameterTypes().length != 2
                || !java.util.function.Consumer.class.isAssignableFrom(factoryConsumer))
            throw new IllegalStateException("per-request bokeh path mismatch");
        if (camera.getDeclaredMethod("J7", start).getReturnType() != void.class
                || start.getDeclaredMethod("setNeedSwitch", boolean.class).getReturnType() != start
                || start.getDeclaredMethod("setResetType", int.class).getReturnType() != start
                || start.getDeclaredMethod("setViewConfigType", int.class).getReturnType() != start
                || module.getMethod("getZoomManager").getReturnType() != zoom
                || zoom.getDeclaredMethod("setZoomRatio", float.class).getReturnType() != void.class
                || zoom.getDeclaredMethod("L").getReturnType() != float.class)
            throw new IllegalStateException("module apply or zoom contract mismatch");
        if (legendZoom.getSuperclass() != imageZoom || imageZoom.getSuperclass() != baseZoom
                || imageZoom.getDeclaredField("o").getType() != moduleBase
                || baseZoom.getDeclaredMethod("E6").getReturnType() != void.class
                || baseZoom.getDeclaredMethod("E0").getReturnType() != android.util.Range.class
                || !zoom.isAssignableFrom(legendZoom))
            throw new IllegalStateException("Legend zoom initialization contract mismatch");
        if (zoomUiGate.getDeclaredMethod("F0").getReturnType() != boolean.class
                || zoomUiGate.getDeclaredMethod("a").getReturnType() != java.util.Optional.class
                || !Modifier.isStatic(zoomUiGate.getDeclaredMethod("a").getModifiers())
                || !ViewGroup.class.isAssignableFrom(zoomToggle) || !View.class.isAssignableFrom(zoomText)
                || zoomToggle.getDeclaredMethod("onClick", View.class).getReturnType() != void.class
                || zoomToggle.getDeclaredMethod("C").getReturnType() != boolean.class
                || zoomToggle.getDeclaredMethod("E").getReturnType() != boolean.class
                || zoomToggle.getDeclaredMethod("x").getReturnType() != boolean.class
                || zoomToggle.getDeclaredField("q").getType() != int.class
                || zoomToggle.getDeclaredField("o").getType() != int.class
                || zoomText.getDeclaredMethod("getZoomRatio").getReturnType() != float.class
                || imageZoom.getDeclaredMethod("v0", float.class, int.class).getReturnType() != boolean.class)
            throw new IllegalStateException("OEM zoom UI contract mismatch");
        if (manager.getDeclaredField("b").getType() != load("com.android.camera.module.r", loader)
                || manager.getDeclaredField("N").getType() != cap
                || manager.getDeclaredMethod("K0").getReturnType() != configManager
                || manager.getDeclaredMethod("c").getReturnType() != cap
                || manager.getDeclaredMethod("o0").getReturnType() != int.class
                || manager.getDeclaredMethod("getActualCameraId").getReturnType() != int.class
                || configManager.getDeclaredField("a").getType() != cameraConfig
                || configManager.getDeclaredField("b").getType() != requestConfig
                || cameraConfig.getDeclaredMethod("k", request).getReturnType() != boolean.class
                || requestConfig.getDeclaredMethod("a", keyWrapper, Object.class).getReturnType() != void.class)
            throw new IllegalStateException("camera config or stream setter mismatch");
        if (lensConfig.getDeclaredMethod("T").getReturnType() != lensConfig
                || lensConfig.getDeclaredMethod("v").getReturnType() != int.class
                || lensConfig.getDeclaredMethod("d").getReturnType() != int.class
                || lensConfig.getDeclaredMethod("y").getReturnType() != int.class
                || simpleMode.getDeclaredMethod("b0").getReturnType() != boolean.class)
            throw new IllegalStateException("portrait route predicate mismatch");

        Field ownerField = load("com.android.camera.module.r", loader).getDeclaredField("mCameraManager");
        if (ownerField.getType() != managerInterface) throw new IllegalStateException("module manager field mismatch");
        Field capChars = cap.getDeclaredField("d");
        if (capChars.getType() != CameraCharacteristics.class || cap.getDeclaredMethod("o").getReturnType() != portraitInfo)
            throw new IllegalStateException("capability source mismatch");
        if (capTools.getDeclaredMethod("i2", cap).getReturnType() != boolean.class
                || capTools.getDeclaredMethod("j2", cap).getReturnType() != boolean.class
                || capTools.getDeclaredMethod("k2", cap).getReturnType() != boolean.class)
            throw new IllegalStateException("bokeh capability predicate mismatch");
        if (request.getDeclaredConstructor().getParameterTypes().length != 0
                || request.getDeclaredMethod("c", boolean.class).getReturnType() != byte[].class
                || request.getDeclaredField("a").getType() != int.class
                || request.getDeclaredField("b").getType() != int.class
                || request.getDeclaredField("c").getType() != int.class
                || request.getDeclaredField("d").getType() != int.class
                || request.getDeclaredField("e").getType() != int.class
                || request.getDeclaredField("f").getType() != float.class)
            throw new IllegalStateException("bokeh request layout mismatch");
        for (String name : new String[]{"m", "n", "a", "b", "c", "d"})
            if (portraitInfo.getDeclaredField(name).getType() != int.class)
                throw new IllegalStateException("native bokeh header field mismatch " + name);
        if (request.getDeclaredField("g").getType() != float.class
                || request.getDeclaredField("h").getType() != int.class
                || request.getDeclaredField("i").getType() != int.class
                || request.getDeclaredField("j").getType() != int.class
                || request.getDeclaredField("k").getType() != int.class)
            throw new IllegalStateException("bokeh request body layout mismatch");
        if (moduleParam.getDeclaredField("a").getType() != int.class
                || moduleParam.getDeclaredField("b").getType() != int.class
                || moduleParam.getDeclaredField("c").getType() != int.class
                || moduleParam.getDeclaredField("d").getType() != cap)
            throw new IllegalStateException("module parameter data layout mismatch");
        if (cameraConfig.getDeclaredField("c0").getType() != float.class
                || cameraConfig.getDeclaredField("B2").getType() != int.class
                || cameraConfig.getDeclaredField("M1").getType() != boolean.class
                || cameraConfig.getDeclaredField("K3").getType() != request)
            throw new IllegalStateException("active camera request field mismatch");
        if (portraitInfo.getDeclaredField("h").getType() != ArrayList.class
                || portraitEntry.getDeclaredField("a").getType() != float.class
                || portraitEntry.getDeclaredField("b").getType() != float.class
                || portraitEntry.getDeclaredField("c").getType() != float.class
                || portraitEntry.getDeclaredField("f").getType() != ArrayList.class
                || portraitEntry.getDeclaredField("g").getType() != int.class
                || portraitEntry.getDeclaredField("h").getType() != ArrayList.class
                || portraitEntry.getDeclaredField("i").getType() != HashMap.class
                || portraitEntry.getDeclaredField("e").getType() != int.class)
            throw new IllegalStateException("portrait capability layout mismatch");

        Class<?> characteristicKey = CameraCharacteristics.Key.class;
        Method keyName = characteristicKey.getMethod("getName");
        if (keyName.getReturnType() != String.class) throw new IllegalStateException("camera key name API mismatch");
        Class<?> key = keyWrapper;
        Method wrapperName = key.getDeclaredMethod("b");
        if (wrapperName.getReturnType() != String.class) throw new IllegalStateException("OEM key wrapper mismatch");
        Object stream = wrapperKey(streamWrapper, "E", key);
        Object requestTag = wrapperKey(requestWrapper, "k4", key);
        Object style = wrapperKey(streamWrapper, "f0", key);
        Method keyValueMethod = key.getDeclaredMethod("a");
        if (keyValueMethod.getReturnType() != Object.class
                || !(XposedHelpers.callMethod(requestTag, "a") instanceof CaptureRequest.Key))
            throw new IllegalStateException("bokeh request CaptureRequest.Key accessor mismatch");
        if (!STREAM_KEY.equals(XposedHelpers.callMethod(stream, "b"))
                || !REQUEST_KEY.equals(XposedHelpers.callMethod(requestTag, "b"))
                || !STYLE_KEY.equals(XposedHelpers.callMethod(style, "b"))
                || stream == style || requestTag == style || stream == requestTag)
            throw new IllegalStateException("OEM stream/request/style keys are not the exact original wrappers");
        Field map = requestConfig.getDeclaredField("b");
        if (map.getType() != HashMap.class) throw new IllegalStateException("request map field mismatch");
        if (component.getMethod("getComponentValue", int.class).getReturnType() != String.class
                || !Modifier.isStatic(repository.getDeclaredMethod("a").getModifiers()))
            throw new IllegalStateException("style readback contract mismatch");

        cameraClass = camera; cameraBaseClass = cameraBase; moduleClass = module; moduleBaseClass = moduleBase;
        moduleInterfaceClass = moduleInterface; camera2ModuleClass = camera2; moduleParamClass = moduleParam;
        baseParamClass = baseParam; modeDeviceClass = modeDevice; baseModeDeviceClass = baseMode; managerClass = manager; legendManagerClass = legendManager;
        managerInterfaceClass = managerInterface; capabilitiesClass = cap; capabilityToolsClass = capTools;
        configManagerClass = configManager; cameraConfigClass = cameraConfig; requestConfigClass = requestConfig;
        requestClass = request; requestCapsClass = portraitInfo; portraitEntryClass = portraitEntry;
        keyClass = characteristicKey; keyWrapperClass = keyWrapper; streamKeyClass = streamWrapper;
        requestKeyClass = requestWrapper; styleKeyClass = streamWrapper; shutterClass = shutter;
        legendaryActionClass = legendaryAction; startControlClass = start; zoomInterfaceClass = zoom; legendZoomClass = legendZoom; baseZoomClass = baseZoom; imageZoomClass = imageZoom; zoomToggleClass = zoomToggle; zoomTextClass = zoomText; zoomUiGateClass = zoomUiGate;
        componentClass = component; repositoryClass = repository; activityModelClass = activityModel;
        lensConfigClass = lensConfig; simpleModeClass = simpleMode;
        captureTaskClass = captureTask; requestBuilderClass = requestBuilder;
        requestBuilderToolsClass = requestBuilderTools; factoryConsumerClass = factoryConsumer;
        moduleDeviceField = moduleBase.getDeclaredField("mModuleDevice");
        if (moduleDeviceField.getType() != load("y3.r", loader)) throw new IllegalStateException("module device owner field mismatch");
        moduleDeviceField.setAccessible(true);
        moduleCameraManagerField = ownerField; paramIndexField = moduleParam.getDeclaredField("a");
        paramFacingField = moduleParam.getDeclaredField("b"); paramCameraIdField = moduleParam.getDeclaredField("c");
        paramCapsField = moduleParam.getDeclaredField("d"); managerOwnerField = manager.getDeclaredField("b");
        managerCapsField = manager.getDeclaredField("N"); configManagerConfigField = configManager.getDeclaredField("a");
        configManagerRequestField = configManager.getDeclaredField("b"); requestConfigBokehField = cameraConfig.getDeclaredField("K3");
        requestMapField = map; capabilityCharacteristicsField = capChars;
        portraitEntriesField = portraitInfo.getDeclaredField("h");
        portraitEntryStartField = portraitEntry.getDeclaredField("a"); portraitEntryEndField = portraitEntry.getDeclaredField("b");
        portraitEntryFocalField = portraitEntry.getDeclaredField("c"); portraitEntryRolesField = portraitEntry.getDeclaredField("f");
        portraitEntryDefaultRoleField = portraitEntry.getDeclaredField("g"); portraitEntryAperturesField = portraitEntry.getDeclaredField("h");
        portraitEntryDefaultsField = portraitEntry.getDeclaredField("i"); portraitEntryZoomSupportedField = portraitEntry.getDeclaredField("e");
        for (Field f : new Field[]{ownerField, paramIndexField, paramFacingField, paramCameraIdField, paramCapsField,
                managerOwnerField, managerCapsField, configManagerConfigField, configManagerRequestField,
                requestConfigBokehField, requestMapField, capabilityCharacteristicsField, portraitEntriesField,
                portraitEntryStartField, portraitEntryEndField, portraitEntryFocalField, portraitEntryRolesField,
                portraitEntryDefaultRoleField, portraitEntryAperturesField, portraitEntryDefaultsField,
                portraitEntryZoomSupportedField, captureTask.getDeclaredField("E"),
                captureTask.getDeclaredField("F")}) f.setAccessible(true);
        captureTaskCapField = captureTask.getDeclaredField("E");
        captureTaskConfigManagerField = captureTask.getDeclaredField("F");
        streamKey = stream; requestKey = requestTag; styleKey = style;
        captureRequestBokehKey = (CaptureRequest.Key<?>)XposedHelpers.callMethod(requestTag, "a");
    }

    private static Object wrapperKey(Class<?> wrapper, String name, Class<?> expected) throws Exception {
        Field f = wrapper.getDeclaredField(name);
        if (!Modifier.isStatic(f.getModifiers()) || f.getType() != expected)
            throw new IllegalStateException("OEM key field mismatch " + wrapper.getName() + "." + name);
        f.setAccessible(true);
        Object value = f.get(null);
        if (value == null) throw new IllegalStateException("OEM key wrapper absent");
        return value;
    }

    private static Class<?> load(String name, ClassLoader loader) throws ClassNotFoundException {
        return Class.forName(name, false, loader);
    }

    private static void clearResolved() {
        cameraLoader = null; cameraClass = null; cameraBaseClass = null; moduleClass = null; moduleBaseClass = null;
        moduleInterfaceClass = null; camera2ModuleClass = null; moduleParamClass = null; baseParamClass = null;
        modeDeviceClass = null; baseModeDeviceClass = null; managerClass = null; legendManagerClass = null; managerInterfaceClass = null; capabilitiesClass = null;
        capabilityToolsClass = null; configManagerClass = null; cameraConfigClass = null; requestConfigClass = null;
        requestClass = null; requestCapsClass = null; portraitEntryClass = null; keyClass = null;
        keyWrapperClass = null; streamKeyClass = null; requestKeyClass = null; styleKeyClass = null;
        shutterClass = null; legendaryActionClass = null; startControlClass = null; zoomInterfaceClass = null; legendZoomClass = null; baseZoomClass = null; imageZoomClass = null; zoomToggleClass = null; zoomTextClass = null; zoomUiGateClass = null;
        componentClass = null; repositoryClass = null; activityModelClass = null;
        lensConfigClass = null; simpleModeClass = null;
        captureTaskClass = null; requestBuilderClass = null; requestBuilderToolsClass = null;
        factoryConsumerClass = null;
        streamKey = null; requestKey = null; styleKey = null;
        captureRequestBokehKey = null;
    }

    private static int resolveRoute(int facing, int cameraId, Object cap, int style) throws Throwable {
        if (facing != 0 || !isCap(cap)) return -1;
        RawCaps raw = rawCaps(cap);
        if (raw.state == RawCaps.PRESENT)
            return style >= 1 && style <= 3 && !readOptions(cap, style).isEmpty() ? DIRECT_ROUTE : -1;
        if (raw.state != RawCaps.ABSENT) return -1;
        Object lensInfo = XposedHelpers.callStaticMethod(lensConfigClass, "T");
        boolean nativeId = ((Integer)XposedHelpers.callMethod(lensInfo, "v")) == cameraId
                || ((Integer)XposedHelpers.callMethod(lensInfo, "d")) == cameraId
                || ((Integer)XposedHelpers.callMethod(lensInfo, "y")) == cameraId;
        boolean simple = (Boolean)XposedHelpers.callStaticMethod(simpleModeClass, "b0");
        return LegendBokehRoutePolicy.portraitRearMode(true, nativeId, capSupportsDual(cap),
                simple, capSupportsSingle(cap));
    }

    private static boolean capSupportsDual(Object cap) throws Throwable {
        return (Boolean)XposedHelpers.callStaticMethod(capabilityToolsClass, "j2", cap);
    }
    private static boolean capSupportsSingle(Object cap) throws Throwable {
        return (Boolean)XposedHelpers.callStaticMethod(capabilityToolsClass, "k2", cap);
    }

    private static boolean hasBokehCapability(Object cap, int style) throws Throwable {
        if (!isCap(cap) || style < 1 || style > 3 || XposedHelpers.callMethod(cap, "o") == null)
            return false;
        RawCaps raw = rawCaps(cap);
        if (raw.state == RawCaps.UNKNOWN) return false;
        List<Option> options = readOptions(cap, style);
        if (options.isEmpty()) return false;
        return raw.state == RawCaps.ABSENT
                || (Boolean)XposedHelpers.callStaticMethod(capabilityToolsClass, "i2", cap);
    }

    private static Object ownerForParam(Object param) {
        java.lang.ref.WeakReference<Object> ref = PARAM_OWNERS.get(param);
        return ref == null ? null : ref.get();
    }

    private static void buildOrClearRequest(Object manager, String source) {
        if (manager == null) return;
        synchronized (manager) { buildOrClearRequestLocked(manager, source); }
    }

    private static void applyExactCaptureBokeh(Object task, Object builder) {
        UiState matchedState = null;
        Prepared matchedPrepared = null;
        int matchedStyle = 0;
        try {
            if (task == null || task.getClass() != captureTaskClass || task.getClass().getClassLoader() != cameraLoader
                    || !(builder instanceof CaptureRequest.Builder)) return;
            Object g0 = objectField(task, captureTaskConfigManagerField);
            Object cap = objectField(task, captureTaskCapField);
            if (g0 == null || g0.getClass() != configManagerClass || !isCap(cap)) return;
            synchronized (UI) {
                for (Map.Entry<Activity, UiState> entry : UI.entrySet()) {
                    Activity a = entry.getKey(); UiState state = entry.getValue();
                    Object owner = currentOwner(a);
                    if (owner == null || !isExactModule(owner) || moduleIndex(owner) != MODE) continue;
                    Object manager = objectField(owner, moduleCameraManagerField);
                    if (manager == null || !validManager(manager)
                            || XposedHelpers.callMethod(manager, "K0") != g0
                            || XposedHelpers.callMethod(manager, "c") != cap) continue;
                    int style = currentStyle(owner);
                    Setting setting = state.settings.get(style);
                    Prepared prepared = state.prepared.get(style);
                    if (setting == null || !setting.enabled || !isPreparedNow(a, owner, style, setting, prepared)) continue;
                    matchedState = state;
                    matchedPrepared = prepared;
                    matchedStyle = style;
                    Object config = objectField(g0, configManagerConfigField);
                    XposedHelpers.callStaticMethod(requestBuilderToolsClass, "z", builder, cap, config);
                    String mismatch = requestTagMismatch((CaptureRequest.Builder)builder, prepared);
                    if (mismatch != null) {
                        state.prepared.remove(style, prepared);
                        log("capture request bokeh tag unverified; prepared cleared style=" + style
                                + " reason=" + mismatch);
                    } else {
                        log("capture request bokeh tag verified style=" + style + " requestBytes=" + intField(prepared.request, requestClass.getDeclaredField("a")));
                    }
                    return;
                }
            }
        } catch (Throwable t) {
            if (matchedState != null && matchedPrepared != null)
                matchedState.prepared.remove(matchedStyle, matchedPrepared);
            log("per-request bokeh tag skipped; prepared cleared reason=" + errorText(t));
        }
    }

    private static String requestTagMismatch(CaptureRequest.Builder builder, Prepared prepared) {
        try {
            if (builder == null || prepared == null || captureRequestBokehKey == null)
                return "builder or OEM request key unavailable";
            int streamLength = intField(prepared.request, requestClass.getDeclaredField("k"));
            int requestLength = intField(prepared.request, requestClass.getDeclaredField("a"));
            if (!LegendBokehRoutePolicy.validRequestLengths(streamLength, requestLength))
                return "request lengths outside bounds: stream=" + streamLength + " request=" + requestLength;
            byte[] expected = (byte[])XposedHelpers.callMethod(prepared.request, "c", Boolean.FALSE);
            if (expected == null || expected.length != requestLength)
                return "serializer length=" + (expected == null ? -1 : expected.length) + "/" + requestLength;
            Object actual = builder.get((CaptureRequest.Key)captureRequestBokehKey);
            if (!(actual instanceof byte[])) return "CaptureRequest.Builder.get returned "
                    + (actual == null ? "null" : actual.getClass().getName());
            byte[] actualBytes = (byte[])actual;
            if (actualBytes.length != requestLength || !sameBytes(expected, actualBytes))
                return "builder bytes=" + actualBytes.length + "/" + requestLength + " differ from OEM serializer";
            return null;
        } catch (Throwable t) {
            return errorText(t);
        }
    }

    private static void buildOrClearRequestLocked(Object manager, String source) {
        Object changedConfig = null, changedRequestState = null, changedRequest = null, changedConfigManager = null;
        Object previousRequest = null, previousStream = null;
        byte[] changedStream = null;
        boolean requestChanged = false, streamChanged = false, streamWritten = false;
        boolean hadStream = false, refreshAttempted = false;
        UiState transactionState = null;
        int transactionStyle = 0;
        Applied originalApplied = null, committedApplied = null;
        Prepared originalPrepared = null, committedPrepared = null;
        try {
            if (manager == null || !validManager(manager)
                    || manager.getClass().getClassLoader() != cameraLoader) return;
            Object owner = objectField(manager, managerOwnerField);
            if (!isExactModule(owner) || moduleIndex(owner) != MODE
                    || objectField(owner, moduleCameraManagerField) != manager) return;
            Activity a = moduleActivity(owner);
            if (a == null || currentOwner(a) != owner) return;
            int style = currentStyle(owner);
            if (style < 1 || style > 3) return;
            UiState state = state(a);
            if (state == null) return;
            transactionState = state;
            transactionStyle = style;
            Setting setting = state.settings.get(style);
            if (setting == null || !setting.enabled) {
                clearApplied(state, style);
                state.prepared.remove(style);
                return;
            }
            Applied previousApplied = state.applied.get(style);
            if (previousApplied != null && previousApplied.owner.get() != owner) {
                clearApplied(state, style);
                state.prepared.remove(style);
            }
            if (style == 3 && !m10rSupported) {
                failPending(a, owner, style, "M10R profile gate closed");
                return;
            }
            Object cap = XposedHelpers.callMethod(manager, "c");
            if (!hasBokehCapability(cap, style)) {
                failPending(a, owner, style, "current camera has no bokeh capability");
                return;
            }
            Object nativeCaps = XposedHelpers.callMethod(cap, "o");
            if (nativeCaps == null) {
                failPending(a, owner, style, "native bokeh header unavailable");
                return;
            }
            List<Option> options = readOptions(cap, style);
            Option option = findOption(options, setting);
            if (option == null) {
                failPending(a, owner, style, "selected focal or role is absent from current camera caps");
                return;
            }
            int facing = (Integer)XposedHelpers.callMethod(manager, "o0");
            int cameraId = (Integer)XposedHelpers.callMethod(manager, "getActualCameraId");
            int route = resolveRoute(facing, cameraId, cap, style);
            if (route == -1) {
                failPending(a, owner, style, "current camera has no native bokeh route");
                return;
            }
            Object g0 = XposedHelpers.callMethod(manager, "K0");
            Object config = objectField(g0, configManagerConfigField);
            Object requestState = objectField(g0, configManagerRequestField);
            float zoom = floatField(config, cameraConfigClass.getDeclaredField("c0"));
            float aperture = setting.aperture;
            if (!LegendBokehRoutePolicy.accepts(zoom, option.start, option.end, aperture, option.apertures)
                    || (!option.zoomSupported && finitePositive(setting.targetZoom)
                    && !near(zoom, setting.targetZoom))) {
                failPending(a, owner, style, "config zoom or aperture is outside current camera caps");
                return;
            }
            synchronized (config) {
            Prepared oldPrepared = state.prepared.get(style);
            Applied oldApplied = state.applied.get(style);
            originalPrepared = oldPrepared;
            originalApplied = oldApplied;
            previousRequest = objectField(config, requestConfigBokehField);
            Object baselineRequest = oldApplied != null && oldApplied.config.get() == config
                    && oldApplied.requestState.get() == requestState ? oldApplied.previousRequest : previousRequest;
            Map<Object, Object> requestMap = requestMap(requestState);
            synchronized (requestState) {
                hadStream = requestMap.containsKey(streamKey);
                previousStream = requestMap.get(streamKey);
            }
            boolean baselineHadStream = oldApplied != null && oldApplied.config.get() == config
                    && oldApplied.requestState.get() == requestState ? oldApplied.hadStream : hadStream;
            Object baselineStream = oldApplied != null && oldApplied.config.get() == config
                    && oldApplied.requestState.get() == requestState ? oldApplied.previousStream : previousStream;
            Object candidate = XposedHelpers.newInstance(requestClass);
            copyRequestHeader(nativeCaps, candidate);
            setField(candidate, "f", Float.valueOf(zoom));
            setField(candidate, "g", Float.valueOf(aperture));
            setField(candidate, "h", Integer.valueOf(option.direct ? style : option.role));
            setField(candidate, "i", Integer.valueOf(intField(config, cameraConfigClass.getDeclaredField("B2"))));
            setField(candidate, "j", Integer.valueOf(boolField(config, cameraConfigClass.getDeclaredField("M1")) ? 1 : 0));
            if (state.settings.get(style) != setting)
                throw new IllegalStateException("setting changed while OEM request was being prepared");
            Object request = sameRequestValues(previousRequest, candidate) ? previousRequest : candidate;
            requestChanged = request != previousRequest;
            changedConfig = config; changedRequestState = requestState; changedRequest = request;
            int expectedStreamLength = intField(request, requestClass.getDeclaredField("k"));
            int expectedRequestLength = intField(request, requestClass.getDeclaredField("a"));
            if (!LegendBokehRoutePolicy.validRequestLengths(expectedStreamLength, expectedRequestLength))
                throw new IllegalStateException("native request lengths outside safe bounds: stream="
                        + expectedStreamLength + " request=" + expectedRequestLength);
            byte[] serializedStream = (byte[])XposedHelpers.callMethod(request, "c", Boolean.TRUE);
            byte[] serializedRequest = (byte[])XposedHelpers.callMethod(request, "c", Boolean.FALSE);
            if (serializedStream == null || serializedStream.length != expectedStreamLength
                    || serializedRequest == null || serializedRequest.length != expectedRequestLength)
                throw new IllegalStateException("native serializer length mismatch: stream="
                        + (serializedStream == null ? -1 : serializedStream.length) + "/" + expectedStreamLength
                        + " request=" + (serializedRequest == null ? -1 : serializedRequest.length)
                        + "/" + expectedRequestLength);
            if (requestChanged) {
                XposedHelpers.callMethod(config, "k", request);
                if (objectField(config, requestConfigBokehField) != request)
                    throw new IllegalStateException("OEM request setter did not retain bokeh request");
            }
            if (streamKey == styleKey || streamKey == requestKey || STYLE_KEY.equals(XposedHelpers.callMethod(streamKey, "b")))
                throw new IllegalStateException("attempted to use the original style key for bokeh");
            byte[] stream = oldApplied != null && oldApplied.config.get() == config
                    && oldApplied.requestState.get() == requestState && previousStream == oldApplied.stream
                    && sameBytes(oldApplied.stream, serializedStream) ? oldApplied.stream : serializedStream;
            streamChanged = !hadStream || !(previousStream instanceof byte[] && sameBytes(stream, (byte[])previousStream));
            Object storedStream;
            synchronized (requestState) {
                if (previousStream != stream) {
                    changedStream = stream;
                    streamWritten = true;
                    XposedHelpers.callMethod(requestState, "a", streamKey, stream);
                }
                storedStream = requestMap(requestState).get(streamKey);
            }
            if (storedStream != stream || !(storedStream instanceof byte[]) || !sameBytes(stream, (byte[])storedStream))
                throw new IllegalStateException("OEM request state rejected the bokeh stream key");
            if (!REQUEST_KEY.equals(XposedHelpers.callMethod(requestKey, "b")))
                throw new IllegalStateException("request key contract changed");
            changedConfigManager = g0;
            if (requestChanged || streamChanged) {
                refreshAttempted = true;
                refreshPreview(manager, g0, "inline-aperture".equals(source));
            }
            if (state.settings.get(style) != setting)
                throw new IllegalStateException("setting changed while OEM request was being prepared");
            Applied applied = new Applied(owner, config, requestState, request, baselineRequest,
                    stream, baselineHadStream, baselineStream);
            committedApplied = applied;
            state.applied.put(style, applied);
            Prepared prepared = new Prepared(owner, setting, config, cap, style, route, cameraId, zoom,
                    option.direct, option.role, aperture, applied);
            committedPrepared = prepared;
            state.prepared.put(style, prepared);
            Pending pending = state.pending.get(style);
            if (pending != null && pending.next == setting) state.pending.remove(style);
            log("request prepared source=" + source + " style=" + style + " route="
                    + (route == DIRECT_ROUTE ? "legend" : Integer.toHexString(route)) + " zoom=" + zoom
                    + " streamBytes=" + expectedStreamLength + " requestBytes=" + expectedRequestLength
                    + " serializer-verified; native graph unverified");
            }
        } catch (Throwable t) {
            try {
                if (requestChanged && changedConfig != null
                        && objectField(changedConfig, requestConfigBokehField) == changedRequest) {
                    if (previousRequest != null) XposedHelpers.callMethod(changedConfig, "k", previousRequest);
                    else requestConfigBokehField.set(changedConfig, null);
                }
            } catch (Throwable ignored) {}
            try {
                if (changedRequestState != null && streamWritten && changedStream != null) {
                    synchronized (changedRequestState) {
                        Map<Object, Object> map = requestMap(changedRequestState);
                        if (map.get(streamKey) == changedStream) {
                            if (hadStream) map.put(streamKey, previousStream);
                            else map.remove(streamKey);
                        }
                    }
                }
            } catch (Throwable ignored) {}
            try {
                if (transactionState != null && committedApplied != null
                        && transactionState.applied.remove(transactionStyle, committedApplied)
                        && originalApplied != null)
                    transactionState.applied.put(transactionStyle, originalApplied);
                if (transactionState != null && committedPrepared != null
                        && transactionState.prepared.remove(transactionStyle, committedPrepared)
                        && originalPrepared != null)
                    transactionState.prepared.put(transactionStyle, originalPrepared);
            } catch (Throwable ignored) {}
            if (refreshAttempted && changedConfigManager != null) try { refreshPreview(manager, changedConfigManager, "inline-aperture".equals(source)); }
            catch (Throwable ignored) {}
            log("request rejected source=" + source + " reason=" + errorText(t));
            try {
                if (manager != null && validManager(manager)) {
                    Object owner = objectField(manager, managerOwnerField);
                    Activity a = moduleActivity(owner);
                    int style = currentStyle(owner);
                    if (style > 0) failPending(a, owner, style, errorText(t));
                }
            } catch (Throwable ignored) {}
        }
    }

    private static void copyRequestHeader(Object nativeCaps, Object request) throws Exception {
        setField(request, "k", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("m"))));
        setField(request, "a", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("n"))));
        setField(request, "b", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("a"))));
        setField(request, "c", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("b"))));
        setField(request, "d", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("c"))));
        setField(request, "e", Integer.valueOf(intField(nativeCaps, requestCapsClass.getDeclaredField("d"))));
    }

    private static boolean sameRequestValues(Object left, Object right) {
        if (left == null || right == null || left.getClass() != requestClass || right.getClass() != requestClass)
            return false;
        try {
            for (String name : new String[]{"a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k"}) {
                Field field = requestClass.getDeclaredField(name);
                field.setAccessible(true);
                if (field.getType() == float.class) {
                    if (Float.floatToIntBits(field.getFloat(left)) != Float.floatToIntBits(field.getFloat(right)))
                        return false;
                } else if (field.getInt(left) != field.getInt(right)) return false;
            }
            return true;
        } catch (Throwable ignored) { return false; }
    }

    private static void refreshPreview(Object manager, Object configManager, boolean submit) throws Throwable {
        Object optional = XposedHelpers.callMethod(configManager, "d");
        if (!(optional instanceof java.util.Optional))
            throw new IllegalStateException("active preview session optional unavailable");
        Object device = ((java.util.Optional)optional).orElse(null);
        Object consumer = XposedHelpers.newInstance(factoryConsumerClass, configManager, Integer.valueOf(1));
        if (!submit) {
            // Session preparation writes the builder; the OEM session-start path submits it.
            ((java.util.Optional)optional).ifPresent((java.util.function.Consumer)consumer);
            return;
        }
        Object owner = objectField(manager, managerOwnerField);
        Object cap = XposedHelpers.callMethod(manager, "c");
        if (!validManager(manager) || !isExactModule(owner) || moduleIndex(owner) != MODE
                || device == null || device.getClass() != captureTaskClass
                || device.getClass().getClassLoader() != cameraLoader
                || XposedHelpers.getObjectField(manager, "a") != device
                || XposedHelpers.callMethod(manager, "K0") != configManager
                || objectField(device, captureTaskConfigManagerField) != configManager
                || objectField(device, captureTaskCapField) != cap
                || XposedHelpers.callMethod(device, "r") == null
                || XposedHelpers.callMethod(device, "C") == null)
            throw new IllegalStateException("aperture repeating request has no exact active camera/session");
        Object config = objectField(configManager, configManagerConfigField);
        Object expectedRequest = objectField(config, requestConfigBokehField);
        Object cameraLock = XposedHelpers.getObjectField(device, "T");
        android.os.Handler worker = (android.os.Handler)XposedHelpers.getObjectField(device, "s");
        if (worker == null || cameraLock == null || expectedRequest == null)
            throw new IllegalStateException("aperture camera worker or request is unavailable");
        Runnable update = () -> {
            try {
                // Queue beyond the config monitor held by preparation; mutate and submit the
                // builder together on the OEM camera worker, under its own reentrant lock.
                synchronized (cameraLock) {
                    Activity activity = moduleActivity(owner);
                    if (!installed || activity == null || currentOwner(activity) != owner
                            || moduleIndex(owner) != MODE || !isExactModule(owner)
                            || objectField(owner, moduleCameraManagerField) != manager
                            || XposedHelpers.getObjectField(manager, "a") != device
                            || XposedHelpers.callMethod(manager, "K0") != configManager
                            || objectField(device, captureTaskConfigManagerField) != configManager
                            || objectField(device, captureTaskCapField) != cap
                            || objectField(config, requestConfigBokehField) != expectedRequest
                            || XposedHelpers.callMethod(device, "r") == null
                            || XposedHelpers.callMethod(device, "C") == null) return;
                    ((java.util.function.Consumer)consumer).accept(device);
                    int sequence = (Integer)XposedHelpers.callMethod(device, "p0");
                    log("aperture repeating submitted sequence=" + sequence + " aperture="
                            + floatField(expectedRequest, requestClass.getDeclaredField("g")));
                }
            } catch (Throwable error) {
                // A failed async submission must not remain capture-ready.
                synchronized (UI) {
                    for (UiState state : UI.values()) {
                        for (int style = 1; style <= 3; style++) {
                            Prepared prepared = state.prepared.get(style);
                            if (prepared != null && prepared.owner.get() == owner
                                    && prepared.request == expectedRequest)
                                state.prepared.remove(style, prepared);
                        }
                    }
                }
                log("aperture repeating submission failed; prepared cleared " + errorText(error));
            }
        };
        if (!worker.post(update)) throw new IllegalStateException("aperture camera worker rejected submission");
    }

    private static List<Option> readOptions(Object cap, int style) throws Throwable {
        ArrayList<Option> out = new ArrayList<>();
        if (!isCap(cap) || style < 1 || style > 3) return out;
        RawCaps raw = rawCaps(cap);
        if (raw.state == RawCaps.PRESENT) {
            List<LegendBokehCaps.Entry> parsed;
            try { parsed = LegendBokehCaps.parse(raw.bytes); }
            catch (Throwable invalid) { return out; }
            for (LegendBokehCaps.Entry e : parsed) {
                if (!e.supports(style) || e.apertures.length == 0) continue;
                float def;
                try { def = e.defaultAperture(style); }
                catch (Throwable missingDefault) { continue; }
                if (!finitePositive(def) || !contains(e.apertures, def)) continue;
                out.add(new Option(true, e.focalMm, e.zoomStart, e.zoomEnd, style, e.apertures,
                        def, e.zoomSupported));
            }
            return out;
        }
        if (raw.state != RawCaps.ABSENT) return out;
        Object info = XposedHelpers.callMethod(cap, "o");
        if (info == null) return out;
        Object rawList = portraitEntriesField.get(info);
        if (!(rawList instanceof List)) return out;
        for (Object entry : (List<?>)rawList) {
            if (entry == null || entry.getClass() != portraitEntryClass) continue;
            int role = intField(entry, portraitEntryDefaultRoleField);
            Object rolesObj = portraitEntryRolesField.get(entry);
            Object apertureObj = portraitEntryAperturesField.get(entry);
            Object defaultsObj = portraitEntryDefaultsField.get(entry);
            if (!(rolesObj instanceof List) || !(apertureObj instanceof List) || !(defaultsObj instanceof Map)
                    || !((List<?>)rolesObj).contains(Integer.valueOf(role))) continue;
            float start = floatField(entry, portraitEntryStartField);
            float end = floatField(entry, portraitEntryEndField);
            float focal = floatField(entry, portraitEntryFocalField);
            ArrayList<Float> apertures = new ArrayList<>();
            for (Object value : (List<?>)apertureObj)
                if (value instanceof Float && finitePositive(((Float)value).floatValue())) apertures.add((Float)value);
            if (!finitePositive(start) || !finitePositive(end) || end < start || !finitePositive(focal)
                    || apertures.isEmpty()) continue;
            float def = Float.NaN;
            Object defaultValue = ((Map<?, ?>)defaultsObj).get(Integer.valueOf(role));
            if (defaultValue instanceof Float) def = ((Float)defaultValue).floatValue();
            if (!contains(apertures, def)) continue;
            float[] values = new float[apertures.size()];
            for (int i = 0; i < values.length; i++) values[i] = apertures.get(i);
            out.add(new Option(false, focal, start, end, role, values, def,
                    intField(entry, portraitEntryZoomSupportedField) != 0));
        }
        return out;
    }

    private static RawCaps rawCaps(Object cap) {
        try {
            if (!isCap(cap)) return new RawCaps(RawCaps.UNKNOWN, null);
            Object value = capabilityCharacteristicsField.get(cap);
            if (!(value instanceof CameraCharacteristics)) return new RawCaps(RawCaps.UNKNOWN, null);
            for (CameraCharacteristics.Key<?> key : ((CameraCharacteristics)value).getKeys()) {
                if (!CAPS_KEY.equals(key.getName())) continue;
                Object raw = ((CameraCharacteristics)value).get((CameraCharacteristics.Key)key);
                if (raw == null) return new RawCaps(RawCaps.ABSENT, null);
                if (!(raw instanceof byte[])) return new RawCaps(RawCaps.UNKNOWN, null);
                byte[] bytes = (byte[])raw;
                return bytes.length == 0 ? new RawCaps(RawCaps.ABSENT, null)
                        : new RawCaps(RawCaps.PRESENT, bytes);
            }
            return new RawCaps(RawCaps.ABSENT, null);
        } catch (Throwable ignored) { return new RawCaps(RawCaps.UNKNOWN, null); }
    }

    private static Option findOption(List<Option> options, Setting setting) {
        if (options == null || setting == null) return null;
        for (Option o : options) {
            if (o.direct == setting.direct && Float.floatToIntBits(o.focal) == Float.floatToIntBits(setting.focal)
                    && Float.floatToIntBits(o.start) == Float.floatToIntBits(setting.start)
                    && Float.floatToIntBits(o.end) == Float.floatToIntBits(setting.end)
                    && o.role == setting.role && contains(o.apertures, setting.aperture)) return o;
        }
        return null;
    }

    private static boolean isPreparedNow(Activity a, Object owner, int style, Setting setting, Prepared p) {
        try {
            if (a == null || owner == null || setting == null || !setting.enabled || p == null
                    || p.owner.get() != owner || p.setting != setting || p.style != style
                    || p.config.get() == null || p.cap.get() == null || currentOwner(a) != owner
                    || moduleIndex(owner) != MODE || !moduleAlive(owner)) return false;
            Object manager = objectField(owner, moduleCameraManagerField);
            if (manager == null || !validManager(manager) || XposedHelpers.callMethod(manager, "c") != p.cap.get()) return false;
            Object g0 = XposedHelpers.callMethod(manager, "K0");
            Object config = objectField(g0, configManagerConfigField);
            if (config != p.config.get()) return false;
            float zoom = floatField(config, cameraConfigClass.getDeclaredField("c0"));
            if (Float.floatToIntBits(zoom) != Float.floatToIntBits(p.zoom)) return false;
            if (!setting.zoomSupported && finitePositive(setting.targetZoom)) {
                Object zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
                float liveZoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue();
                if (!near(liveZoom, setting.targetZoom) || !near(zoom, setting.targetZoom)) return false;
            }
            if (objectField(config, requestConfigBokehField) != p.request
                    || Float.floatToIntBits(floatField(p.request, requestClass.getDeclaredField("f")))
                            != Float.floatToIntBits(zoom)
                    || Float.floatToIntBits(floatField(p.request, requestClass.getDeclaredField("g")))
                            != Float.floatToIntBits(p.aperture)
                    || intField(p.request, requestClass.getDeclaredField("h")) != (p.direct ? style : p.role))
                return false;
            UiState state = state(a);
            Applied applied = state == null ? null : state.applied.get(style);
            Object requestState = objectField(g0, configManagerRequestField);
            if (applied == null || applied.request != p.request || applied.requestState.get() != requestState
                    || p.requestState.get() != requestState || applied.stream != p.stream) return false;
            synchronized (requestState) {
                Object bytes = requestMap(requestState).get(streamKey);
                if (bytes != p.stream || !(bytes instanceof byte[]) || !sameBytes(p.stream, (byte[])bytes)) return false;
            }
            int facing = (Integer)XposedHelpers.callMethod(manager, "o0");
            int id = (Integer)XposedHelpers.callMethod(manager, "getActualCameraId");
            int route = resolveRoute(facing, id, p.cap.get(), style);
            return route == p.route && id == p.cameraId && p.direct == setting.direct
                    && p.role == setting.role && Float.floatToIntBits(setting.aperture) == Float.floatToIntBits(p.aperture);
        } catch (Throwable ignored) { return false; }
    }

    private static void apply(Activity a, Object owner, int style, Dialog dialog, boolean enabled,
            Option option, float aperture) {
        if (!enabled) {
            applyOff(a, owner, style, dialog);
            return;
        }
        if (a == null || owner == null || currentOwner(a) != owner || style < 1 || style > 3
                || currentStyle(owner) != style) {
            log("apply rejected style=" + style + " reason=current mode owner changed");
            toast(a, "相机状态暂不可应用");
            return;
        }
        if (!moduleReady(owner)) {
            logModuleReadyFailure("apply", owner, style);
            toast(a, "相机状态暂不可应用");
            return;
        }
        if (style == 3 && !m10rSupported) {
            log("apply rejected style=" + style + " reason=M10R profile gate closed");
            toast(a, "M10R 当前设备门禁未开放");
            return;
        }
        UiState state = state(a);
        if (state == null) {
            log("apply rejected style=" + style + " reason=activity state unavailable");
            return;
        }
        if (option == null) {
            log("apply rejected style=" + style + " reason=no selected focal option");
            toast(a, "当前镜头没有可用的原厂虚化能力");
            return;
        }
        state.offZoomTap.cancel();
        state.offZoomTouch = null;
        Object cap = null, manager = null, zoomManager = null;
        float oldZoom = Float.NaN, targetZoom = Float.NaN;
        boolean zoomChanged = false, settingChanged = false;
        try {
            manager = objectField(owner, moduleCameraManagerField);
            if (manager == null || !validManager(manager)) throw new IllegalStateException("camera manager absent");
            cap = XposedHelpers.callMethod(manager, "c");
            List<Option> currentOptions = readOptions(cap, style);
            Option currentOption = findOption(currentOptions, new Setting(true, option.direct, option.focal,
                    option.start, option.end, option.role, option.defaultAperture, option.zoomSupported));
            if (currentOption == null) throw new IllegalStateException("current capability changed");
            if (!hasBokehCapability(cap, style))
                throw new IllegalStateException("native bokeh capability or header unavailable");
            zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
            oldZoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue();
            boolean canSetZoom = zoomManager != null && zoomInterfaceClass.isInstance(zoomManager);
            targetZoom = currentOption.start;
            if (!canSetZoom && !near(oldZoom, targetZoom))
                throw new IllegalStateException("zoom manager cannot select exact focal preset start");
            if (!LegendBokehRoutePolicy.accepts(targetZoom, currentOption.start,
                    currentOption.end, aperture, currentOption.apertures))
                throw new IllegalStateException("selected aperture or zoom is not supported");
            if (resolveRoute((Integer)XposedHelpers.callMethod(manager, "o0"),
                    (Integer)XposedHelpers.callMethod(manager, "getActualCameraId"), cap, style) == -1)
                throw new IllegalStateException("current camera has no native bokeh route");

            Setting previous = state.settings.get(style);
            Prepared oldPrepared = state.prepared.get(style);
            Applied oldApplied = state.applied.get(style);
            Setting next = new Setting(enabled, currentOption.direct, currentOption.focal,
                    currentOption.start, currentOption.end, currentOption.role, aperture,
                    currentOption.zoomSupported, targetZoom);
            Pending pending = new Pending(owner, previous, oldZoom, next, oldPrepared, oldApplied);
            if (!near(oldZoom, targetZoom)) {
                XposedHelpers.callMethod(zoomManager, "setZoomRatio", Float.valueOf(targetZoom));
                zoomChanged = true;
                float appliedZoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue();
                if (!near(appliedZoom, targetZoom))
                    throw new IllegalStateException("zoom setter retained " + appliedZoom + " instead of " + targetZoom);
            }
            boolean requestOnly = previous != null && previous.enabled && previous.direct == next.direct
                    && previous.role == next.role && near(previous.focal, next.focal)
                    && near(oldZoom, targetZoom) && isPreparedNow(a, owner, style, previous, oldPrepared);
            state.settings.put(style, next);
            settingChanged = true;
            state.prepared.remove(style);
            state.pending.put(style, pending);
            if (!enabled) {
                clearApplied(state, style);
            }
            if (requestOnly) buildOrClearRequest(manager, "inline-aperture");
            else refreshMode(a);
            if (enabled && state.settings.get(style) != next)
                throw new IllegalStateException("session preparation rolled back the requested setting");
            if (!enabled && state.pending.get(style) == pending) state.pending.remove(style);
            refreshButton(a, owner);
            if (dialog != null) dialog.dismiss();
            log("setting applied style=" + style + " enabled=" + enabled + " focal="
                    + LegendBokehCaps.focalLabel(currentOption.focal));
            refreshButton(a, owner);
        } catch (Throwable t) {
            try {
                UiState s = state(a);
                if (s != null && settingChanged) failPending(a, owner, style, errorText(t));
                else if (zoomChanged && zoomManager != null && finitePositive(oldZoom))
                    XposedHelpers.callMethod(zoomManager, "setZoomRatio", Float.valueOf(oldZoom));
            } catch (Throwable ignored) {}
            log("apply failed style=" + style + " reason=" + errorText(t));
            toast(a, "原厂虚化请求未能应用");
            refreshButton(a, owner);
        }
    }

    private static void observeOffZoomNativeClickAfter(XC_MethodHook.MethodHookParam p) {
        if (p.hasThrowable() || p.thisObject == null || p.thisObject.getClass() != zoomToggleClass
                || p.args == null || p.args.length != 1 || !(p.args[0] instanceof View)) return;
        ViewGroup toggle = (ViewGroup)p.thisObject;
        View child = (View)p.args[0];
        if (child.getClass() != zoomTextClass || child.getParent() != toggle) return;
        Activity activity = null;
        UiState ui = null;
        synchronized (UI) {
            for (Map.Entry<Activity, UiState> entry : UI.entrySet()) {
                Activity candidate = entry.getKey();
                if (candidate != null && candidate.findViewById(ZOOM_TOGGLE_ID) == toggle) {
                    activity = candidate; ui = entry.getValue(); break;
                }
            }
        }
        if (activity == null || ui == null) return;
        int style = currentStyle(null);
        float requested = ((Float)XposedHelpers.callMethod(child, "getZoomRatio")).floatValue();
        OffZoomTapGate.Intent intent = ui.offZoomTap.pendingFor(activity, style, requested);
        if (intent == null) return;
        boolean selected = false;
        try {
            int index = toggle.indexOfChild(child);
            int currentIndex = intField(toggle, zoomToggleClass.getDeclaredField("o"));
            selected = index >= 0 && currentIndex == index && currentIndex != intent.initialIndex;
            Object owner = currentOwner(activity);
            if (!selected && validOwner(activity, owner) && moduleReady(owner)) {
                Object zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
                if (zoomManager != null && zoomInterfaceClass.isInstance(zoomManager)
                        && XposedHelpers.getObjectField(zoomManager, "o") == owner)
                    selected = near(((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue(), requested);
            }
        } catch (Throwable ignored) {}
        if (selected && ui.offZoomTap.dropHandled(intent))
            log("off zoom tap cancelled reason=original native child click applied ratio=" + requested);
    }

    private static void observeOffZoomTouch(XC_MethodHook.MethodHookParam p) {
        if (p.hasThrowable() || !(p.thisObject instanceof Activity)
                || ((Activity)p.thisObject).getClass() != cameraClass || p.args == null || p.args.length != 1
                || !(p.args[0] instanceof MotionEvent) || Looper.myLooper() != Looper.getMainLooper()) return;
        Activity a = (Activity)p.thisObject;
        MotionEvent event = (MotionEvent)p.args[0];
        UiState ui = stateIfPresent(a);
        if (ui == null) return;
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            ui.offZoomTouch = null;
            if (event.getPointerCount() != 1) return;
            Object owner = currentOwner(a);
            if (!validOwner(a, owner)) return;
            int style = currentStyle(owner);
            long now = SystemClock.uptimeMillis();
            Setting setting = ui.settings.get(style);
            if (style < 1 || style > 3 || (setting != null && setting.enabled)
                    || !ui.offZoomTap.inOffWindow(style, now)) return;
            ZoomHit hit = zoomHitAt(a, event.getRawX(), event.getRawY());
            if (hit == null || !hit.child.hasOnClickListeners()) return;
            int selectedIndex;
            try { selectedIndex = intField(hit.toggle, zoomToggleClass.getDeclaredField("o")); }
            catch (Throwable ignored) { return; }
            ui.offZoomTouch = new TouchCandidate(ui.offZoomTap.generation(), style,
                    event.getPointerId(0), event.getRawX(), event.getRawY(), event.getEventTime(),
                    hit.ratio, selectedIndex, hit.toggle, hit.child);
            return;
        }
        TouchCandidate down = ui.offZoomTouch;
        if (down == null) return;
        if (action == MotionEvent.ACTION_MOVE) {
            if (event.getPointerCount() != 1 || event.getPointerId(0) != down.pointerId
                    || distanceExceeded(a, down, event.getRawX(), event.getRawY())
                    || !pointInside(down.child.get(), event.getRawX(), event.getRawY())) ui.offZoomTouch = null;
            return;
        }
        ui.offZoomTouch = null;
        if (action != MotionEvent.ACTION_UP || event.getPointerCount() != 1
                || event.getPointerId(0) != down.pointerId) return;
        long duration = event.getEventTime() - down.downAt;
        long tapLimit = Math.max(120L, ViewConfiguration.getLongPressTimeout() - 50L);
        if (duration < 0 || duration > Math.min(OFF_ZOOM_TAP_MAX_MS, tapLimit)
                || distanceExceeded(a, down, event.getRawX(), event.getRawY())) return;
        ViewGroup originalToggle = down.toggle.get();
        View originalChild = down.child.get();
        if (originalToggle == null || originalChild == null || a.findViewById(ZOOM_TOGGLE_ID) != originalToggle
                || originalChild.getParent() != originalToggle) return;
        ZoomHit hit = zoomHitAt(a, event.getRawX(), event.getRawY());
        if (hit == null || hit.toggle != originalToggle || hit.child != originalChild || !near(hit.ratio, down.ratio)) return;
        Object owner = currentOwner(a);
        if (!validOwner(a, owner) || currentStyle(owner) != down.style) return;
        Setting setting = ui.settings.get(down.style);
        if (setting != null && setting.enabled) return;
        int selectedIndexNow;
        try { selectedIndexNow = intField(originalToggle, zoomToggleClass.getDeclaredField("o")); }
        catch (Throwable ignored) { return; }
        if (selectedIndexNow != down.selectedIndex) return;
        boolean parentEnabled = originalToggle.isEnabled();
        boolean childEnabled = originalChild.isEnabled();
        boolean f0Ready = nativeZoomClickGateReady();
        boolean configReady = false, animating = true, opticalZooming = true;
        try {
            configReady = (Boolean)XposedHelpers.callMethod(originalToggle, "C");
            animating = (Boolean)XposedHelpers.callMethod(originalToggle, "E");
            opticalZooming = (Boolean)XposedHelpers.callMethod(originalToggle, "x");
        } catch (Throwable ignored) {}
        boolean blocked = !parentEnabled || !childEnabled || !f0Ready || animating || opticalZooming;
        long now = SystemClock.uptimeMillis();
        if (!blocked || down.generation != ui.offZoomTap.generation()
                || !ui.offZoomTap.inOffWindow(down.style, now)) return;
        OffZoomTapGate.Intent intent = ui.offZoomTap.capture(a, owner, originalToggle, originalChild,
                down.style, MODE, hit.ratio, down.selectedIndex, now, true);
        if (intent != null) {
            p.setObjectExtra(OFF_ZOOM_TOUCH_EXTRA, intent);
            log("off zoom tap queued ratio=" + hit.ratio + " parentEnabled=" + parentEnabled
                    + " childEnabled=" + childEnabled + " F0=" + f0Ready + " C=" + configReady
                    + " E=" + animating + " x=" + opticalZooming);
        }
    }

    private static ZoomHit zoomHitAt(Activity a, float rawX, float rawY) {
        if (a == null) return null;
        View view = a.findViewById(ZOOM_TOGGLE_ID);
        if (view == null || view.getClass() != zoomToggleClass || !(view instanceof ViewGroup)) return null;
        ViewGroup toggle = (ViewGroup)view;
        try {
            if (intField(toggle, zoomToggleClass.getDeclaredField("q")) != MODE
                    || !toggle.isAttachedToWindow() || !toggle.isShown()) return null;
        } catch (Throwable ignored) { return null; }
        ZoomHit found = null;
        int x = (int)rawX, y = (int)rawY;
        for (int i = 0; i < toggle.getChildCount(); i++) {
            View child = toggle.getChildAt(i);
            if (child == null || child.getClass() != zoomTextClass || child.getParent() != toggle
                    || !child.isAttachedToWindow() || !child.isShown()) continue;
            Rect bounds = new Rect();
            if (!child.getGlobalVisibleRect(bounds) || !bounds.contains(x, y)) continue;
            try {
                float ratio = ((Float)XposedHelpers.callMethod(child, "getZoomRatio")).floatValue();
                if (!Float.isFinite(ratio) || ratio <= 0.0f || found != null) return null;
                found = new ZoomHit(toggle, child, ratio);
            } catch (Throwable ignored) { return null; }
        }
        return found;
    }

    private static boolean pointInside(View view, float rawX, float rawY) {
        if (view == null || !view.isAttachedToWindow() || !view.isShown()) return false;
        Rect bounds = new Rect();
        return view.getGlobalVisibleRect(bounds) && bounds.contains((int)rawX, (int)rawY);
    }

    private static boolean distanceExceeded(Activity a, TouchCandidate down, float x, float y) {
        float dx = x - down.downX, dy = y - down.downY;
        float slop = ViewConfiguration.get(a).getScaledTouchSlop();
        return dx * dx + dy * dy > slop * slop;
    }

    private static boolean nativeZoomClickGateReady() {
        try {
            Object optional = XposedHelpers.callStaticMethod(zoomUiGateClass, "a");
            if (!(optional instanceof java.util.Optional) || !((java.util.Optional<?>)optional).isPresent()) return false;
            return (Boolean)XposedHelpers.callMethod(((java.util.Optional<?>)optional).get(), "F0");
        } catch (Throwable ignored) { return false; }
    }

    private static View zoomChildForRatio(ViewGroup toggle, float ratio) {
        if (toggle == null || toggle.getClass() != zoomToggleClass || !toggle.isAttachedToWindow()
                || !toggle.isShown()) return null;
        View found = null;
        for (int i = 0; i < toggle.getChildCount(); i++) {
            View child = toggle.getChildAt(i);
            if (child == null || child.getClass() != zoomTextClass || child.getParent() != toggle
                    || !child.isAttachedToWindow() || !child.isShown() || !child.isClickable()
                    || !child.hasOnClickListeners()) continue;
            Rect visible = new Rect();
            if (!child.getGlobalVisibleRect(visible) || visible.isEmpty()) continue;
            try {
                float current = ((Float)XposedHelpers.callMethod(child, "getZoomRatio")).floatValue();
                if (near(current, ratio)) {
                    if (found != null) return null;
                    found = child;
                }
            } catch (Throwable ignored) { return null; }
        }
        return found;
    }

    private static void pollOffZoomIntent(ZoomReplayPoll poll) {
        Activity a = poll.activity.get();
        if (a == null) { poll.gate.cancel(); return; }
        if (Looper.myLooper() != Looper.getMainLooper()) { MAIN.post(poll); return; }
        UiState ui = stateIfPresent(a);
        OffZoomTapGate.Intent intent = poll.intent;
        if (ui == null || ui.offZoomTap != poll.gate || !poll.gate.isPending(intent)) return;
        long now = SystemClock.uptimeMillis();
        int style = currentStyle(null);
        Setting selected = style < 1 ? null : ui.settings.get(style);
        if (style != intent.style || (selected != null && selected.enabled)) {
            poll.gate.cancel();
            log("off zoom tap cancelled reason=style or setting changed");
            return;
        }
        Object rawOwner = currentRawOwner(a);
        if (rawOwner != null) {
            try {
                if (!moduleInterfaceClass.isInstance(rawOwner) || moduleIndex(rawOwner) != MODE) {
                    poll.gate.cancel();
                    log("off zoom tap cancelled reason=module mode changed");
                    return;
                }
            } catch (Throwable error) {
                poll.gate.cancel();
                log("off zoom tap cancelled reason=module mode unavailable");
                return;
            }
        }
        Object owner = currentOwner(a);
        boolean ownerValid = validOwner(a, owner);
        boolean ready = ownerValid && moduleReady(owner);
        Object zoomManager = null;
        boolean zoomManagerValid = false;
        float currentZoom = Float.NaN;
        if (ready) {
            try {
                zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
                zoomManagerValid = zoomManager != null && zoomInterfaceClass.isInstance(zoomManager)
                        && XposedHelpers.getObjectField(zoomManager, "o") == owner
                        && XposedHelpers.callMethod(owner, "getZoomManager") == zoomManager;
                if (zoomManagerValid)
                    currentZoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue();
            } catch (Throwable ignored) { zoomManagerValid = false; }
        }
        View view = a.findViewById(ZOOM_TOGGLE_ID);
        ViewGroup toggle = view != null && view.getClass() == zoomToggleClass && view instanceof ViewGroup
                ? (ViewGroup)view : null;
        boolean modeValid = false, viewReady = false;
        View child = null;
        if (toggle != null) {
            try {
                modeValid = intField(toggle, zoomToggleClass.getDeclaredField("q")) == MODE;
                if (modeValid) child = zoomChildForRatio(toggle, intent.ratio);
                viewReady = child != null && toggle.isEnabled() && child.isEnabled()
                        && child.isClickable() && child.hasOnClickListeners();
                if (viewReady) {
                    viewReady = !(Boolean)XposedHelpers.callMethod(toggle, "E")
                            && !(Boolean)XposedHelpers.callMethod(toggle, "x")
                            && nativeZoomClickGateReady();
                }
            } catch (Throwable ignored) { viewReady = false; }
        }
        boolean atTarget = zoomManagerValid && near(currentZoom, intent.ratio);
        OffZoomTapGate.Decision decision = poll.gate.inspect(intent, a, owner, style,
                modeValid || toggle == null ? MODE : -1, now, ownerValid && zoomManagerValid,
                ready, zoomManagerValid && viewReady, atTarget);
        if (decision == OffZoomTapGate.Decision.DROP) {
            log("off zoom tap cancelled reason=expired or owner/mode changed ratio=" + intent.ratio);
            return;
        }
        if (decision != OffZoomTapGate.Decision.REPLAY) {
            poll.stableReadySamples = 0;
            MAIN.postDelayed(poll, OFF_ZOOM_RETRY_MS);
            return;
        }
        if (++poll.stableReadySamples < 2) {
            MAIN.postDelayed(poll, OFF_ZOOM_RETRY_MS);
            return;
        }
        try {
            Object rawAtReplay = currentRawOwner(a);
            if (currentStyle(null) != intent.style || rawAtReplay != owner
                    || rawAtReplay == null || moduleIndex(rawAtReplay) != MODE
                    || currentOwner(a) != owner || !validOwner(a, owner)
                    || !moduleReady(owner) || zoomManager != XposedHelpers.callMethod(owner, "getZoomManager")
                    || XposedHelpers.getObjectField(zoomManager, "o") != owner
                    || toggle != a.findViewById(ZOOM_TOGGLE_ID)
                    || toggle.getClass() != zoomToggleClass
                    || intField(toggle, zoomToggleClass.getDeclaredField("q")) != MODE
                    || child == null || child.getClass() != zoomTextClass || child.getParent() != toggle
                    || !toggle.isAttachedToWindow() || !toggle.isShown() || !toggle.isEnabled()
                    || !child.isAttachedToWindow() || !child.isShown() || !child.isEnabled()
                    || !child.isClickable() || !child.hasOnClickListeners()
                    || !child.getGlobalVisibleRect(new Rect())
                    || (Boolean)XposedHelpers.callMethod(toggle, "E")
                    || (Boolean)XposedHelpers.callMethod(toggle, "x")
                    || !nativeZoomClickGateReady()
                    || near(((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue(), intent.ratio)) {
                poll.stableReadySamples = 0;
                MAIN.postDelayed(poll, OFF_ZOOM_RETRY_MS);
                return;
            }
            if (!poll.gate.consume(intent, a, owner, intent.style, MODE, SystemClock.uptimeMillis())) return;
            boolean clicked = child.performClick();
            log("off zoom tap replayed native child ratio=" + intent.ratio + " performClick=" + clicked);
        } catch (Throwable error) {
            poll.gate.cancel();
            log("off zoom tap replay skipped " + errorText(error));
        }
    }

    private static void applyOff(Activity a, Object owner, int style, Dialog dialog) {
        if (a == null || owner == null || style < 1 || style > 3 || currentOwner(a) != owner
                || currentStyle(owner) != style) {
            log("apply-off rejected style=" + style + " reason=current mode owner changed");
            toast(a, "相机状态暂不可应用");
            return;
        }
        if (!moduleReady(owner)) {
            logModuleReadyFailure("apply-off", owner, style);
            toast(a, "相机状态暂不可应用");
            return;
        }
        UiState state = state(a);
        if (state == null) return;
        Setting old = state.settings.get(style);
        state.offZoomTap.beginOff(style, SystemClock.uptimeMillis());
        state.offZoomTouch = null;
        if (old == null) state.settings.remove(style);
        else state.settings.put(style, new Setting(false, old.direct, old.focal, old.start,
                old.end, old.role, old.aperture, old.zoomSupported, old.targetZoom));
        state.pending.remove(style);
        state.prepared.remove(style);
        clearApplied(state, style);
        try {
            refreshMode(a);
            log("setting disabled style=" + style);
        } catch (Throwable t) {
            toast(a, "虚化已关闭；相机切换失败，请重进徕卡一瞬");
            log("disable refresh failed " + errorText(t));
        }
        refreshButton(a, owner);
        if (dialog != null) dialog.dismiss();
    }

    private static void refreshMode(Activity a) throws Throwable {
        Object start = XposedHelpers.callStaticMethod(startControlClass, "create", Integer.valueOf(MODE));
        start = XposedHelpers.callMethod(start, "setNeedSwitch", Boolean.TRUE);
        start = XposedHelpers.callMethod(start, "setResetType", Integer.valueOf(4));
        start = XposedHelpers.callMethod(start, "setViewConfigType", Integer.valueOf(1));
        XposedHelpers.callMethod(a, "J7", start);
    }

    private static void failPending(Activity a, Object owner, int style, String reason) {
        UiState state = state(a);
        if (state == null) return;
        Pending pending = state.pending.get(style);
        if (pending != null && pending.owner.get() != owner) {
            state.pending.remove(style);
            state.prepared.remove(style);
            Applied old = state.applied.get(style);
            if (old != null && old.owner.get() != owner) clearApplied(state, style);
            toast(a, "当前镜头虚化请求未就绪，请关闭后重试");
        } else if (pending != null) {
            if (pending.oldSetting == null) state.settings.remove(style);
            else state.settings.put(style, pending.oldSetting);
            if (pending.oldPrepared == null) state.prepared.remove(style);
            else state.prepared.put(style, pending.oldPrepared);
            if (pending.oldApplied == null) state.applied.remove(style);
            else state.applied.put(style, pending.oldApplied);
            state.pending.remove(style);
            try {
                Object manager = objectField(owner, moduleCameraManagerField);
                Object zoom = XposedHelpers.callMethod(owner, "getZoomManager");
                if (manager != null && zoom != null && finitePositive(pending.oldZoom))
                    XposedHelpers.callMethod(zoom, "setZoomRatio", Float.valueOf(pending.oldZoom));
            } catch (Throwable ignored) {}
            if (a != null) {
                refreshButton(a, owner);
                toast(a, "原厂虚化路由未就绪，已恢复原设置");
            }
        } else {
            state.prepared.remove(style);
        }
        log("pending rollback style=" + style + " reason=" + reason);
    }

    private static void clearApplied(UiState state, int style) {
        Applied applied = state.applied.get(style);
        if (applied == null) return;
        Object configForLock = applied.config.get();
        if (configForLock != null) synchronized (configForLock) { clearAppliedLocked(state, style, applied); }
        else clearAppliedLocked(state, style, applied);
    }

    private static void clearAppliedLocked(UiState state, int style, Applied applied) {
        if (state.applied.get(style) != applied) return;
        try {
            Object config = applied.config.get();
            if (config != null && objectField(config, requestConfigBokehField) == applied.request) {
                if (applied.previousRequest != null) XposedHelpers.callMethod(config, "k", applied.previousRequest);
                else requestConfigBokehField.set(config, null);
            }
        } catch (Throwable ignored) {}
        try {
            Object requestState = applied.requestState.get();
            if (requestState != null) {
                synchronized (requestState) {
                    Map<Object, Object> map = requestMap(requestState);
                    Object current = map.get(streamKey);
                    if (current == applied.stream) {
                        if (applied.hadStream) map.put(streamKey, applied.previousStream);
                        else map.remove(streamKey);
                    }
                }
            }
        } catch (Throwable ignored) {}
        state.applied.remove(style, applied);
        Prepared prepared = state.prepared.get(style);
        if (prepared != null && prepared.request == applied.request) state.prepared.remove(style, prepared);
    }

    private static void postBind(final Activity a, final Object owner) {
        if (a == null || owner == null) return;
        MAIN.post(new Runnable() {
            @Override public void run() {
                try { bind(a, owner); } catch (Throwable ignored) {}
            }
        });
    }

    private static void postCleanupUi(final Activity a, final Object expectedOwner) {
        if (a == null || expectedOwner == null) return;
        MAIN.post(new Runnable() {
            @Override public void run() {
                if (currentModelOwnerIs(a, expectedOwner) && !isExactModule(expectedOwner))
                    cleanupUi(a, false);
            }
        });
    }

    private static void bind(Activity a, Object owner) {
        if (!validOwner(a, owner)) return;
        int style = currentStyle(owner);
        if (style < 1 || style > 3) return;
        UiState state = state(a);
        if (state == null) return;
        Object oldOwner = state.activeOwner == null ? null : state.activeOwner.get();
        int oldStyle = state.activeStyle;
        if (oldStyle != 0 && oldStyle != style) {
            state.offZoomTap.cancel();
            state.offZoomTouch = null;
        }
        if (oldStyle != 0 && oldStyle != style && state.inline != null) state.inline.close();
        if (oldOwner == owner && oldStyle != 0 && oldStyle != style && state.dialog != null) {
            try { state.dialog.dismiss(); } catch (Throwable ignored) {}
            state.dialog = null;
        }
        if (oldOwner != owner || (oldStyle != 0 && oldStyle != style)) {
            for (Integer key : new ArrayList<>(state.pending.keySet())) {
                Pending pending = state.pending.get(key);
                Object pendingOwner = pending == null ? null : pending.owner.get();
                if (pendingOwner != owner && (oldOwner == null || pendingOwner == oldOwner)) state.pending.remove(key);
            }
            for (Integer key : new ArrayList<>(state.prepared.keySet())) {
                Prepared prepared = state.prepared.get(key);
                if (prepared != null && (prepared.owner.get() != owner || key.intValue() != style))
                    state.prepared.remove(key);
            }
            for (Integer key : new ArrayList<>(state.applied.keySet())) {
                Applied applied = state.applied.get(key);
                boolean oldOwnerRecord = applied != null && applied.owner.get() != owner;
                boolean oldStyleRecord = key.intValue() != style;
                if (oldOwnerRecord || oldStyleRecord) clearApplied(state, key.intValue());
            }
        }
        state.activeOwner = new java.lang.ref.WeakReference<Object>(owner);
        state.activeStyle = style;
        FrameLayout content = a.findViewById(android.R.id.content);
        if (content == null) return;
        View button = state.button == null ? null : state.button.get();
        if (button != null && button.getParent() == content && BUTTON_TAG.equals(button.getTag())) {
            button.setOnClickListener(legendClickListener(a));
            refreshButton(a, owner);
            return;
        }
        if (button != null && button.getParent() instanceof ViewGroup)
            ((ViewGroup)button.getParent()).removeView(button);
        View b = LegendBokehInline.makeButton(a);
        b.setElevation(dp(a, 4)); b.setTag(BUTTON_TAG);
        b.setOnClickListener(legendClickListener(a));
        content.addView(b, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, BUTTON_DP)));
        LegendBokehInline.placeButton(a, b);
        state.button = new java.lang.ref.WeakReference<View>(b);
        final java.lang.ref.WeakReference<Activity> weak = new java.lang.ref.WeakReference<>(a);
        LegendBokehUiAssets.prepare(a, moduleArchive, () -> {
            Activity activity = weak.get(); Object current = currentOwner(activity);
            if (current != null) refreshButton(activity, current);
        });
        refreshButton(a, owner);
    }

    private static int safeRight(Activity a) {
        try {
            WindowInsets insets = a.getWindow().getDecorView().getRootWindowInsets();
            return insets == null ? 0 : insets.getSystemWindowInsetRight();
        } catch (Throwable ignored) { return 0; }
    }

    private static boolean validManager(Object manager) {
        return manager != null && (manager.getClass() == managerClass || manager.getClass() == legendManagerClass);
    }

    private static void refreshButton(Activity a, Object owner) {
        UiState s = state(a);
        if (s == null || s.button == null) return;
        View view = s.button.get();
        if (!(view instanceof LinearLayout)) return;
        int style = currentStyle(owner);
        Setting setting = s.settings.get(style);
        boolean on = setting != null && setting.enabled;
        LegendBokehInline.buttonState(view, LegendBokehUiAssets.ready(), on, setting == null ? 0f : setting.focal);
        LegendBokehInline.placeButton(a, view);
        if (s.inline != null) {
            int index = 0;
            if (setting != null) for (int i = 0; i < s.inline.options.size(); i++)
                if (Float.floatToIntBits(s.inline.options.get(i).focal) == Float.floatToIntBits(setting.focal)) index = i;
            float aperture = setting == null ? s.inline.options.get(index).defaultAperture : setting.aperture;
            s.inline.sync(on, index, aperture);
        }
    }

    private static View.OnClickListener legendClickListener(Activity activity) {
        final java.lang.ref.WeakReference<Activity> weakActivity = new java.lang.ref.WeakReference<Activity>(activity);
        return new View.OnClickListener() {
            @Override public void onClick(View v) {
                Activity a = weakActivity.get();
                Object owner = currentOwner(a);
                if (owner != null) showDialog(a, owner);
            }
        };
    }

    private static void showDialog(final Activity a, final Object owner) {
        try {
        UiState openState = state(a);
        if (openState != null && openState.inline != null) { openState.inline.close(); return; }

        if (!validOwner(a, owner)) {
            log("dialog rejected reason=current mode owner changed");
            toast(a, "相机状态暂不可应用");
            return;
        }
        if (!moduleReady(owner)) {
            logModuleReadyFailure("dialog", owner, currentStyle(owner));
            toast(a, "相机状态暂不可应用");
            return;
        }
        int style = currentStyle(owner);
        if (style == 3 && !m10rSupported) { toast(a, "M10R 当前设备门禁未开放"); return; }
        UiState state = state(a);
        if (state == null) return;
        Object manager = null, cap = null;
        try {
            manager = objectField(owner, moduleCameraManagerField);
            if (manager != null) cap = XposedHelpers.callMethod(manager, "c");
        } catch (Throwable ignored) {}
        if (manager == null || cap == null) {
            Setting old = state.settings.get(style);
            if (old != null && old.enabled) showOffOnlyDialog(a, owner, style);
            else toast(a, "当前镜头没有可用的原厂虚化能力");
            return;
        }
        List<Option> options;
        float currentZoom;
        Object zoomManager = XposedHelpers.callMethod(owner, "getZoomManager");
        boolean canSet = zoomManager != null && zoomInterfaceClass.isInstance(zoomManager);
        try { currentZoom = ((Float)XposedHelpers.callMethod(zoomManager, "L")).floatValue(); }
        catch (Throwable t) { currentZoom = Float.NaN; canSet = false; }
        try { options = readOptions(cap, style); }
        catch (Throwable t) { options = Collections.emptyList(); }
        ArrayList<Option> visible = new ArrayList<>();
        for (Option o : options) {
            if (canSet || near(currentZoom, o.start)) visible.add(o);
        }
        if (visible.isEmpty()) {
            Setting old = state.settings.get(style);
            if (old != null && old.enabled) { showOffOnlyDialog(a, owner, style); return; }
            toast(a, "当前镜头没有可用的原厂虚化能力");
            return;
        }
        Setting current = state.settings.get(style);
        Option selected = current == null ? null : findOption(visible, current);
        if (selected == null) selected = visible.get(0);
        final Option initialSelection = selected;
        boolean enabled = current != null && current.enabled;
        float aperture = current != null && Float.floatToIntBits(current.focal) == Float.floatToIntBits(initialSelection.focal)
                && contains(initialSelection.apertures, current.aperture) ? current.aperture : initialSelection.defaultAperture;
        LegendBokehResources.Icons icons = LegendBokehUiAssets.ready();
        if (icons == null) { toast(a, "虚化界面正在准备，请稍后重试"); return; }
        ArrayList<LegendBokehInline.Option> inlineOptions = new ArrayList<>();
        for (Option option : visible) inlineOptions.add(new LegendBokehInline.Option(
                LegendBokehCaps.focalLabel(option.focal), option.focal, option.apertures, option.defaultAperture));
        final LegendBokehInline.Panel[] holder = new LegendBokehInline.Panel[1];
        View button = state.button == null ? null : state.button.get();
        if (button == null) return;
        holder[0] = LegendBokehInline.show(a, icons, inlineOptions, visible.indexOf(initialSelection), enabled,
                aperture, button, (index, requested, value) -> {
                    Object live = currentOwner(a);
                    if (live != null && currentStyle(live) == style && index >= 0 && index < visible.size())
                        apply(a, live, style, null, requested, visible.get(index), value);
                }, () -> {
                    UiState s = state(a); if (s != null && s.inline == holder[0]) s.inline = null;
                });
        state.inline = holder[0];
        } catch (Throwable t) {
            toast(a, "读取当前镜头虚化能力失败");
            log("dialog rejected " + errorText(t));
            XposedBridge.log(t);
        }
    }

    private static void showOffOnlyDialog(final Activity a, final Object owner, final int style) {
        final Dialog dialog = new Dialog(a);
        LinearLayout panel = new LinearLayout(a); panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(a, 18), dp(a, 16), dp(a, 18), dp(a, 16));
        panel.setBackground(round(0xff151515, dp(a, 18)));
        panel.addView(label(a, "虚化", 20, WHITE), matchWrap());
        panel.addView(label(a, "当前镜头没有可用的原厂虚化能力", 14, 0xffdddddd), matchWrap());
        LinearLayout actions = row(a);
        TextView cancel = chip(a, "取消", false), off = chip(a, "关闭虚化", true);
        actions.addView(cancel, weight()); actions.addView(off, weight()); panel.addView(actions, matchWrap());
        cancel.setOnClickListener(v -> dialog.dismiss());
        off.setOnClickListener(v -> applyOff(a, owner, style, dialog));
        dialog.setContentView(panel);
        Window window = dialog.getWindow();
        if (window != null) { window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT)); window.setDimAmount(0.45f); }
        UiState state = state(a);
        if (state != null) state.dialog = dialog;
        dialog.setOnDismissListener(d -> { UiState s = state(a); if (s != null && s.dialog == dialog) s.dialog = null; });
        dialog.show();
    }

    private static void cleanupUi(Activity a, boolean rollbackPending) {
        UiState s = state(a);
        if (s == null) return;
        s.offZoomTap.cancel();
        s.offZoomTouch = null;
        if (rollbackPending) {
            for (Integer style : new ArrayList<>(s.pending.keySet())) {
                Object owner = s.pending.get(style).owner.get();
                failPending(a, owner, style.intValue(), "activity paused before request preparation");
            }
        }
        if (s.inline != null) try { s.inline.close(); } catch (Throwable ignored) {}
        s.inline = null;
        if (s.dialog != null) try { s.dialog.dismiss(); } catch (Throwable ignored) {}
        s.dialog = null;
        View button = s.button == null ? null : s.button.get();
        if (button != null && BUTTON_TAG.equals(button.getTag()) && button.getParent() instanceof ViewGroup)
            ((ViewGroup)button.getParent()).removeView(button);
        s.button = null;
    }

    private static boolean validOwner(Activity a, Object owner) {
        if (a == null || a.getClass() != cameraClass || a.getClass().getClassLoader() != cameraLoader
                || a.isFinishing() || a.isDestroyed() || !isExactModule(owner)) return false;
        try { return moduleActivity(owner) == a && currentOwner(a) == owner && moduleIndex(owner) == MODE; }
        catch (Throwable ignored) { return false; }
    }

    private static boolean moduleReady(Object owner) {
        try { return (Boolean)XposedHelpers.callMethod(owner, "isCreated")
                    && !(Boolean)XposedHelpers.callMethod(owner, "isDeparted")
                    && !(Boolean)XposedHelpers.callMethod(owner, "isBlockSnap"); }
        catch (Throwable ignored) { return false; }
    }

    private static void logModuleReadyFailure(String operation, Object owner, int style) {
        log(operation + " rejected style=" + style + " moduleReady=false created="
                + stateFlag(owner, "isCreated") + " departed=" + stateFlag(owner, "isDeparted")
                + " blocked=" + stateFlag(owner, "isBlockSnap"));
    }

    private static String stateFlag(Object owner, String method) {
        try { return String.valueOf(XposedHelpers.callMethod(owner, method)); }
        catch (Throwable t) { return "unavailable(" + errorText(t) + ")"; }
    }

    private static boolean moduleAlive(Object owner) {
        try { return isExactModule(owner) && moduleIndex(owner) == MODE
                    && (Boolean)XposedHelpers.callMethod(owner, "isCreated")
                    && !(Boolean)XposedHelpers.callMethod(owner, "isDeparted"); }
        catch (Throwable ignored) { return false; }
    }

    private static boolean isCap(Object cap) {
        return cap != null && capabilitiesClass != null && cap.getClass() == capabilitiesClass
                && cap.getClass().getClassLoader() == cameraLoader;
    }

    private static Object currentRawOwner(Activity a) {
        if (a == null || a.getClass() != cameraClass || a.getClass().getClassLoader() != cameraLoader) return null;
        try { return XposedHelpers.getObjectField(XposedHelpers.callMethod(a, "Lq"), "o"); }
        catch (Throwable ignored) { return null; }
    }

    private static Object currentOwner(Activity a) {
        if (a == null || a.getClass() != cameraClass || a.getClass().getClassLoader() != cameraLoader) return null;
        try {
            Object model = XposedHelpers.callMethod(a, "Lq");
            Object owner = XposedHelpers.getObjectField(model, "o");
            return isExactModule(owner) && moduleActivity(owner) == a && moduleIndex(owner) == MODE ? owner : null;
        } catch (Throwable ignored) { return null; }
    }

    private static boolean currentModelOwnerIs(Activity a, Object expected) {
        if (a == null || expected == null || a.getClass() != cameraClass
                || a.getClass().getClassLoader() != cameraLoader) return false;
        try {
            Object model = XposedHelpers.callMethod(a, "Lq");
            return XposedHelpers.getObjectField(model, "o") == expected;
        } catch (Throwable ignored) { return false; }
    }

    private static Activity moduleActivity(Object owner) {
        try { Object a = XposedHelpers.callMethod(owner, "getActivity"); return a instanceof Activity ? (Activity)a : null; }
        catch (Throwable ignored) { return null; }
    }

    private static boolean isExactModule(Object owner) {
        return ExactModuleContract.matches(owner, moduleClass, moduleInterfaceClass, cameraLoader, MODULE_NAME);
    }

    private static int moduleIndex(Object owner) {
        return owner == null ? -1 : ((Integer)XposedHelpers.callMethod(owner, "getModuleIndex")).intValue();
    }

    private static int currentStyle(Object owner) {
        try {
            Object repository = XposedHelpers.callStaticMethod(repositoryClass, "a");
            Object component = XposedHelpers.callMethod(repository, "x", componentClass);
            String label = (String)XposedHelpers.callMethod(component, "getComponentValue", Integer.valueOf(MODE));
            int style = LegendBokehRoutePolicy.style(label);
            return style == 3 && !m10rSupported ? 0 : style;
        } catch (Throwable ignored) { return 0; }
    }

    private static UiState stateIfPresent(Activity a) {
        if (a == null) return null;
        synchronized (UI) { return UI.get(a); }
    }

    private static UiState state(Activity a) {
        if (a == null) return null;
        synchronized (UI) {
            UiState s = UI.get(a);
            if (s == null) { s = new UiState(); UI.put(a, s); }
            return s;
        }
    }

    private static Map<Object, Object> requestMap(Object requestState) throws Exception {
        Object map = requestMapField.get(requestState);
        if (!(map instanceof Map)) throw new IllegalStateException("OEM capture request map unavailable");
        @SuppressWarnings("unchecked") Map<Object, Object> typed = (Map<Object, Object>)map;
        return typed;
    }

    private static int intField(Object target, Field field) throws Exception { return field.getInt(target); }
    private static float floatField(Object target, Field field) throws Exception { return field.getFloat(target); }
    private static boolean boolField(Object target, Field field) throws Exception { return field.getBoolean(target); }
    private static Object objectField(Object target, Field field) throws Exception { return field.get(target); }
    private static void setField(Object target, String name, Object value) throws Exception {
        Field f = target.getClass().getDeclaredField(name); f.setAccessible(true); f.set(target, value);
    }

    private static boolean portraitHasDefaultRole(Object info) {
        try {
            Object list = portraitEntriesField.get(info);
            if (!(list instanceof List)) return false;
            for (Object entry : (List<?>)list) {
                int role = intField(entry, portraitEntryDefaultRoleField);
                Object roles = portraitEntryRolesField.get(entry);
                if (roles instanceof List && ((List<?>)roles).contains(Integer.valueOf(role))) return true;
            }
        } catch (Throwable ignored) {}
        return false;
    }

    private static boolean sameBytes(byte[] a, byte[] b) {
        if (a == null || b == null || a.length != b.length) return false;
        for (int i = 0; i < a.length; i++) if (a[i] != b[i]) return false;
        return true;
    }
    private static boolean contains(float[] values, float value) {
        if (values == null) return false;
        for (float v : values) if (Float.floatToIntBits(v) == Float.floatToIntBits(value)) return true;
        return false;
    }
    private static boolean contains(List<Float> values, float value) {
        if (values == null) return false;
        for (Float v : values) if (v != null && Float.floatToIntBits(v.floatValue()) == Float.floatToIntBits(value)) return true;
        return false;
    }
    private static int indexOf(float[] values, float value) {
        if (values != null) for (int i = 0; i < values.length; i++) if (Float.floatToIntBits(values[i]) == Float.floatToIntBits(value)) return i;
        return 0;
    }
    private static boolean finitePositive(float value) { return !Float.isNaN(value) && !Float.isInfinite(value) && value > 0.0f; }
    private static boolean inRange(float value, float start, float end) { return finitePositive(value) && finitePositive(start) && finitePositive(end) && value >= start && value <= end; }
    private static boolean near(float a, float b) { return Float.isFinite(a) && Float.isFinite(b) && Math.abs(a - b) <= 0.0001f; }

    private static void log(String message) {
        if (logCount++ < MAX_LOGS) {
            XposedBridge.log("LegendBokehControl: " + message);
            android.util.Log.i("LeicaFlavor", "BOKEH_CONTROL " + message);
        }
    }
    private static String errorText(Throwable t) {
        if (t == null) return "unknown";
        String message = t.getMessage();
        return t.getClass().getSimpleName() + (message == null || message.length() == 0 ? "" : ": " + message);
    }
    private static void toast(final Activity a, final String text) {
        if (a == null) return;
        MAIN.post(new Runnable() { @Override public void run() { try { Toast.makeText(a, text, Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {} } });
    }
    private static GradientDrawable round(int color, float radius) {
        GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(radius); return d;
    }
    private static int dp(Context c, int value) { return Math.round(value * c.getResources().getDisplayMetrics().density); }
    private static LinearLayout row(Context c) { LinearLayout l = new LinearLayout(c); l.setOrientation(LinearLayout.HORIZONTAL); l.setGravity(Gravity.CENTER_VERTICAL); return l; }
    private static TextView label(Context c, String text, int size, int color) {
        TextView v = new TextView(c); v.setText(text); v.setTextSize(size); v.setTextColor(color); v.setPadding(0, dp(c, 7), 0, dp(c, 7)); return v;
    }
    private static TextView chip(Context c, String text, boolean selected) {
        TextView v = new TextView(c); v.setText(text); v.setTextColor(WHITE); v.setTextSize(14); v.setGravity(Gravity.CENTER);
        v.setPadding(dp(c, 14), dp(c, 9), dp(c, 14), dp(c, 9)); v.setBackground(round(selected ? RED : BLACK, dp(c, 16))); return v;
    }
    private static LinearLayout.LayoutParams matchWrap() { return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT); }
    private static LinearLayout.LayoutParams weight() { return new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f); }
    private static String apertureText(float aperture) { return "f/" + new BigDecimal(Float.toString(aperture)).stripTrailingZeros().toPlainString(); }

    private static final class RawCaps {
        static final int UNKNOWN = -1, ABSENT = 0, PRESENT = 1;
        final int state; final byte[] bytes;
        RawCaps(int state, byte[] bytes) { this.state = state; this.bytes = bytes; }
    }

    private static final class Option {
        final boolean direct; final float focal, start, end; final int role;
        final float[] apertures; final float defaultAperture; final boolean zoomSupported;
        Option(boolean direct, float focal, float start, float end, int role, float[] apertures,
                float defaultAperture, boolean zoomSupported) {
            this.direct = direct; this.focal = focal; this.start = start; this.end = end; this.role = role;
            this.apertures = apertures.clone(); this.defaultAperture = defaultAperture; this.zoomSupported = zoomSupported;
        }
    }

    private static final class ZoomHit {
        final ViewGroup toggle; final View child; final float ratio;
        ZoomHit(ViewGroup toggle, View child, float ratio) {
            this.toggle = toggle; this.child = child; this.ratio = ratio;
        }
    }

    private static final class TouchCandidate {
        final long generation, downAt; final int style, pointerId, selectedIndex;
        final float downX, downY, ratio;
        final java.lang.ref.WeakReference<ViewGroup> toggle;
        final java.lang.ref.WeakReference<View> child;
        TouchCandidate(long generation, int style, int pointerId, float downX, float downY, long downAt,
                float ratio, int selectedIndex, ViewGroup toggle, View child) {
            this.generation = generation; this.style = style; this.pointerId = pointerId;
            this.downX = downX; this.downY = downY; this.downAt = downAt; this.ratio = ratio;
            this.selectedIndex = selectedIndex;
            this.toggle = new java.lang.ref.WeakReference<ViewGroup>(toggle);
            this.child = new java.lang.ref.WeakReference<View>(child);
        }
    }

    private static final class ZoomReplayPoll implements Runnable {
        final java.lang.ref.WeakReference<Activity> activity;
        final OffZoomTapGate gate; final OffZoomTapGate.Intent intent;
        int stableReadySamples;
        ZoomReplayPoll(java.lang.ref.WeakReference<Activity> activity, OffZoomTapGate gate,
                OffZoomTapGate.Intent intent) {
            this.activity = activity; this.gate = gate; this.intent = intent;
        }
        @Override public void run() {
            try { pollOffZoomIntent(this); }
            catch (Throwable error) { gate.cancel(); log("off zoom replay poll cancelled " + errorText(error)); }
        }
    }

    private static final class Setting {
        final boolean enabled, direct; final float focal, start, end, aperture, targetZoom;
        final int role; final boolean zoomSupported;
        Setting(boolean enabled, boolean direct, float focal, float start, float end, int role,
                float aperture, boolean zoomSupported) { this(enabled, direct, focal, start, end, role, aperture, zoomSupported, Float.NaN); }
        Setting(boolean enabled, boolean direct, float focal, float start, float end, int role,
                float aperture, boolean zoomSupported, float targetZoom) {
            this.enabled = enabled; this.direct = direct; this.focal = focal; this.start = start; this.end = end;
            this.role = role; this.aperture = aperture; this.zoomSupported = zoomSupported; this.targetZoom = targetZoom;
        }
    }

    private static final class UiState {
        final Map<Integer, Setting> settings = new ConcurrentHashMap<>();
        final Map<Integer, Prepared> prepared = new ConcurrentHashMap<>();
        final Map<Integer, Applied> applied = new ConcurrentHashMap<>();
        final Map<Integer, Pending> pending = new ConcurrentHashMap<>();
        java.lang.ref.WeakReference<Object> activeOwner;
        int activeStyle;
        long lastNativeZoomNoticeMs;
        final OffZoomTapGate offZoomTap = new OffZoomTapGate();
        TouchCandidate offZoomTouch;
        java.lang.ref.WeakReference<View> button;
        Dialog dialog;
        LegendBokehInline.Panel inline;
    }

    private static final class Prepared {
        final java.lang.ref.WeakReference<Object> owner, config, cap;
        final Setting setting; final int style, route, cameraId, role;
        final float zoom, aperture; final boolean direct;
        final java.lang.ref.WeakReference<Object> requestState;
        final Object request; final byte[] stream;
        Prepared(Object owner, Setting setting, Object config, Object cap, int style, int route,
                int cameraId, float zoom, boolean direct, int role, float aperture, Applied applied) {
            this.owner = new java.lang.ref.WeakReference<Object>(owner); this.setting = setting;
            this.config = new java.lang.ref.WeakReference<Object>(config); this.cap = new java.lang.ref.WeakReference<Object>(cap);
            this.style = style; this.route = route; this.cameraId = cameraId; this.zoom = zoom;
            this.direct = direct; this.role = role; this.aperture = aperture;
            this.requestState = new java.lang.ref.WeakReference<Object>(applied.requestState.get());
            this.request = applied.request; this.stream = applied.stream;
        }
    }

    private static final class Applied {
        final java.lang.ref.WeakReference<Object> owner, config, requestState;
        final Object request, previousRequest, previousStream;
        final byte[] stream; final boolean hadStream;
        Applied(Object owner, Object config, Object requestState, Object request, Object previousRequest,
                byte[] stream, boolean hadStream, Object previousStream) {
            this.owner = new java.lang.ref.WeakReference<Object>(owner); this.config = new java.lang.ref.WeakReference<Object>(config);
            this.requestState = new java.lang.ref.WeakReference<Object>(requestState); this.request = request;
            this.previousRequest = previousRequest; this.stream = stream; this.hadStream = hadStream;
            this.previousStream = previousStream;
        }
    }

    private static final class Pending {
        final java.lang.ref.WeakReference<Object> owner;
        final Setting oldSetting, next; final float oldZoom; final Prepared oldPrepared; final Applied oldApplied;
        Pending(Object owner, Setting oldSetting, float oldZoom, Setting next, Prepared oldPrepared, Applied oldApplied) {
            this.owner = new java.lang.ref.WeakReference<Object>(owner); this.oldSetting = oldSetting;
            this.oldZoom = oldZoom; this.next = next; this.oldPrepared = oldPrepared; this.oldApplied = oldApplied;
        }
    }
}
