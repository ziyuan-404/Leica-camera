package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.Intent;
import android.content.res.Resources;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CaptureRequest;
import android.os.Build;
import android.os.Bundle;
import android.util.SparseArray;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.lang.ref.WeakReference;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import de.robv.android.xposed.*;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/** App adaptation only; original algorithms and request mode values stay in the provider. */
public final class LeicaFlavor implements IXposedHookLoadPackage {
    static final String PACKAGE = "com.android.camera";
    static final String NEZHA_CAMERA_SHA = "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0";
    static final String ULTRA_670005000_SHA = "0a107a3467f42428958b90b90dba792961b03e760d883c6b1ce28b7c6a527dc2";
    static final String EDITOR_210994314_SHA = "2d69d3d7c736d4fa7425ec6802d7c198148d257e286360c7a7a5839668c8a86e";
    static final String APK_SHA = "d378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7";
    static final String NEZHA_STOCK_CAMERA_SHA = "4637b77d5b365260f8089318179206d42d0ba842fb08109f203f1ea9d3908f63";
    static final String NEZHA_STOCK_EDITOR_SHA = "ea1cd5c1dd7a8fcbefe8512c1cc4bf8d214ce8ae8900798e5c3ebf1c7488e34c";
    static final String NEZHA_STOCK_FEATURE = "뾓뾟뾝뿞뾝뾙뿞뾔뾕뾆뾙뾓뾕뿞뾾뾕뾊뾘뾑";
    static final String HONGKONG = "쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠";
    static final String COMMON = "ꐵꐹꐻꑸꐻꐿꑸꐲꐳꐠꐿꐵꐳꑸꐵꐹꐻꐻꐹꐸꑸꐕꐹꐻꐻꐹꐸ";
    static final String LEGEND = "com.xiaomi.sessionparams.legendMode";
    static final int LEGEND_TAG = (int)2177564695L;
    static volatile String moduleArchivePath;
    static Object cameraFeature;
    static final Set<String> lensReports=ConcurrentHashMap.newKeySet();
    static final Set<String> watermarkIdentityReports=ConcurrentHashMap.newKeySet();
    static int pixel167DiagnosticCount;
    static int nativeLogoLogCount;
    static int nativeLogoErrorLogCount;
    static boolean nativeLogoIdentityLogged;
    static boolean watermarkMenuVisibilityLogged;
    static final int NATIVE_LOGO_LOG_LIMIT=24;
    static final int NATIVE_LOGO_MAX_BYTES=512*1024;
    static final String PIXEL_167_TOP_KEY="pref_top_editor_key_167_0";
    static final String PIXEL_167_TOP_SOURCE_KEY=PIXEL_167_TOP_KEY+"_source";
    static final String PIXEL_167_TOP_SCHEMA_VALUE="slot3:216->209:v1";
    static final int PIXEL_167_TOP_MAX_ITEMS=64;
    static final ThreadLocal<Deque<Object>> styleScopes = ThreadLocal.withInitial(ArrayDeque::new);
    static final ThreadLocal<Deque<Object>> watermarkFilterScopes = new ThreadLocal<>();
    static void setModuleArchivePath(String path) {
        if (path == null || path.isEmpty()) return;
        File archive = new File(path);
        if (archive.isAbsolute()) moduleArchivePath = archive.getAbsolutePath();
    }
    static void log(String value) { android.util.Log.i("LeicaFlavor", value); }
    static boolean originalEligible(int mode, int facing, int variant) {
        return mode == 167 && facing == 0 && variant == 0;
    }
    static boolean supportedLegendValue(String value) {
        return "M3".equals(value) || "M9".equals(value);
    }
    static Object[] snapshot(List<?> items, int selected, List<String> values) {
        if (selected < 0 || selected >= values.size() || items.size() != values.size())
            throw new IllegalArgumentException("Invalid Legend index");
        String selectedValue = values.get(selected);
        String wanted = supportedLegendValue(selectedValue) ? selectedValue : "M9";
        List<Object> result = new ArrayList<>(); int index = -1;
        for (int i = 0; i < items.size(); i++) if (supportedLegendValue(values.get(i))) {
            if (values.get(i).equals(wanted)) index = result.size();
            result.add(items.get(i));
        }
        if (result.size() != 2 || index < 0)
            throw new IllegalArgumentException("Unexpected Legend rows: " + values);
        return new Object[]{result, index};
    }
    static int[] appendTag(int[] values) {
        for (int value : values) if (value == LEGEND_TAG) return values;
        if (values.length > 4096) throw new IllegalArgumentException("Session key bound");
        int[] copy = Arrays.copyOf(values, values.length + 1);
        copy[values.length] = LEGEND_TAG; Arrays.sort(copy); return copy;
    }
    static String sha256(String path) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[65536];
        try (FileInputStream in = new FileInputStream(path)) { int n; while ((n = in.read(b)) != -1) digest.update(b, 0, n); }
        StringBuilder out = new StringBuilder(); for (byte v : digest.digest()) out.append(String.format(Locale.ROOT, "%02x", v & 255));
        return out.toString();
    }
    static void installGalleryMomentEntry(XC_LoadPackage.LoadPackageParam lp) throws Throwable {
        // Exact installed official editor; retain account, upload and algorithm code.
        android.util.Log.i("LeicaGalleryEntry","editor_load_seen");
        String editorSha = sha256(lp.appInfo.sourceDir);
        if (EDITOR_210994314_SHA.equals(editorSha)) {
            EditorLeicaIdentity.installCurrent(lp.classLoader);
            EditorLeicaWatermarks.install(lp.classLoader);
            GalleryMomentEntry.install(lp.classLoader, true);
            M9NeutralPostprocess.install(lp, editorSha);
            if (lp.packageName.equals(lp.processName)) {
                M10REnhancementColor.installCurrent(lp.classLoader);
                try { M10REditorLabel.installCurrent(lp.classLoader); }
                catch (ReflectiveOperationException | RuntimeException error) { log("M10R_EDITOR_LABEL_HOOK_FAILED " + error); }
                try { PortraitCompatibility.installEditor(lp.classLoader, true); }
                catch (Throwable error) { log("REFOCUS_COMPAT_FAILED " + error); }
            }
            GalleryMomentEntry.installEnhancementHooks(lp.classLoader, true);
            log("GALLERY_ENTRY_READY version=210994314");
            return;
        }
        if ("nezha".equals(PhysicalIdentity.actual(Build.DEVICE)) && NEZHA_STOCK_EDITOR_SHA.equals(editorSha)) {
            log("GALLERY_ENTRY_STOCK_NATIVE sha=" + editorSha);
            try { GalleryMomentEntry.install(lp.classLoader); }
            catch(Throwable e){android.util.Log.i("LeicaGalleryEntry","provider_hook_failed="+e.getClass().getSimpleName());}
            return;
        }
        if (!"92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07".equals(editorSha)) {
            android.util.Log.i("LeicaGalleryEntry","identity_rejected"); log("GALLERY_ENTRY_REJECTED editor identity"); return;
        }
        M9NeutralPostprocess.install(lp);
        EditorLeicaIdentity.install(lp.classLoader);
        if ("com.miui.mediaeditor".equals(lp.processName)) {
            try { M10REditorLabel.install(lp.classLoader); }
            catch (ReflectiveOperationException | RuntimeException error) { log("M10R_EDITOR_LABEL_HOOK_FAILED " + error); }
            try { PortraitCompatibility.installEditor(lp.classLoader); }
            catch (Throwable error) { log("REFOCUS_COMPAT_FAILED " + error); }
        }
        GalleryMomentEntry.installEnhancementHooks(lp.classLoader);
        try { GalleryMomentEntry.install(lp.classLoader); }
        catch(Throwable e){android.util.Log.i("LeicaGalleryEntry","provider_hook_failed="+e.getClass().getSimpleName());}
    }

    @Override public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lp) throws Throwable {
        if ("com.miui.mediaeditor".equals(lp.packageName)) {
            if (ByronStockCamera.isDevice()) return;
            installGalleryMomentEntry(lp); return;
        }
        if (!PACKAGE.equals(lp.packageName) || !PACKAGE.equals(lp.processName)) return;
        String actualSha=sha256(lp.appInfo.sourceDir);
        if (ByronStockCamera.install(actualSha, lp.classLoader)) return;
        if (ULTRA_670005000_SHA.equals(actualSha)) {
            UltraCameraCompatibility.install(lp.classLoader);
            return;
        }
        if ("nezha".equals(PhysicalIdentity.actual(Build.DEVICE)) && NEZHA_STOCK_CAMERA_SHA.equals(actualSha)) {
            XposedHelpers.findAndHookMethod(NEZHA_STOCK_FEATURE,lp.classLoader,"h5",XC_MethodReplacement.returnConstant(true));
            log("STOCK_NATIVE capability enabled; feature=" + NEZHA_STOCK_FEATURE + "; method=h5");
            return;
        }
        boolean nezha=NEZHA_CAMERA_SHA.equals(actualSha);
        // The root installer checks the camera ABI before installing this APK.
        // App SELinux cannot read private vendor libraries during bindApplication.
        if (!(APK_SHA.equals(actualSha)||nezha)) {
            log("REJECTED target identity"); return;
        }
        ClassLoader loader = lp.classLoader;
        if (nezha) {
            String physicalDevice=PhysicalIdentity.actual(Build.DEVICE);
            String physicalModel=Build.MODEL;
            String physicalMarket=(String)XposedHelpers.callStaticMethod(XposedHelpers.findClass("android.os.SystemProperties",null),"get","ro.product.marketname",physicalModel);
            installNezhaIdentity();
            DisplayIdentity.install(loader,physicalMarket,physicalModel);
            physicalMarket=DisplayIdentity.market();
            physicalModel=DisplayIdentity.model();
            installNezhaWatermarks(loader,physicalMarket,physicalModel,lp.appInfo.sourceDir,actualSha,lp.packageName,lp.processName);
            CameraStartup.install(loader);
            RearMenu.installWhenReady(loader);
            installMomentReadiness(loader);
            installColorDiagnostics(loader);
            installNezhaUpdatePolicy(loader);
            if ("pudding".equals(physicalDevice)) installNezhaStandaloneLens(loader,physicalDevice);
            installNezhaLensScale(loader,physicalDevice);
            installPuddingProVideoZoom(loader,physicalDevice);
            installNezhaSessionRepair(loader);
            installPixel167Diagnostics(loader);
            installPixel167StartupMigration(loader,physicalDevice);
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.masterlive.MasterLiveModuleEntry",loader,"support",XC_MethodReplacement.returnConstant(false));
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.ai.AiModuleEntry",loader,"support",XC_MethodReplacement.returnConstant(false));
            XposedHelpers.findAndHookMethod("com.android.camera.module.loader.base.StartControl",loader,"create",int.class,new XC_MethodHook(){
                @Override protected void beforeHookedMethod(MethodHookParam p){p.args[0]=deliverableMode((Integer)p.args[0]);log("MODE_REQUEST="+p.args[0]);}
            });
            XposedHelpers.findAndHookMethod("com.android.camera.Camera",loader,"onNewIntent",Intent.class,new XC_MethodHook(){
                @Override protected void afterHookedMethod(MethodHookParam p){log("NEW_INTENT moment="+((Intent)p.args[0]).getBooleanExtra("leica_original_moment",false));}
            });
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.legendary.LegendaryEnter",loader,"support",XC_MethodReplacement.returnConstant(true));
            installLegend(loader,true);
            // T31 source candidate stays disabled until the separately reviewed integration gate is opened.
            M10RLegendStylePanel.install(loader,lp.packageName,lp.processName,actualSha,
                    M10RLegendStylePanel.CANDIDATE_INTEGRATION_ENABLED,
                    moduleArchivePath);
            if ("a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0".equals(actualSha)) {
                installM10RSaveExif(loader, false);
            }
            XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(XposedHelpers.findClass("com.android.camera.Camera",loader),"onResume"),new XC_MethodHook(){
                @Override protected void afterHookedMethod(MethodHookParam p){
                    Activity a=(Activity)p.thisObject;
                    if(!a.getClass().getName().equals("com.android.camera.Camera"))return;
                    log("RESUME moment="+a.getIntent().getBooleanExtra("leica_original_moment",false));
                    if(!a.getIntent().getBooleanExtra("leica_original_moment",false))return;
                    a.getIntent().removeExtra("leica_original_moment");
                    a.getWindow().getDecorView().post(()->{
                        if(a.isFinishing()||a.isDestroyed())return;
                        @SuppressWarnings("unchecked") SparseArray<Object> registry=(SparseArray<Object>)XposedHelpers.callStaticMethod(XposedHelpers.findClass("t3.a",loader),"b");
                        if(registry.get(256)==null)registry.put(256,XposedHelpers.newInstance(XposedHelpers.findClass("com.android.camera.features.mode.legendary.LegendaryEnter",loader),a));
                        Object global=XposedHelpers.callStaticMethod(XposedHelpers.findClass("g2.a",loader),"g");XposedHelpers.callMethod(global,"c0",256);
                        Object start=XposedHelpers.callStaticMethod(XposedHelpers.findClass("com.android.camera.module.loader.base.StartControl",loader),"create",256);
                        XposedHelpers.callMethod(a,"J7",start);log("Original Nezha.28 module256 selected by explicit launcher");
                    });
                }
            });
            log("Original Nezha.28 entry/session compatibility ready; source=660005705; build=87;");
            return;
        }
        Class<?> factory = XposedHelpers.findClass("ze.b", loader);
        Class<?> hongkong = XposedHelpers.findClass(HONGKONG, loader);
        Class<?> common = XposedHelpers.findClass(COMMON, loader);
        Object[][] specs = {{hongkong,"Z0","ultra_tele"}, {hongkong,"Q0","167:125000:30000000000;180:125000:125000000;164:125000:125000000;169:125000:30000000000"},
            {hongkong,"u0",""}, {hongkong,"v0","4:8192x6144"}, {hongkong,"x0","4:8192x6144"}, {hongkong,"y0","4:8192x6144"},
            {common,"n3",false}, {common,"o3",false}, {common,"t1",true}, {common,"b3",false}};
        for (Object[] spec : specs) XposedHelpers.findAndHookMethod((Class<?>)spec[0], (String)spec[1], new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) { if (p.thisObject == cameraFeature) p.setResult(spec[2]); }
        });
        for (String name : new String[]{"X0", "d1"}) XposedHelpers.findAndHookMethod(hongkong, name, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.thisObject != cameraFeature || p.hasThrowable() || p.getResult() == null) return;
                @SuppressWarnings("unchecked") SparseArray<Object> table = (SparseArray<Object>)p.getResult();
                if (name.equals("X0")) {
                    if (Arrays.equals((Float[])table.get(163), new Float[]{.7f,1f,2f,3.2f,6.4f})) table.put(163,new Float[]{.7f,1f,2f,5f,10f});
                    if (Arrays.equals((Float[])table.get(167), new Float[]{.7f,1f,3.2f})) table.put(167,new Float[]{.7f,1f,5f});
                } else {
                    @SuppressWarnings("unchecked") SparseArray<Float[]> inner = (SparseArray<Float[]>)table.get(163);
                    if (inner != null && Arrays.equals(inner.get(0),new Float[]{.7f,1f,2f,3.2f,5f,10f,30f,60f,120f})) {
                        SparseArray<Float[]> copy = inner.clone(); copy.put(0,new Float[]{.7f,1f,2f,5f,10f,30f,60f,120f}); table.put(163,copy);
                    }
                }
            }
        });
        XposedHelpers.findAndHookMethod(factory,"h",new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                Object existing = XposedHelpers.getStaticObjectField(factory,"b");
                if (cameraFeature == null) {
                    if (existing != null) throw new IllegalStateException("Late feature rejected");
                    int config = (Integer)XposedHelpers.callStaticMethod(XposedHelpers.findClass("android.os.SystemProperties",null),"getInt","ro.boot.camera.config",1);
                    String name = "pandora" + (config == 0 ? "_pro" : config == 2 ? "_pre" : "");
                    cameraFeature = XposedHelpers.newInstance(hongkong);
                    XposedHelpers.setStaticObjectField(factory,"c",name);
                    XposedHelpers.setStaticObjectField(factory,"a",Boolean.FALSE);
                    XposedHelpers.setStaticObjectField(factory,"b",cameraFeature);
                    log("cold feature ready; real device=" + Build.DEVICE + "; config=" + config);
                } else if (existing != cameraFeature) throw new IllegalStateException("Feature cache changed");
                p.setResult(cameraFeature);
            }
        });
        installStyle(loader);
        installLegend(loader,false);
        installLabels();
        log("App hooks ready; source=680019600; build=87; ordinary eligibility unchanged");
    }
    static void installColorDiagnostics(ClassLoader loader) {
        try {
            XposedBridge.hookAllMethods(XposedHelpers.findClass("android.hardware.camera2.impl.CameraDeviceImpl",null),"submitCaptureRequest",new XC_MethodHook(){
                int count;
                @Override protected void beforeHookedMethod(MethodHookParam p){
                    if(count>=160||p.args.length==0||!(p.args[0] instanceof List))return;
                    if(p.args[p.args.length-1] instanceof Boolean&&(Boolean)p.args[p.args.length-1])return;
                    for(Object item:(List<?>)p.args[0]){
                        if(!(item instanceof CaptureRequest)||count>=160)continue;
                        CaptureRequest r=(CaptureRequest)item;
                        Integer intent=r.get(CaptureRequest.CONTROL_CAPTURE_INTENT);
                        if(intent==null||(intent!=2&&intent!=5))continue;
                        try {
                            Object legend=null,camera="unavailable",physical="unavailable";
                            try{legend=r.get(new CaptureRequest.Key<Byte>(LEGEND,Byte.class));}catch(Throwable ignored){}
                            try{camera=XposedHelpers.callMethod(r,"getLogicalCameraId");physical=XposedHelpers.callMethod(r,"getPhysicalCameraIds");}catch(Throwable ignored){}
                            count++;
                            android.util.Log.i("LeicaColorDiag","COLOR_CAPTURE timeMs="+System.currentTimeMillis()+" intent="+intent+" camera="+camera+" physical="+physical+" legend="+legend+" zoom="+r.get(CaptureRequest.CONTROL_ZOOM_RATIO)+" crop="+r.get(CaptureRequest.SCALER_CROP_REGION)+" focal="+r.get(CaptureRequest.LENS_FOCAL_LENGTH)+" iso="+r.get(CaptureRequest.SENSOR_SENSITIVITY)+" exposureNs="+r.get(CaptureRequest.SENSOR_EXPOSURE_TIME)+" awbMode="+r.get(CaptureRequest.CONTROL_AWB_MODE)+" gains="+r.get(CaptureRequest.COLOR_CORRECTION_GAINS)+" ccm="+r.get(CaptureRequest.COLOR_CORRECTION_TRANSFORM));
                        }catch(Throwable e){android.util.Log.i("LeicaColorDiag","COLOR_CAPTURE_UNAVAILABLE "+e.getClass().getSimpleName());}
                    }
                }
            });
            XposedBridge.hookAllConstructors(android.hardware.camera2.TotalCaptureResult.class,new XC_MethodHook(){
                int count;
                @Override protected void afterHookedMethod(MethodHookParam p){
                    if(p.hasThrowable()||count>=160)return;
                    try{
                        android.hardware.camera2.TotalCaptureResult r=(android.hardware.camera2.TotalCaptureResult)p.thisObject;
                        CaptureRequest request=r.getRequest();
                        Integer intent=request==null?null:request.get(CaptureRequest.CONTROL_CAPTURE_INTENT);
                        if(intent==null||(intent!=2&&intent!=5))return;
                        count++;
                        android.util.Log.i("LeicaColorDiag","COLOR_RESULT timeMs="+System.currentTimeMillis()+" frame="+r.getFrameNumber()+" sequence="+r.getSequenceId()+" sensorNs="+r.get(android.hardware.camera2.CaptureResult.SENSOR_TIMESTAMP)+" activePhysical="+r.get(android.hardware.camera2.CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID)+" zoom="+r.get(android.hardware.camera2.CaptureResult.CONTROL_ZOOM_RATIO)+" focal="+r.get(android.hardware.camera2.CaptureResult.LENS_FOCAL_LENGTH)+" iso="+r.get(android.hardware.camera2.CaptureResult.SENSOR_SENSITIVITY)+" exposureNs="+r.get(android.hardware.camera2.CaptureResult.SENSOR_EXPOSURE_TIME)+" awbMode="+r.get(android.hardware.camera2.CaptureResult.CONTROL_AWB_MODE)+" gains="+r.get(android.hardware.camera2.CaptureResult.COLOR_CORRECTION_GAINS)+" ccm="+r.get(android.hardware.camera2.CaptureResult.COLOR_CORRECTION_TRANSFORM));
                    }catch(Throwable e){android.util.Log.i("LeicaColorDiag","COLOR_RESULT_UNAVAILABLE "+e.getClass().getSimpleName());}
                }
            });
            log("COLOR_CAPTURE_OBSERVER_READY read-only; no pixels/location");
        }catch(Throwable e){log("COLOR_CAPTURE_OBSERVER_UNAVAILABLE "+e.getClass().getSimpleName());}
    }
    static boolean momentReady(String phase, long heartbeat, long now) {
        return CameraStartup.ready(phase,heartbeat,now);
    }
    static void installMomentReadiness(ClassLoader loader) {
        // Exact Nezha Camera2Module shared snapshot gate, including hardware shutter.
        XposedHelpers.findAndHookMethod("com.android.camera.module.Camera2Module", loader, "isBlockSnap", new XC_MethodHook() {
            long lastNotice;
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (XposedHelpers.getIntField(p.thisObject, "mModuleIndex") != 256) return;
                Class<?> properties = XposedHelpers.findClass("android.os.SystemProperties", null);
                String phase = (String)XposedHelpers.callStaticMethod(properties, "get", "sys.leica_camera.runtime", "");
                long heartbeat = (Long)XposedHelpers.callStaticMethod(properties, "getLong", "sys.leica_camera.heartbeat", 0L);
                long now = android.os.SystemClock.elapsedRealtime() / 1000;
                if (momentReady(phase, heartbeat, now)) return;
                p.setResult(true);
                if (now - lastNotice < 4) return;
                lastNotice = now;
                log("MOMENT_NOT_READY phase=" + phase + " heartbeat=" + heartbeat + " now=" + now);
                Activity activity = (Activity)XposedHelpers.callMethod(p.thisObject, "getActivity");
                if (activity != null) activity.runOnUiThread(() -> android.widget.Toast.makeText(activity,
                    "degraded".equals(phase) ? "徕卡一瞬恢复失败，请在模块页点击操作后重试" : "徕卡一瞬正在恢复，请稍候",
                    android.widget.Toast.LENGTH_SHORT).show());
            }
        });
    }
    static Float[] lensStops(float ultra, float tele) {
        if (!Float.isFinite(ultra) || !Float.isFinite(tele) || ultra <= 0 || ultra >= 1 || tele <= 2 || tele > 20)
            throw new IllegalArgumentException("Invalid HAL lens ratios");
        return new Float[]{ultra,1f,2f,tele,tele*2};
    }
    static Float[] physicalModeStops(int mode,float ultra,float tele) {
        lensStops(ultra,tele); // Reuse finite/range validation.
        if(mode==167)return new Float[]{ultra,1f,tele};
        if(mode==171)return new Float[]{1f,tele};
        throw new IllegalArgumentException("Unsupported physical lens mode");
    }
    static Float nativeTeleScale(String device) {
        if("pudding".equals(device))return 2.6f;
        if("pandora".equals(device)||"popsicle".equals(device)||"myron".equals(device))return 5f;
        return null;
    }
    static float normalizeTeleScale(String device,float reported) {
        Float nativeScale=nativeTeleScale(device);
        return nativeScale!=null&&Float.floatToIntBits(reported)==Float.floatToIntBits(3.2f)?nativeScale:reported;
    }
    static Float[] fallbackZoomStops(String device,int mode,int cameraId,Object currentValue) {
        Float nativeScale=nativeTeleScale(device);
        if(nativeScale==null||cameraId!=0||!(currentValue instanceof Float[]))return null;
        Float[] current=(Float[])currentValue;
        if(mode==256||mode==163) {
            if(!Arrays.equals(current,new Float[]{.7f,1f,2f,3.2f,6.4f}))return null;
            return lensStops(.7f,nativeScale);
        }
        if(mode==167) {
            if(!Arrays.equals(current,new Float[]{.7f,1f,3.2f}))return null;
            return physicalModeStops(167,.7f,nativeScale);
        }
        if(mode==171&&Arrays.equals(current,new Float[]{1f,3.2f}))return new Float[]{1f,nativeScale};
        return null;
    }
    static String physicalLensFeature(String device) {
        if("pandora".equals(device))return "粝粑粓糐粓粗糐粚粛粈粗粝粛糐粮粟粐粚粑粌粟";
        if("popsicle".equals(device))return "씛씗씕앖씕씑앖씜씝씎씑씛씝앖씨씗씈씋씑씛씔씝";
        if("pudding".equals(device))return "므믌믎뮍믎믊뮍믇믆믕믊므믆뮍믳믖믇믇믊믍믄";
        if("myron".equals(device))return "潿潳潱漲潱潵漲潸潹潪潵潿潹漲潑潥潮潳潲";
        if("songyuan".equals(device))return "䛁䛍䛏䚌䛏䛋䚌䛆䛇䛔䛋䛁䛇䚌䛱䛍䛌䛅䛛䛗䛃䛌";
        return null;
    }
    static boolean nativePixelDevice(String device) { return "pandora".equals(device) || "popsicle".equals(device); }
    static void installNezhaStandaloneLens(ClassLoader loader,final String device) throws Exception {
        String name=physicalLensFeature(device);
        if(name==null){log("HAL_STANDALONE unchanged device="+device);return;}
        final Class<?> source=XposedHelpers.findClass("㼝㼑㼓㽐㼓㼗㽐㼚㼛㼈㼗㼝㼛㽐㼰㼛㼄㼖㼟",loader);
        final Object hardware=XposedHelpers.newInstance(XposedHelpers.findClass(name,loader));
        // The inherited source method also serves other feature instances.
        // Preserve their original result and delegate only the Nezha receiver.
        // Presence and Pro-mode eligibility must agree, or the original lens
        // component rejects Standalone and resets the selection back to wide.
        // Native 50MP uses 8192x6144 on pandora/popsicle; preserve other devices' Q0.
        for(final String method:new String[]{"y5","I5","Q0"})XposedBridge.hookMethod(source.getMethod(method),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !source.isInstance(p.thisObject))return;
                if("Q0".equals(method) && !nativePixelDevice(device))return;
                Object original=p.getResult(),actual=XposedHelpers.callMethod(hardware,method);
                p.setResult(actual);
                if(lensReports.add("standalone:"+device+":"+method+":"+actual))log("HAL_STANDALONE device="+device+" capability="+method+" source="+original+" actual="+actual);
            }
        });
    }
    static void installPixel167Diagnostics(ClassLoader loader) {
        try {
            final Class<?> capabilityMethods=XposedHelpers.findClass("j9.f",loader);
            XposedBridge.hookAllMethods(XposedHelpers.findClass("r2.c0",loader),"N",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.args==null || p.args.length<3 || !(p.args[0] instanceof Number) ||
                        ((Number)p.args[0]).intValue()!=167)return;
                Object cap=p.args[2],parsedSize=null,h4Result=null;
                List<?> nativeItems=null;
                try{parsedSize=XposedHelpers.callStaticMethod(capabilityMethods,"F0",cap);
                    h4Result=XposedHelpers.callStaticMethod(capabilityMethods,"H4",cap,parsedSize);}catch(Throwable ignored){}
                try{Object value=XposedHelpers.callMethod(p.thisObject,"getItems");if(value instanceof List)nativeItems=(List<?>)value;}catch(Throwable ignored){}
                final int sequence;
                synchronized(LeicaFlavor.class){
                    if(pixel167DiagnosticCount>=12)return;
                    sequence=++pixel167DiagnosticCount;
                }
                String capCamera="unavailable",config="unavailable",index="unavailable";
                String size="unavailable",supported="unavailable",jpegSizes="unavailable",items="unavailable";
                String error="none";
                try{capCamera=String.valueOf(XposedHelpers.callMethod(cap,"q"));}
                catch(Throwable t){capCamera="ERROR:"+t.getClass().getSimpleName();error=capCamera;}
                try{config=String.valueOf(XposedHelpers.callStaticMethod(capabilityMethods,"g0",cap));}
                catch(Throwable t){config="ERROR:"+t.getClass().getSimpleName();error=config;}
                try{index=String.valueOf(XposedHelpers.callStaticMethod(capabilityMethods,"h0",cap));}
                catch(Throwable t){index="ERROR:"+t.getClass().getSimpleName();error=index;}
                try{size=String.valueOf(parsedSize);}catch(Throwable t){size="ERROR:"+t.getClass().getSimpleName();error=size;}
                try{supported=String.valueOf(h4Result);}catch(Throwable t){supported="ERROR:"+t.getClass().getSimpleName();error=supported;}
                try{jpegSizes=String.valueOf(XposedHelpers.callMethod(cap,"k0",33));}
                catch(Throwable t){jpegSizes="ERROR:"+t.getClass().getSimpleName();error=jpegSizes;}
                try{items=String.valueOf(nativeItems);}
                catch(Throwable t){items="ERROR:"+t.getClass().getSimpleName();error=items;}
                String thrown=p.hasThrowable()?p.getThrowable().getClass().getSimpleName():"none";
                log("PIXEL_167_DIAG n="+sequence+" cameraArg="+String.valueOf(p.args[1])+" cap.q="+capCamera+
                        " g0="+config+" h0="+index+" F0="+size+" H4="+supported+" jpegSizes33="+jpegSizes+
                        " items="+items+" throwable="+thrown+" readError="+error);
            }
            });
            log("PIXEL_167_DIAG_HOOK_READY method=r2.c0.N mode=167 max=12");
        } catch(Throwable error) {
            log("PIXEL_167_DIAG_HOOK_FAILED "+error.getClass().getSimpleName());
        }
    }
    static ArrayList<Integer> parsePixel167TopPreference(String serialized) {
        if(serialized==null||serialized.length()<2||serialized.length()>512||serialized.charAt(0)!='['||serialized.charAt(serialized.length()-1)!=']')return null;
        String[] tokens=serialized.substring(1,serialized.length()-1).split(",",-1);
        if(tokens.length<6||tokens.length>PIXEL_167_TOP_MAX_ITEMS)return null;
        ArrayList<Integer> values=new ArrayList<>(tokens.length);
        for(String raw:tokens){
            String token=raw.trim();
            if(token.isEmpty()||token.length()>4)return null;
            for(int i=0;i<token.length();i++)if(token.charAt(i)<'0'||token.charAt(i)>'9')return null;
            final int value;
            try{value=Integer.parseInt(token);}catch(NumberFormatException error){return null;}
            if(value<0||value>1024||!Integer.toString(value).equals(token))return null;
            values.add(value);
        }
        return values;
    }
    static ArrayList<Integer> pixel167StartupMigrationPlan(int mode,int face,String key,String source,boolean marked,String serialized) {
        if(mode!=167||face!=0||!PIXEL_167_TOP_KEY.equals(key)||!"default".equals(source)||marked)return null;
        ArrayList<Integer> result=parsePixel167TopPreference(serialized);
        if(result==null)return null;
        int[] expected={193,216,216,216,237,190};
        for(int i=0;i<expected.length;i++)if(result.get(i)!=expected[i])return null;
        if(result.contains(209))return null;
        result.set(3,209);
        return result;
    }
    static void installPixel167StartupMigration(ClassLoader loader,final String device) {
        if(!nativePixelDevice(device)){log("PIXEL_167_TOP_MIGRATION_SKIPPED device="+device);return;}
        try {
            XposedHelpers.findAndHookMethod("com.android.camera.CameraAppImpl",loader,"onCreate",new XC_MethodHook(){
                @Override protected void beforeHookedMethod(MethodHookParam p){
                    try {
                        if(!(p.thisObject instanceof Context))throw new IllegalStateException("application-context-unavailable");
                        Context context=(Context)p.thisObject;
                        if(!PACKAGE.equals(context.getPackageName()))return;
                        SharedPreferences prefs=context.getSharedPreferences("camera_settings_global",Context.MODE_PRIVATE);
                        String marker="leica_pixel167_top_slot_schema_v1_"+device;
                        String source=prefs.getString(PIXEL_167_TOP_SOURCE_KEY,null);
                        boolean marked=prefs.contains(marker);
                        String serialized=prefs.getString(PIXEL_167_TOP_KEY,null);
                        ArrayList<Integer> updated=pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,source,marked,serialized);
                        if(updated==null)return;
                        String expected=updated.toString();
                        boolean committed=prefs.edit().putString(PIXEL_167_TOP_KEY,expected)
                                .putString(marker,PIXEL_167_TOP_SCHEMA_VALUE).commit();
                        String readback=prefs.getString(PIXEL_167_TOP_KEY,null);
                        String markerReadback=prefs.getString(marker,null);
                        boolean valueReadback=expected.equals(readback);
                        boolean markerReadbackOk=PIXEL_167_TOP_SCHEMA_VALUE.equals(markerReadback);
                        if(!committed||!valueReadback||!markerReadbackOk){
                            log("PIXEL_167_TOP_MIGRATION_FAILED device="+device+" commit="+committed+
                                    " valueReadback="+valueReadback+" markerReadback="+markerReadbackOk);
                            return;
                        }
                        log("PIXEL_167_TOP_MIGRATION_APPLIED device="+device+" key="+PIXEL_167_TOP_KEY+
                                " source=default index3=216->209 tailPreserved=true");
                    } catch(Throwable error){
                        log("PIXEL_167_TOP_MIGRATION_FAILED device="+device+" error="+error.getClass().getSimpleName());
                    }
                }
            });
            log("PIXEL_167_TOP_MIGRATION_HOOK_READY method=CameraAppImpl.onCreate before; storage=camera_settings_global device="+device);
        } catch(Throwable error){log("PIXEL_167_TOP_MIGRATION_HOOK_FAILED device="+device+" error="+error.getClass().getSimpleName());}
    }
    static float[] proVideoRearStops(String device, int mode, int face, float[] values) {
        if (!"pudding".equals(device) || mode != 180 || face != 0 || values == null
                || !Arrays.equals(values, new float[]{0.6f, 1f, 3.2f, 4.3f})) return values;
        float[] adjusted=values.clone();
        adjusted[2]=2.6f;
        return adjusted;
    }
    static void installPuddingProVideoZoom(ClassLoader loader, final String device) {
        installPuddingProVideoZoom(loader, device, false);
    }
    static void installPuddingProVideoZoom(ClassLoader loader, final String device, boolean current) {
        if (!"pudding".equals(device)) return;
        try {
            XposedHelpers.findAndHookMethod(current ? "com.android.camera.data.data.j" : "com.android.camera.data.data.i",
                    loader,current ? "V" : "U",int.class,boolean.class,
                    new XC_MethodHook(){
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || !(p.getResult() instanceof float[]) || p.args == null
                            || p.args.length != 2 || !(p.args[0] instanceof Integer)
                            || !(p.args[1] instanceof Boolean)
                            || ((Integer)p.args[0]).intValue() != 180) return;
                    try {
                        Object global=XposedHelpers.callStaticMethod(XposedHelpers.findClass(current ? "h2.a" : "g2.a",loader),"g");
                        int face=(Integer)XposedHelpers.callMethod(global,current ? "B" : "C");
                        float[] before=(float[])p.getResult();
                        float[] after=proVideoRearStops(device,180,face,before);
                        if(after!=before) {
                            p.setResult(after);
                            if(lensReports.add("pro-video-180:pudding:2.6"))
                                log("HAL_PRO_VIDEO_ZOOM device=pudding mode=180 face=rear previous=3.2 selected=2.6");
                        }
                    } catch(Throwable error) { log("HAL_PRO_VIDEO_ZOOM unavailable: "+error.getClass().getSimpleName()); }
                }
            });
        } catch(Throwable error) { log("HAL_PRO_VIDEO_ZOOM install failed: "+error.getClass().getSimpleName()); }
    }

    static String applyZoomFallback(String device,String method,SparseArray<Object> table) {
        boolean flat=method.equals("y0")||method.equals("v1");
        if(!flat&&!method.equals("A1")&&!method.equals("C1")&&!method.equals("x1"))return "";
        StringBuilder changed=new StringBuilder();
        for(int mode:new int[]{256,163,167,171}) {
            if(flat) {
                Object current=table.get(mode);
                Float[] replacement=fallbackZoomStops(device,mode,0,current);
                if(replacement!=null){table.put(mode,replacement);if(changed.length()>0)changed.append(',');changed.append(mode);}
            } else {
                Object value=table.get(mode);
                if(!(value instanceof SparseArray))continue;
                @SuppressWarnings("unchecked") SparseArray<Object> original=(SparseArray<Object>)value;
                Object current=original.get(0);
                Float[] replacement=fallbackZoomStops(device,mode,0,current);
                if(replacement!=null) {
                    @SuppressWarnings("unchecked") SparseArray<Object> rear=original.clone();
                    rear.put(0,replacement);table.put(mode,rear);
                    if(changed.length()>0)changed.append(',');changed.append(mode);
                }
            }
        }
        return changed.toString();
    }
    static void installNezhaLensScale(ClassLoader loader,final String device) {
        Class<?> feature=XposedHelpers.findClass("㼝㼑㼓㽐㼓㼗㽐㼚㼛㼈㼗㼝㼛㽐㼰㼛㼄㼖㼟",loader);
        Object hardware=XposedHelpers.newInstance(XposedHelpers.findClass("粝粑粓糐粓粗糐粚粛粈粗粝粛糐粮粟粐粚粑粌粟",loader));
        // Target has a fixed tele lens, not Nezha's motorized optical zoom range.
        for(String method:new String[]{"D4","J1","K0"})XposedHelpers.findAndHookMethod(feature,method,new XC_MethodReplacement(){
            @Override protected Object replaceHookedMethod(MethodHookParam p){return XposedHelpers.callMethod(hardware,method);}
        });
        // Read the existing capability registry, not the source phone's preset zoom values.
        for(String method:new String[]{"A1","C1","x1","y0","v1"}) XposedHelpers.findAndHookMethod(feature,method,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !feature.isInstance(p.thisObject) || !(p.getResult() instanceof SparseArray))return;
                @SuppressWarnings("unchecked") SparseArray<Object> source=(SparseArray<Object>)p.getResult();
                @SuppressWarnings("unchecked") SparseArray<Object> fallbackTable=source.clone();
                String fallbackModes=applyZoomFallback(device,method,fallbackTable);
                if(!fallbackModes.isEmpty()) {
                    p.setResult(fallbackTable);
                    Float fixed=nativeTeleScale(device);
                    log("HAL_LENS_SCALE_FALLBACK device="+device+" method="+method+" modes="+fallbackModes+
                        " teleReported=3.2 teleUsed="+fixed+" registry=unavailable-or-unneeded");
                }
                try {
                    Object registry=XposedHelpers.callStaticMethod(XposedHelpers.findClass("u6.f",loader),"T");
                    int ultraId=(Integer)XposedHelpers.callMethod(registry,"k");
                    int auxiliaryId=(Integer)XposedHelpers.callMethod(registry,"r");
                    int standaloneId=(Integer)XposedHelpers.callMethod(registry,"M");
                    int teleId=auxiliaryId<0?standaloneId:auxiliaryId;
                    Object ultra=XposedHelpers.callMethod(registry,"O",ultraId);
                    Object tele=XposedHelpers.callMethod(registry,"O",teleId);
                    if(ultra==null || tele==null){log("HAL_LENS_SCALE unavailable ids="+ultraId+","+teleId);return;}
                    Float u=(Float)XposedHelpers.callMethod(ultra,"E"),t=(Float)XposedHelpers.callMethod(tele,"E");
                    if(u==null || t==null){log("HAL_LENS_SCALE missing ratios ids="+ultraId+","+teleId);return;}
                    float usedTele=normalizeTeleScale(device,t);
                    Float[] stops=lensStops(u,usedTele);
                    @SuppressWarnings("unchecked") SparseArray<Object> table=((SparseArray<Object>)p.getResult()).clone();
                    // Legendary shares the rear-photo zoom UI table (163).
                    for(int mode:new int[]{256,163,167,171}) {
                        Float[] values=(mode==167 || mode==171)?physicalModeStops(mode,u,usedTele):stops;
                        if(method.equals("y0") || method.equals("v1"))table.put(mode,values);
                        else {
                            @SuppressWarnings("unchecked") SparseArray<Float[]> existing=(SparseArray<Float[]>)table.get(mode);
                            SparseArray<Float[]> rear=existing==null?new SparseArray<>():existing.clone();
                            rear.put(0,values);table.put(mode,rear);
                        }
                    }
                    p.setResult(table);
                    if(lensReports.add(method+":"+device+":"+u+":"+t+":"+usedTele))log("HAL_LENS_SCALE "+method+" device="+device+" ultra="+ultraId+":"+u+" tele="+teleId+":"+t+" used="+usedTele+" auxiliary="+auxiliaryId+" standalone="+standaloneId+" stops="+Arrays.toString(stops)+" pro="+Arrays.toString(physicalModeStops(167,u,usedTele))+" portrait="+Arrays.toString(physicalModeStops(171,u,usedTele)));
                } catch(Throwable error){log("HAL_LENS_SCALE rejected: "+error);}
            }
        });
    }
    static void installM10RSaveExif(ClassLoader loader, boolean current) {
        try {
            Class<?> builder = Class.forName(current ? "n7.d$a" : "k7.d$a", false, loader);
            Class<?> exif = Class.forName(current ? "Bf.b" : "rf.b", false, loader);
            Class<?> descriptor = Class.forName(exif.getName() + "$d", false, loader);
            java.lang.reflect.Field output = builder.getDeclaredField("b");
            java.lang.reflect.Field bytes = descriptor.getDeclaredField("d");
            java.lang.reflect.Method read = exif.getDeclaredMethod(current ? "j" : "i", String.class);
            java.lang.reflect.Method write = exif.getDeclaredMethod(current ? "V" : "S", String.class, byte[].class);
            java.lang.reflect.Method writeDescription = exif.getDeclaredMethod(current ? "U" : "R", String.class, String.class);
            java.lang.reflect.Method save = builder.getDeclaredMethod("d");
            if (builder.getClassLoader() != loader || exif.getClassLoader() != loader
                    || descriptor.getClassLoader() != loader || output.getType() != exif
                    || bytes.getType() != byte[].class || read.getReturnType() != descriptor
                    || write.getReturnType() != void.class || writeDescription.getReturnType() != void.class
                    || save.getReturnType() != void.class)
                throw new IllegalStateException("Unexpected save EXIF contract");
            output.setAccessible(true);
            bytes.setAccessible(true);
            read.setAccessible(true);
            write.setAccessible(true);
            writeDescription.setAccessible(true);
            XposedBridge.hookMethod(save, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    try {
                        Object owner = output.get(p.thisObject);
                        if (owner == null || owner.getClass() != exif) return;
                        Object entry = read.invoke(owner, "legendmode");
                        byte[] value = entry == null ? null : (byte[]) bytes.get(entry);
                        if (value == null || value.length != 1 || value[0] != 3) return;
                        write.invoke(owner, "legendmode", new byte[]{1});
                        p.setObjectExtra("m10rLabelExif", owner);
                        log("M10R_V1_SAVE_EXIF");
                    } catch (ReflectiveOperationException e) {
                        log("M10R_V1_SAVE_EXIF_FAILED " + e);
                    }
                }
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    Object owner = p.getObjectExtra("m10rLabelExif");
                    if (p.hasThrowable() || owner == null) return;
                    try {
                        if (output.get(p.thisObject) == owner && read.invoke(owner, M10REditorLabel.EXIF_TAG) == null) {
                            writeDescription.invoke(owner, M10REditorLabel.EXIF_TAG, M10REditorLabel.MARKER);
                        }
                    } catch (ReflectiveOperationException e) {
                        log("M10R_LABEL_EXIF_UNAVAILABLE " + e.getClass().getSimpleName());
                    }
                }
            });
        } catch (ReflectiveOperationException | IllegalStateException e) {
            log("M10R_V1_SAVE_HOOK_FAILED " + e);
        }
    }

    static int deliverableMode(int mode) { return mode==231 || mode==168 ? 256 : mode; }
    static void installNezhaUpdatePolicy(ClassLoader loader) {
        installCameraUpdatePolicy(loader, false);
    }
    static void installCameraUpdatePolicy(ClassLoader loader, boolean current) {
        // Exact APK SHA is checked above; both startup and settings use this checker.
        String checker = current ? "Sr.n" : "rr.i";
        XposedHelpers.findAndHookMethod(checker,loader,"a",android.app.Application.class,
            XposedHelpers.findClass(current ? "Sr.a" : "rr.a",loader),XposedHelpers.findClass("androidx.fragment.app.FragmentManager",loader),
            String.class,XposedHelpers.findClass(current ? "Ur.e$a" : "tr.c$a",loader),XC_MethodReplacement.returnConstant(null));
        XposedHelpers.findAndHookMethod(checker,loader,"c",android.app.Application.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(!p.hasThrowable() && p.getResult()!=null)XposedHelpers.callMethod(p.getResult(),"f0",false);
            }
        });
        log("NEZHA_UPDATE_DISABLED startup/settings check; upgrade preference hidden");
    }
    static String watermarkVariant(String id,String[] identity) {
        if(identity==null || identity.length<2 || identity[0]==null || identity[1]==null)return id;
        List<String> shortIds=Arrays.asList("1","6","12","17","18","19","20","22");
        List<String> longIds=Arrays.asList("104","107","103","95","96","97","98","99");
        boolean longName=(identity[0]+" "+identity[1]).length()>17;
        int index=(longName?shortIds:longIds).indexOf(id);
        return index<0?id:(longName?longIds:shortIds).get(index);
    }
    static String[] watermarkIdentity(String[] original,String market,String model) {
        if(original==null || original.length<2)return original;
        String name=market==null?"":market.trim();
        if(name.isEmpty())name=model==null?"":model.trim();
        if(name.isEmpty())return original;
        String logo=original[0];
        if(logo!=null && name.regionMatches(true,0,logo+" ",0,logo.length()+1))name=name.substring(logo.length()+1).trim();
        if(name.isEmpty())return original;
        String[] copy=original.clone();copy[1]=name;return copy;
    }
    static List<String> watermarkSupport(List<String> cloud,Collection<String> bundled) {
        LinkedHashSet<String> ids=new LinkedHashSet<>(cloud); ids.addAll(bundled); return new ArrayList<>(ids);
    }
    static boolean watermarkMenuId(String id) {
        return id!=null&&id.matches("[0-9]+");
    }
    static boolean watermarkAssetTreePresent(android.content.res.AssetManager assets,String assetPath,java.io.File cachePath) {
        try(java.io.InputStream input=assets.open(assetPath)) {
            return cachePath.isFile()&&cachePath.length()==input.available();
        }catch(java.io.IOException fileOrDirectory){
            try {
                String[] children=assets.list(assetPath);
                if(children==null||children.length==0||!cachePath.isDirectory())return false;
                for(String child:children)if(!watermarkAssetTreePresent(assets,assetPath+"/"+child,new java.io.File(cachePath,child)))return false;
                return true;
            }catch(Throwable error){return false;}
        }catch(Throwable error){return false;}
    }
    static boolean bundledWatermarkAssetsPresent(android.content.Context context,java.io.File directory) {
        if(context==null||directory==null)return false;
        try {
            String[] groups=context.getAssets().list("watermarks");if(groups==null)return false;
            boolean found=false;
            for(String group:groups){
                String[] children=context.getAssets().list("watermarks/"+group);if(children==null)continue;
                for(String id:children)if(watermarkMenuId(id)){
                    found=true;
                    String assetPath="watermarks/"+group+"/"+id;
                    java.io.File cachePath=new java.io.File(directory,group+java.io.File.separator+id);
                    if(!watermarkAssetTreePresent(context.getAssets(),assetPath,cachePath))return false;
                }
            }
            return found;
        }catch(Throwable error){return false;}
    }
    static void installNezhaShowAllWatermarks(ClassLoader loader) {
        XposedHelpers.findAndHookMethod("Zr.a$i",loader,"invoke",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable())return;
                Object metadata=p.getResult();if(metadata==null||!"cs.a".equals(metadata.getClass().getName()))return;
                try {
                    String id=String.valueOf(XposedHelpers.getObjectField(metadata,"d"));
                    if(!watermarkMenuId(id))return;
                    XposedHelpers.setBooleanField(metadata,"j",true);
                    synchronized(LeicaFlavor.class){
                        if(!watermarkMenuVisibilityLogged){watermarkMenuVisibilityLogged=true;log("WATERMARK_MENU all-local-and-downloaded-ids-visible=true sample="+id);}
                    }
                }catch(Throwable error){log("WATERMARK_MENU visibility-update-failed "+error.getClass().getSimpleName());}
            }
        });
    }
    static boolean nativeLogoProcessAllowed(String packageName,String processName,String cameraSha) {
        return PACKAGE.equals(packageName)&&PACKAGE.equals(processName)&&NEZHA_CAMERA_SHA.equals(cameraSha);
    }
    static boolean nativeLogoIdentityTarget(String brand,String market) {
        return "xiaomi".equalsIgnoreCase(brand)&&"17 ultra by leica".equalsIgnoreCase(market);
    }
    static boolean nativeLogoTarget(String brand,String market,String ownerType,String rowId,String pathType,String template,String directory) {
        return nativeLogoIdentityTarget(brand,market)&&
                "logo".equalsIgnoreCase(ownerType)&&"logo".equals(rowId)&&"fill".equals(pathType)&&"${logo}".equals(template)&&
                ("/data/user/0/com.android.camera/files/watermarks/leica/91".equals(directory)||
                 "/data/data/com.android.camera/files/watermarks/leica/91".equals(directory));
    }
    static boolean nativeLogoTemplateParsable(String template) {
        if(template==null||template.isEmpty())return false;
        int start=0;
        while(start<template.length()) {
            int end=template.indexOf(';',start);
            int equals=template.indexOf('=',start);
            if(equals<0||(end>=0&&equals>end))return false;
            if(end<0)return true;
            start=end+1;
        }
        return false;
    }
    static String nativeLogoAssetEntry(String brand,String foreground,boolean shadow) {
        if(!"xiaomi".equalsIgnoreCase(brand)||foreground==null||!foreground.matches("[A-Za-z0-9]+"))return null;
        return "assets/cloud_watermark_material/17_ultra_by_leica/xiaomi_"+foreground+(shadow?"_shadow":"")+".webp";
    }
    static String verifiedNativeLogoPath(String fileName,byte[] official,byte[] appCopy,byte[] nativeCopy) {
        if(fileName==null||!fileName.matches("lcc17_xiaomi_[A-Za-z0-9]+(?:_shadow)?\\.webp")||official==null||official.length==0||
                appCopy==null||nativeCopy==null||!Arrays.equals(official,appCopy)||!Arrays.equals(official,nativeCopy))return null;
        return "pathType=direct;path="+fileName;
    }
    static byte[] readNativeLogoAsset(ZipFile apk,String assetPath) throws java.io.IOException {
        ZipEntry entry=apk.getEntry(assetPath);
        if(entry==null||entry.isDirectory()||entry.getSize()<=0||entry.getSize()>NATIVE_LOGO_MAX_BYTES)return null;
        try(InputStream input=apk.getInputStream(entry);ByteArrayOutputStream output=new ByteArrayOutputStream((int)entry.getSize())) {
            byte[] buffer=new byte[8192];int total=0,count;
            while((count=input.read(buffer))!=-1){total+=count;if(total>NATIVE_LOGO_MAX_BYTES)return null;output.write(buffer,0,count);}
            byte[] bytes=output.toByteArray();return bytes.length==entry.getSize()?bytes:null;
        }
    }
    static void logNativeLogo(String event) {
        synchronized(LeicaFlavor.class){if(nativeLogoLogCount>=NATIVE_LOGO_LOG_LIMIT)return;nativeLogoLogCount++;}
        log("NATIVE_LOGO "+event);
    }
    static String nativeLogoLogValue(String value) {
        if(value==null)return "-";
        return value.length()>64?value.substring(0,64):value;
    }
    static void logNativeLogoIdentity(String brand,String market) {
        synchronized(LeicaFlavor.class){if(nativeLogoIdentityLogged||nativeLogoLogCount>=NATIVE_LOGO_LOG_LIMIT)return;nativeLogoIdentityLogged=true;nativeLogoLogCount++;}
        log("NATIVE_LOGO IDENTITY brand="+nativeLogoLogValue(brand)+" market="+nativeLogoLogValue(market));
    }
    static void logNativeLogoFailure(String stage,String viewId,String brand,String market,String rowId,int pathLength,Throwable error) {
        synchronized(LeicaFlavor.class){if(nativeLogoErrorLogCount>=4||nativeLogoLogCount>=NATIVE_LOGO_LOG_LIMIT)return;nativeLogoErrorLogCount++;nativeLogoLogCount++;}
        String message=String.valueOf(error.getMessage());if(message.length()>120)message=message.substring(0,120);
        StackTraceElement[] frames=error.getStackTrace();
        String stack=frames.length==0?"none":frames[0].toString()+(frames.length>1?" | "+frames[1]:"");
        if(stack.length()>320)stack=stack.substring(0,320);
        log("NATIVE_LOGO FAILED stage="+nativeLogoLogValue(stage)+" viewId="+nativeLogoLogValue(viewId)+
                " brand="+nativeLogoLogValue(brand)+" market="+nativeLogoLogValue(market)+" rowId="+nativeLogoLogValue(rowId)+
                " pathLength="+pathLength+" error="+error.getClass().getSimpleName()+":"+message+" stack="+stack);
    }
    static void installNezhaNativeLogoFix(ClassLoader loader,final String sourceApk,String cameraSha,String packageName,String processName) {
        if(!nativeLogoProcessAllowed(packageName,processName,cameraSha)||sourceApk==null||sourceApk.isEmpty())return;
        try {
            java.lang.reflect.Method target=XposedHelpers.findClass("fs.g",loader).getDeclaredMethod("b",
                    XposedHelpers.findClass("org.json.JSONArray",loader),XposedHelpers.findClass("cs.e",loader),
                    XposedHelpers.findClass("Gg.a0",loader),Path.class);
            XposedBridge.hookMethod(target,new XC_MethodHook(){
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if(p.hasThrowable())return;
                    fixNezhaNativeLogoRow(p,loader,sourceApk);
                }
            });
            logNativeLogo("HOOK_READY official-source=verified");
        }catch(Throwable error){logNativeLogo("HOOK_FAILED "+error.getClass().getSimpleName());}
    }
    static void fixNezhaNativeLogoRow(XC_MethodHook.MethodHookParam p,ClassLoader loader,String sourceApk) {
        String stage="args",ownerType="-",brand="-",market="-",rowId="-";int pathLength=-1;
        try {
        if(p.thisObject==null||p.args==null||p.args.length!=4||!(p.args[0] instanceof JSONArray)||!(p.args[3] instanceof Path))return;
        stage="viewId";ownerType=String.valueOf(XposedHelpers.callMethod(p.thisObject,"i"));
        if(!"logo".equalsIgnoreCase(ownerType))return;
        stage="Ku.identity";Object identity=XposedHelpers.callStaticMethod(XposedHelpers.findClass("Ku.a",loader),"a");
        if(identity==null)return;
        brand=String.valueOf(XposedHelpers.getObjectField(identity,"a"));
        market=String.valueOf(XposedHelpers.getObjectField(identity,"b"));
        logNativeLogoIdentity(brand,market);
        if(!nativeLogoIdentityTarget(brand,market))return;
        stage="rows";JSONArray rows=(JSONArray)p.args[0];int count=rows.length();if(count==0)return;
        JSONObject row=rows.getJSONObject(count-1);
        stage="rowId";rowId=row.optString("id","");if(!"logo".equals(rowId))return;
        stage="path";String template=row.optString("path","");pathLength=template.length();
        if(!nativeLogoTemplateParsable(template))return;
        stage="Gg.s.j";Object templateValue=XposedHelpers.callStaticMethod(XposedHelpers.findClass("Gg.s",loader),"j",template);
        if(!(templateValue instanceof Map))return;
        Map<?,?> templateMap=(Map<?,?>)templateValue;Path directory=((Path)p.args[3]).toAbsolutePath().normalize();
        stage="target";if(!nativeLogoTarget(brand,market,ownerType,rowId,String.valueOf(templateMap.get("pathType")),String.valueOf(templateMap.get("path")),directory.toString()))return;
        stage="config";
        Path configPath=directory.resolve("config.json");
        if(!Files.isRegularFile(configPath)||Files.size(configPath)<=0||Files.size(configPath)>64*1024)return;
        JSONObject metadata=new JSONObject(new String(Files.readAllBytes(configPath),StandardCharsets.UTF_8)).optJSONObject("metadata");
        if(metadata==null)return;
        boolean shadow="in".equalsIgnoreCase(metadata.optString("position",""));
        Object themeValue=XposedHelpers.callMethod(p.args[2],"i");if(!(themeValue instanceof String))return;
        String theme=(String)themeValue;if(theme.isEmpty()||theme.length()>128)return;
        Object foregroundValue=templateMap.get("foreground");String foregroundIndex=String.valueOf(foregroundValue);
        if(!foregroundIndex.matches("0|[1-9][0-9]?"))return;
        int index=Integer.parseInt(foregroundIndex);if(index>64)return;
        Object themeData=XposedHelpers.getObjectField(p.args[1],"a");Object themeItems=XposedHelpers.getObjectField(themeData,"b");
        if(!(themeItems instanceof List))return;
        String foreground=null;
        for(Object item:(List<?>)themeItems){
            Object itemTheme=XposedHelpers.getObjectField(item,"a");if(!theme.equals(itemTheme))continue;
            Object foregrounds=XposedHelpers.getObjectField(item,"h");
            if(!(foregrounds instanceof List)||index>=((List<?>)foregrounds).size())return;
            Object value=((List<?>)foregrounds).get(index);if(!(value instanceof String))return;
            foreground=(String)value;break;
        }
        String assetEntry=nativeLogoAssetEntry(brand,foreground,shadow);if(assetEntry==null)return;
        String assetName=assetEntry.substring(assetEntry.lastIndexOf('/')+1);String cacheName="lcc17_"+assetName;
        Path cacheFile=directory.resolve(cacheName).normalize();if(!directory.equals(cacheFile.getParent()))return;
        Path nativeDirectory=Paths.get("/data/vendor/camera/watermarks/leica/91").toAbsolutePath().normalize();
        Path nativeFile=nativeDirectory.resolve(cacheName).normalize();if(!nativeDirectory.equals(nativeFile.getParent()))return;
        final byte[] official;
        try(ZipFile apk=new ZipFile(sourceApk)){official=readNativeLogoAsset(apk,assetEntry);}
        if(official==null){logNativeLogo("ASSET_MISSING_OR_INVALID");return;}
        byte[] appCopy=null;
        if(Files.isRegularFile(cacheFile)&&Files.size(cacheFile)==official.length)appCopy=Files.readAllBytes(cacheFile);
        if(!Arrays.equals(official,appCopy)){Files.write(cacheFile,official);appCopy=Files.readAllBytes(cacheFile);}
        if(!Arrays.equals(official,appCopy)){logNativeLogo("APP_COPY_FAILED");return;}
        byte[] nativeCopy=(byte[])XposedHelpers.callStaticMethod(XposedHelpers.findClass("cn.b",loader),"h",nativeDirectory.toString(),cacheName);
        if(!Arrays.equals(official,nativeCopy)){
            XposedHelpers.callStaticMethod(XposedHelpers.findClass("Gg.s",loader),"d",cacheFile,nativeFile);
            nativeCopy=(byte[])XposedHelpers.callStaticMethod(XposedHelpers.findClass("cn.b",loader),"h",nativeDirectory.toString(),cacheName);
        }
        String directPath=verifiedNativeLogoPath(cacheName,official,appCopy,nativeCopy);
        if(directPath==null){logNativeLogo("NATIVE_COPY_READBACK_FAILED");return;}
        row.put("path",directPath);
        logNativeLogo("ROW_FIXED file="+cacheName+" bytes="+official.length+" verified=true");
        }catch(Throwable error){logNativeLogoFailure(stage,ownerType,brand,market,rowId,pathLength,error);}
    }
    static void installNezhaWatermarks(ClassLoader loader,final String market,final String model,final String sourceApk,String cameraSha,String packageName,String processName) {
        installNezhaNativeLogoFix(loader,sourceApk,cameraSha,packageName,processName);
        XposedHelpers.findAndHookMethod("Je.b",loader,"v",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !(p.getResult() instanceof String[]))return;
                String[] original=(String[])p.getResult();
                String[] physical=watermarkIdentity(original,market,model);
                p.setResult(physical);
                String report=Arrays.toString(original)+"=>"+Arrays.toString(physical);
                if(watermarkIdentityReports.add(report))log("WATERMARK_DEVICE_NAME original="+Arrays.toString(original)+" physical="+Arrays.toString(physical));
            }
        });
        installNezhaShowAllWatermarks(loader);
        // This exact Camera bundles watermark templates omitted by the current cloud
        // list. Add them all, expose their menu metadata, and retain scene-case checks.
        final Set<String> bundled=new LinkedHashSet<>();
        XposedHelpers.findAndHookMethod("Gg.P",loader,"d",boolean.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){
                Deque<Object> scopes=watermarkFilterScopes.get();
                if(scopes==null){scopes=new ArrayDeque<>();watermarkFilterScopes.set(scopes);}scopes.push(p.thisObject);
            }
            @Override protected void afterHookedMethod(MethodHookParam p){
                Deque<Object> scopes=watermarkFilterScopes.get();scopes.pop();if(scopes.isEmpty())watermarkFilterScopes.remove();
            }
        });
        XposedHelpers.findAndHookMethod("Gg.P",loader,"f",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p) throws Throwable {
                Deque<Object> scopes=watermarkFilterScopes.get();
                if(scopes==null || scopes.peek()!=p.thisObject)return; // Cloud sync comparisons keep their real list.
                if(p.hasThrowable() || !(p.getResult() instanceof List) || !"Gg.U".equals(p.thisObject.getClass().getName()))return;
                synchronized(bundled){
                    if(bundled.isEmpty()){
                        android.content.Context c=(android.content.Context)((java.lang.ref.WeakReference<?>)XposedHelpers.getObjectField(p.thisObject,"f")).get();
                        if(c==null)return;
                        String[] groups=c.getAssets().list("watermarks");
                        if(groups!=null)for(String group:groups){
                            String[] children=c.getAssets().list("watermarks/"+group);
                            if(children!=null)for(String id:children)if(id.matches("[0-9]+"))bundled.add(id);
                        }
                    }
                    @SuppressWarnings("unchecked") List<String> cloud=(List<String>)p.getResult();
                    p.setResult(watermarkSupport(cloud,bundled));
                }
            }
        });
        // Cloud filtering can delete bundled ID 91 while leaving the copy marker intact.
        // Recopy when identity changes or that template is missing; preserve userData and choices.
        final String schema="4:"+market+":"+model+":native-LCC";
        XposedHelpers.findAndHookMethod("S8.a",loader,"k",android.content.Context.class,java.io.File.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){
                android.content.Context c=(android.content.Context)p.args[0];
                java.io.File dir=(java.io.File)p.args[1];
                if(!new java.io.File(c.getFilesDir(),"watermarks").equals(dir))return;
                android.content.SharedPreferences state=c.getSharedPreferences("leica_watermark_compat",0);
                if(schema.equals(state.getString("identity",""))&&bundledWatermarkAssetsPresent(c,dir))return;
                android.content.SharedPreferences prefs=c.getSharedPreferences("watermark_setting",0);
                String selected=prefs.getString("current_watermark","");
                String[] identity=(String[])XposedHelpers.callMethod(XposedHelpers.getStaticObjectField(XposedHelpers.findClass("Je.b$b",loader),"a"),"v");
                String variant=watermarkVariant(selected,identity);
                android.content.SharedPreferences.Editor edit=prefs.edit().remove("supported_watermark_list");
                if(!selected.equals(variant))edit.putString("current_watermark",variant);
                if(!edit.commit()){
                    log("WATERMARK_CACHE_REPAIR_FAILED preferences");return;
                }
                java.io.File marker=new java.io.File(dir,"assets_copied");
                if(marker.exists() && !marker.delete()){log("WATERMARK_CACHE_REPAIR_FAILED marker");return;}
                p.setObjectExtra("leica-watermark-recopy",state);
            }
            @Override protected void afterHookedMethod(MethodHookParam p){
                Object state=p.getObjectExtra("leica-watermark-recopy");
                if(state==null)return;
                java.io.File dir=(java.io.File)p.args[1];
                if(!p.hasThrowable() && new java.io.File(dir,"assets_copied").isFile()){
                    boolean saved=((android.content.SharedPreferences)state).edit().putString("identity",schema).commit();
                    log("WATERMARK_CACHE_RESTORED committed="+saved);
                }else log("WATERMARK_CACHE_REPAIR_FAILED assets");
            }
        });
        log("WATERMARK_NATIVE_IDENTITY cacheDevice="+market+"/"+model+"; all bundled templates restored; all numeric watermark IDs shown");
    }
    static String nezhaProperty(String key) {
        String display=DisplayIdentity.property(key); if(display!=null)return display;
        if (key.equals("ro.product.device") || key.equals("ro.product.odm.device")) return "nezha";
        if (key.equals("ro.product.model") || key.equals("ro.product.odm.model")) return "2512BPNDAC";
        if (key.equals("ro.theme_customize") || key.equals("ro.boot.product.theme_customize")) return "LCC";
        if (key.equals("ro.theme_leica")) return "true";
        return null;
    }
    static void installNezhaIdentity() {
        // Only reached for the verified official APK in the Camera main process.
        XposedHelpers.setStaticObjectField(Build.class,"DEVICE","nezha");
        XposedHelpers.setStaticObjectField(Build.class,"MODEL","2512BPNDAC");
        Class<?> props=XposedHelpers.findClass("android.os.SystemProperties",null);
        XposedBridge.hookAllMethods(props,"get",new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){
                String value=nezhaProperty((String)p.args[0]); if(value!=null)p.setResult(value);
            }
        });
        XposedHelpers.findAndHookMethod(props,"getBoolean",String.class,boolean.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){
                if("ro.theme_leica".equals(p.args[0]))p.setResult(true);
            }
        });
        log("NEZHA_IDENTITY process="+android.os.Process.myPid()+" device="+Build.DEVICE+" model="+Build.MODEL+" theme=LCC; global properties untouched");
    }
    static void installStyle(ClassLoader loader) {
        Class<?> data = XposedHelpers.findClass("com.android.camera.data.data.D",loader);
        XposedHelpers.findAndHookMethod("r2.m",loader,"u",data,new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) { styleScopes.get().push(p.args[0]); }
            @Override protected void afterHookedMethod(MethodHookParam p) { Deque<Object> s=styleScopes.get(); s.pop(); if(s.isEmpty())styleScopes.remove(); }
        });
        XposedHelpers.findAndHookMethod("l9.i",loader,"E2",XposedHelpers.findClass("l9.h",loader),new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                Object d = styleScopes.get().peek(); if (d == null || p.hasThrowable()) return;
                if (p.args[0] != null && XposedHelpers.getObjectField(d,"c") == p.args[0] && originalEligible(XposedHelpers.getIntField(d,"a"), XposedHelpers.getIntField(d,"b"), XposedHelpers.getIntField(d,"d"))) p.setResult(true);
            }
        });
    }
    static void installLegendRequestKeys() {
        XposedHelpers.findAndHookMethod(CameraCharacteristics.class,"get",CameraCharacteristics.Key.class,new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                String name=((CameraCharacteristics.Key<?>)p.args[0]).getName();
                if ((name.equals("android.request.availableSessionKeys") || name.equals("android.request.availableRequestKeys")) && p.getResult() instanceof int[]) p.setResult(appendTag((int[])p.getResult()));
            }
        });
        XposedHelpers.findAndHookMethod(CameraCharacteristics.class,"getAvailableSessionKeys",new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (!(p.getResult() instanceof List)) return;
                @SuppressWarnings("unchecked") List<CaptureRequest.Key<?>> keys=(List<CaptureRequest.Key<?>>)p.getResult();
                for (CaptureRequest.Key<?> key : keys) if (LEGEND.equals(key.getName())) return;
                List<CaptureRequest.Key<?>> copy=new ArrayList<>(keys); copy.add(new CaptureRequest.Key<Byte>(LEGEND,Byte.class)); p.setResult(copy);
            }
        });
    }
    static void installLegend(ClassLoader loader, boolean nezha) {
        installLegendRequestKeys();
        // Hook construction before any Camera capability exists; no ART heap scan.
        XposedBridge.hookAllConstructors(XposedHelpers.findClass(nezha?"j9.e":"l9.h",loader),new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable()) return;
                int[] values=(int[])XposedHelpers.getObjectField(p.thisObject,"i");
                if (values != null) XposedHelpers.setObjectField(p.thisObject,"i",appendTag(values));
                ((ConcurrentHashMap<?,?>)XposedHelpers.getObjectField(p.thisObject,"j")).remove(LEGEND);
            }
        });
        if(nezha)return; // Original 17 Ultra owns its M3/M9 selector and labels.
        XposedHelpers.findAndHookConstructor("c6.g",loader,int.class,android.content.Context.class,List.class,boolean.class,new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                List<?> items=(List<?>)p.args[2]; List<String> values=new ArrayList<>();
                for(Object item:items)values.add((String)XposedHelpers.getObjectField(item,"r"));
                Object[] filtered=snapshot(items,(Integer)p.args[0],values); p.args[0]=filtered[1];p.args[2]=filtered[0];
                log("Legend private rows=M3,M9; selected="+p.args[0]);
            }
        });
    }
    static boolean missingLegendSession(int mode, boolean created, boolean departed, boolean sameManager, boolean hasLegend, boolean repairing) {
        return mode==256 && created && !departed && sameManager && !hasLegend && !repairing;
    }
    static void installNezhaSessionRepair(ClassLoader loader) {
        installLegendSessionRepair(loader, false);
    }
    static void installLegendSessionRepair(ClassLoader loader, boolean current) {
        // Original resetConfigs clears C1.b. Reapply the original selector only
        // for a previously registered, still active Legendary session owner.
        Map<Object,WeakReference<Object>> owners=Collections.synchronizedMap(new WeakHashMap<>());
        ThreadLocal<Boolean> repairing=new ThreadLocal<>();
        String cameraConfig = current ? "J0" : "K0";
        Object legendKey=XposedHelpers.getStaticObjectField(XposedHelpers.findClass(current ? "la.z0" : "ga.x0",loader),current ? "g0" : "f0");
        XposedHelpers.findAndHookMethod(current ? "com.android.camera.module.t" : "com.android.camera.module.r",loader,"updateSessionParams",XposedHelpers.findClass(current ? "m6.l" : "j6.k",loader),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !p.thisObject.getClass().getName().equals("com.android.camera.features.mode.legendary.LegendaryModule"))return;
                try {
                    Object config=XposedHelpers.getObjectField(XposedHelpers.callMethod(p.args[0],cameraConfig),"b");
                    owners.put(config,new WeakReference<>(p.thisObject));
                } catch(Throwable error){log("LEGEND_SESSION_REGISTER rejected: "+error);}
            }
        });
        XposedHelpers.findAndHookMethod(current ? "Eh.b" : "sh.b",loader,"a",XposedHelpers.findClass(current ? "Eh.c" : "sh.c",loader),XposedHelpers.findClass(current ? "n9.H1" : "j9.C1",loader),new XC_MethodHook(){
            int reports;
            @Override protected void beforeHookedMethod(MethodHookParam p){
                Object config=p.args[1];WeakReference<Object> ref=owners.get(config);Object module=ref==null?null:ref.get();
                if(module==null)return;
                try {
                    Object manager=XposedHelpers.getObjectField(module,"mCameraManager");
                    Object currentConfig=manager==null?null:XposedHelpers.getObjectField(XposedHelpers.callMethod(manager,cameraConfig),"b");
                    Map<?,?> values=(Map<?,?>)XposedHelpers.getObjectField(config,"b");
                    boolean present; synchronized(config){present=values.containsKey(legendKey);}
                    if(missingLegendSession((Integer)XposedHelpers.callMethod(module,"getModuleIndex"),
                            (Boolean)XposedHelpers.callMethod(module,"isCreated"),
                            (Boolean)XposedHelpers.callMethod(module,"isDeparted"),currentConfig==config,present,Boolean.TRUE.equals(repairing.get()))) {
                        // Run on the original builder's worker thread. The original
                        // method reads the current M3/M9 selector and session settings.
                        repairing.set(true);
                        try {XposedHelpers.callMethod(module,"updateSessionParams",manager);} finally {repairing.remove();}
                        synchronized(config){present=values.containsKey(legendKey);}
                        if(reports++<40)log("LEGEND_SESSION_REAPPLY original=true ready="+present);
                    } else if(reports++<40)log("LEGEND_SESSION_CHECK present="+present+" sameManager="+(currentConfig==config));
                } catch(Throwable error){if(reports++<40)log("LEGEND_SESSION_REAPPLY rejected: "+error);}
            }
        });
    }
    static void installLabels() {
        Map<Integer,String> labels=new HashMap<>();
        for(int id:new int[]{0x7f140b85,0x7f140ba1,0x7f140ba2,0x7f140c4c,0x7f14034f})labels.put(id,"徕卡一瞬");
        for(int id:new int[]{0x7f14091a,0x7f14091b,0x7f140924})labels.put(id,"M3");
        for(int id:new int[]{0x7f14091d,0x7f14091e,0x7f140925})labels.put(id,"M9");
        XposedHelpers.findAndHookMethod(Resources.class,"getText",int.class,new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                String value=labels.get((Integer)p.args[0]);
                if(value!=null && PACKAGE.equals(((Resources)p.thisObject).getResourcePackageName((Integer)p.args[0])))p.setResult(value);
            }
        });
    }
    public static final class Launch extends CameraStartup {}
    public static void main(String[] args) {
        String[] shortName={"xiaomi","17 Pro"},longName={"xiaomi","17 Ultra by Leica"};
        for(String id:Arrays.asList("1","6","12","17","18","19","20","22"))if(!id.equals(watermarkVariant(watermarkVariant(id,longName),shortName)))throw new AssertionError("Watermark style family");
        String[] physicalName=watermarkIdentity(new String[]{"XIAOMI","17 Ultra by Leica"},"Xiaomi 17 Pro","25098PN5AC");
        if(!"17 Pro".equals(physicalName[1]) || !"17 Ultra by Leica".equals(longName[1]) ||
                !"25098PN5AC".equals(watermarkIdentity(new String[]{"xiaomi","17 Ultra by Leica"},"","25098PN5AC")[1]) ||
                watermarkIdentity(new String[]{"xiaomi"},"Xiaomi 17 Pro","25098PN5AC").length!=1)
            throw new AssertionError("Native watermark model name must match physical Xiaomi 17 Pro");
        if(!"1".equals(watermarkVariant("104",shortName)) || !"104".equals(watermarkVariant("1",longName)) || !"111".equals(watermarkVariant("111",shortName)) || !"1".equals(watermarkVariant("1",new String[]{"xiaomi","1234567890"})) || !"104".equals(watermarkVariant("1",new String[]{"xiaomi","12345678901"})) || !"67".equals(watermarkVariant("67",longName)) || !"135".equals(watermarkVariant("135",longName)))throw new AssertionError("Native watermark family boundary and selection preservation");
        String logoDir="/data/user/0/com.android.camera/files/watermarks/leica/91";
        if(!nativeLogoProcessAllowed(PACKAGE,PACKAGE,NEZHA_CAMERA_SHA)||nativeLogoProcessAllowed(PACKAGE,PACKAGE+":remote",NEZHA_CAMERA_SHA)||nativeLogoProcessAllowed(PACKAGE,PACKAGE,APK_SHA))throw new AssertionError("Native watermark process and APK fingerprint scope");
        if(!nativeLogoIdentityTarget("Xiaomi","17 Ultra By Leica")||nativeLogoIdentityTarget("Xiaomi","17 Pro")||
                !nativeLogoTemplateParsable("pathType=fill;path=${logo}")||nativeLogoTemplateParsable("")||
                nativeLogoTemplateParsable("pathType=fill;broken")||nativeLogoTemplateParsable("pathType=fill;;path=${logo}")||
                !nativeLogoTarget("Xiaomi","17 Ultra By Leica","logo","logo","fill","${logo}",logoDir)||
                nativeLogoTarget("Redmi","17 Ultra By Leica","logo","logo","fill","${logo}",logoDir)||
                nativeLogoTarget("Xiaomi","17 Pro","logo","logo","fill","${logo}",logoDir)||
                nativeLogoTarget("Xiaomi","17 Ultra By Leica","body","logo","fill","${logo}",logoDir)||
                nativeLogoTarget("Xiaomi","17 Ultra By Leica","logo","date","fill","${logo}",logoDir)||
                nativeLogoTarget("Xiaomi","17 Ultra By Leica","logo","logo","direct","${logo}",logoDir)||
                nativeLogoTarget("Xiaomi","17 Ultra By Leica","logo","logo","fill","literal.webp",logoDir)||
                nativeLogoTarget("Xiaomi","17 Ultra By Leica","logo","logo","fill","${logo}","/data/user/0/com.android.camera/files/watermarks/leica/90"))throw new AssertionError("Native watermark logo row and exact-directory gates");
        String logoAsset="assets/cloud_watermark_material/17_ultra_by_leica/xiaomi_CCFFFFFF_shadow.webp";
        if(!logoAsset.equals(nativeLogoAssetEntry("Xiaomi","CCFFFFFF",true))||!"assets/cloud_watermark_material/17_ultra_by_leica/xiaomi_CCFFFFFF.webp".equals(nativeLogoAssetEntry("xiaomi","CCFFFFFF",false))||nativeLogoAssetEntry("redmi","CCFFFFFF",true)!=null||nativeLogoAssetEntry("xiaomi","../bad",true)!=null)throw new AssertionError("Native official watermark foreground/shadow asset names");
        byte[] logoBytes={1,2,3};String directLogo="pathType=direct;path=lcc17_xiaomi_CCFFFFFF_shadow.webp";
        if(!directLogo.equals(verifiedNativeLogoPath("lcc17_xiaomi_CCFFFFFF_shadow.webp",logoBytes,logoBytes,logoBytes))||
                verifiedNativeLogoPath("lcc17_xiaomi_CCFFFFFF_shadow.webp",logoBytes,logoBytes,new byte[]{1,2,4})!=null||
                verifiedNativeLogoPath("lcc17_xiaomi_CCFFFFFF_shadow.webp",logoBytes,new byte[]{1,2,4},logoBytes)!=null||
                verifiedNativeLogoPath("../lcc17_xiaomi_CCFFFFFF_shadow.webp",logoBytes,logoBytes,logoBytes)!=null||
                verifiedNativeLogoPath("lcc17_xiaomi_CCFFFFFF_shadow.webp",new byte[0],new byte[0],new byte[0])!=null)throw new AssertionError("Native watermark row path requires exact cache and vendor readback bytes");
        List<String> cloud=new ArrayList<>(Arrays.asList("1","3","1000"));
        if(!watermarkSupport(cloud,Arrays.asList("1","88","111")).equals(Arrays.asList("1","3","1000","88","111")) || cloud.size()!=3 || !watermarkSupport(Collections.emptyList(),Arrays.asList("88")).equals(Arrays.asList("88")) || !watermarkSupport(Arrays.asList("67"),Arrays.asList("67","91")).equals(Arrays.asList("67","91")) || !watermarkMenuId("67") || !watermarkMenuId("91") || !watermarkMenuId("103") || watermarkMenuId(null) || watermarkMenuId("leica"))throw new AssertionError("All numeric watermarks visible; current 67 and bundled 91 coexist");
        if (!momentReady("ready:123", 100, 115) || momentReady("ready:123",100,116) || momentReady("ready:123",101,100) || momentReady("ready:123",0,0) || momentReady("pending",100,100) || momentReady("ready:",100,100)) throw new AssertionError("Moment readiness/heartbeat");
        if(deliverableMode(231)!=256 || deliverableMode(168)!=256 || deliverableMode(256)!=256 || deliverableMode(163)!=163 || deliverableMode(167)!=167)throw new AssertionError("Removed MasterLive/AI navigation");
        if(physicalLensFeature("pandora")==null || physicalLensFeature("popsicle")==null || physicalLensFeature("pudding")==null || physicalLensFeature("myron")==null || physicalLensFeature("songyuan")==null || physicalLensFeature("unknown")!=null || physicalLensFeature(null)!=null || !nativePixelDevice("pandora") || !nativePixelDevice("popsicle") || nativePixelDevice("pudding") || nativePixelDevice("myron") || nativePixelDevice("songyuan"))throw new AssertionError("Physical standalone feature scope");
        if(!Arrays.equals(physicalModeStops(167,.7f,5f),new Float[]{.7f,1f,5f}) || !Arrays.equals(physicalModeStops(171,.6f,2.6f),new Float[]{1f,2.6f}))throw new AssertionError("Physical mode lens ratios");
        if(!Arrays.equals(lensStops(.7f,5f),new Float[]{.7f,1f,2f,5f,10f}))throw new AssertionError("HAL lens stops");
        String[] zoomDevices={"pandora","popsicle","myron","pudding"}; float[] nativeScales={5f,5f,5f,2.6f};
        Float[] legacyRear={.7f,1f,2f,3.2f,6.4f},legacyPro={.7f,1f,3.2f},legacyPortrait={1f,3.2f};
        for(int i=0;i<zoomDevices.length;i++) {
            String device=zoomDevices[i]; float nativeScale=nativeScales[i];
            if(nativeTeleScale(device)!=nativeScale||normalizeTeleScale(device,3.2f)!=nativeScale||
                    normalizeTeleScale(device,2.6f)!=2.6f||normalizeTeleScale(device,5f)!=5f||
                    normalizeTeleScale(device,2.8f)!=2.8f||
                    normalizeTeleScale(device,Float.intBitsToFloat(Float.floatToIntBits(3.2f)+1))!=Float.intBitsToFloat(Float.floatToIntBits(3.2f)+1))
                throw new AssertionError("Only exact source 3.2 HAL tele scale is normalized for "+device);
            if(!Arrays.equals(fallbackZoomStops(device,256,0,legacyRear),lensStops(.7f,nativeScale))||
                    !Arrays.equals(fallbackZoomStops(device,163,0,legacyRear),lensStops(.7f,nativeScale))||
                    !Arrays.equals(fallbackZoomStops(device,167,0,legacyPro),physicalModeStops(167,.7f,nativeScale))||
                    !Arrays.equals(fallbackZoomStops(device,171,0,legacyPortrait),new Float[]{1f,nativeScale}))
                throw new AssertionError("Exact Nezha rear zoom fallback arrays for "+device);
            if(fallbackZoomStops(device,256,1,legacyRear)!=null||
                    fallbackZoomStops(device,256,0,"not-a-float-array")!=null||
                    fallbackZoomStops(device,163,0,new Float[]{.7f,1f,2f,3.2f,5f})!=null||
                    fallbackZoomStops(device,167,0,new Float[]{.7f,1f,nativeScale})!=null||
                    fallbackZoomStops(device,171,0,new Float[]{1f,nativeScale})!=null||
                    fallbackZoomStops(device,174,0,legacyRear)!=null)
                throw new AssertionError("Zoom fallback preserves front, changed, already-correct, and untargeted entries for "+device);
        }
        if(nativeTeleScale("songyuan")!=null||nativeTeleScale("unknown")!=null||normalizeTeleScale("unknown",3.2f)!=3.2f||
                fallbackZoomStops("unknown",256,0,legacyRear)!=null)
            throw new AssertionError("Unknown devices retain source zoom values");
        try {lensStops(Float.NaN,5);throw new AssertionError("Invalid lens accepted");}catch(IllegalArgumentException expected){}
        if(!"nezha".equals(nezhaProperty("ro.product.device")) || !"LCC".equals(nezhaProperty("ro.theme_customize")) ||
                nezhaProperty("ro.product.marketname")!=null ||
                nezhaProperty("ro.product.vendor.device")!=null || nezhaProperty("ro.build.fingerprint")!=null || nezhaProperty("ro.product.device_for_attestation")!=null)throw new AssertionError("Scoped identity keys");
        if(originalEligible(163,0,0)||!originalEligible(167,0,0)||originalEligible(167,1,0)||originalEligible(167,0,1))throw new AssertionError("Style scope");
        List<Object> input=new ArrayList<>(Arrays.asList(new Object(),new Object(),new Object())); List<String> values=Arrays.asList("M3","unsupported","M9");
        for(int selected=0;selected<3;selected++) {
            Object[] s=snapshot(input,selected,values); List<?> rows=(List<?>)s[0];
            if(rows.size()!=2||rows.get(0)!=input.get(0)||rows.get(1)!=input.get(2)||(Integer)s[1]!=(selected==0?0:1))throw new AssertionError("Legend snapshot");
            input.add(new Object()); if(rows.size()!=2)throw new AssertionError("Shared rows"); input.remove(3);
        }
        int[] before={1,7}; int[] after=appendTag(before);
        for(int mode:new int[]{163,167,256})for(boolean created:new boolean[]{false,true})for(boolean departed:new boolean[]{false,true})for(boolean same:new boolean[]{false,true})for(boolean present:new boolean[]{false,true})for(boolean busy:new boolean[]{false,true}) {
            if(missingLegendSession(mode,created,departed,same,present,busy)!=(mode==256&&created&&!departed&&same&&!present&&!busy))throw new AssertionError("Legend session isolation/reentrancy");
        }
        if(before.length!=2||after.length!=3||Arrays.binarySearch(after,LEGEND_TAG)<0||appendTag(after)!=after)throw new AssertionError("Session keys");
        try {snapshot(input,-1,values);throw new AssertionError("Missing bounds");}catch(IllegalArgumentException expected){}
        String top="[193, 216, 216, 216, 237, 190, 214, 258, 199, 210, 226, 170, 223]";
        ArrayList<Integer> parsedTop=parsePixel167TopPreference(top);
        ArrayList<Integer> migrated=pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"default",false,top);
        String expectedTop="[193, 216, 216, 209, 237, 190, 214, 258, 199, 210, 226, 170, 223]";
        if(parsedTop==null||parsedTop.size()!=13||!expectedTop.equals(String.valueOf(migrated))||!top.equals("[193, 216, 216, 216, 237, 190, 214, 258, 199, 210, 226, 170, 223]")||
                pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"default",false,expectedTop)!=null)
            throw new AssertionError("Mode167 startup migration slot order, tail preservation and idempotence");
        if(pixel167StartupMigrationPlan(163,0,PIXEL_167_TOP_KEY,"default",false,top)!=null||
                pixel167StartupMigrationPlan(167,1,PIXEL_167_TOP_KEY,"default",false,top)!=null||
                pixel167StartupMigrationPlan(167,0,"pref_top_editor_key_163_0","default",false,top)!=null||
                pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"user",false,top)!=null||
                pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"default",true,top)!=null)
            throw new AssertionError("Mode/face/key/source/marker migration guards");
        if(parsePixel167TopPreference("193,216,216,216,237,190")!=null||
                parsePixel167TopPreference("[193, 216, 216, bad, 237, 190]")!=null||
                parsePixel167TopPreference("[193, 216, 216, +216, 237, 190]")!=null||
                parsePixel167TopPreference("[193, 216, 216, 0216, 237, 190]")!=null||
                parsePixel167TopPreference("[193, 216, 216, 1025, 237, 190]")!=null||
                pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"default",false,"[193,216,216,217,237,190]")!=null||
                pixel167StartupMigrationPlan(167,0,PIXEL_167_TOP_KEY,"default",false,"[193,216,216,216,237,190,209]")!=null)
            throw new AssertionError("Malformed, noncanonical, wrong-prefix or duplicate-pixel preference rejection");
        StringBuilder tooManyTop=new StringBuilder("[193,216,216,216,237,190");
        for(int i=6;i<PIXEL_167_TOP_MAX_ITEMS+1;i++)tooManyTop.append(",216");
        tooManyTop.append(']');
        if(parsePixel167TopPreference(tooManyTop.toString())!=null)
            throw new AssertionError("Top preference item-count bound");
        System.out.println("PASS: mode167-only Original; private M3/M9 identity and index; sorted idempotent session keys; original inputs preserved");
        System.out.println("PASS: mode167 startup preference migration; strict mode/face/key/source/marker and list guards; slot3 changed once; tail preserved");
    }
}
