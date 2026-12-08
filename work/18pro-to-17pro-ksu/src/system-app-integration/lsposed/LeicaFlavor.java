package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Intent;
import android.content.res.Resources;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CaptureRequest;
import android.os.Build;
import android.os.Bundle;
import android.util.SparseArray;
import java.io.FileInputStream;
import java.security.MessageDigest;
import java.lang.ref.WeakReference;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import de.robv.android.xposed.*;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/** App adaptation only; original algorithms and request mode values stay in the provider. */
public final class LeicaFlavor implements IXposedHookLoadPackage {
    static final String PACKAGE = "com.android.camera";
    static final String APK_SHA = "d378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7";
    static final String NEZHA_STOCK_CAMERA_SHA = "4637b77d5b365260f8089318179206d42d0ba842fb08109f203f1ea9d3908f63";
    static final String NEZHA_STOCK_EDITOR_SHA = "ea1cd5c1dd7a8fcbefe8512c1cc4bf8d214ce8ae8900798e5c3ebf1c7488e34c";
    static final String NEZHA_STOCK_FEATURE = "뾓뾟뾝뿞뾝뾙뿞뾔뾕뾆뾙뾓뾕뿞뾾뾕뾊뾘뾑";
    static final String HONGKONG = "쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠";
    static final String COMMON = "ꐵꐹꐻꑸꐻꐿꑸꐲꐳꐠꐿꐵꐳꑸꐵꐹꐻꐻꐹꐸꑸꐕꐹꐻꐻꐹꐸ";
    static final String LEGEND = "com.xiaomi.sessionparams.legendMode";
    static final int LEGEND_TAG = (int)2177564695L;
    static Object cameraFeature;
    static final Set<String> lensReports=ConcurrentHashMap.newKeySet();
    static final ThreadLocal<Deque<Object>> styleScopes = ThreadLocal.withInitial(ArrayDeque::new);
    static final ThreadLocal<Deque<Object>> watermarkFilterScopes = new ThreadLocal<>();
    static void log(String value) { android.util.Log.i("LeicaFlavor", value); }
    static boolean originalEligible(int mode, int facing, int variant) {
        return mode == 167 && facing == 0 && variant == 0;
    }
    static Object[] snapshot(List<?> items, int selected, List<String> values) {
        if (!values.equals(Arrays.asList("M3", "M10R", "M9")) && !values.equals(Arrays.asList("M3", "M9")))
            throw new IllegalArgumentException("Unexpected Legend rows: " + values);
        if (selected < 0 || selected >= values.size() || items.size() != values.size())
            throw new IllegalArgumentException("Invalid Legend index");
        String wanted = values.get(selected).equals("M10R") ? "M9" : values.get(selected);
        List<Object> result = new ArrayList<>(); int index = -1;
        for (int i = 0; i < items.size(); i++) if (!values.get(i).equals("M10R")) {
            if (values.get(i).equals(wanted)) index = result.size();
            result.add(items.get(i));
        }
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
        if ("nezha".equals(Build.DEVICE) && NEZHA_STOCK_EDITOR_SHA.equals(editorSha)) {
            log("GALLERY_ENTRY_STOCK_NATIVE sha=" + editorSha);
            try { GalleryMomentEntry.install(lp.classLoader); }
            catch(Throwable e){android.util.Log.i("LeicaGalleryEntry","provider_hook_failed="+e.getClass().getSimpleName());}
            return;
        }
        if (!"92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07".equals(editorSha)) {
            android.util.Log.i("LeicaGalleryEntry","identity_rejected"); log("GALLERY_ENTRY_REJECTED editor identity"); return;
        }
        MomentActivation.install(lp.classLoader);
        try { GalleryMomentEntry.install(lp.classLoader); }
        catch(Throwable e){android.util.Log.i("LeicaGalleryEntry","provider_hook_failed="+e.getClass().getSimpleName());}
    }

    @Override public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lp) throws Throwable {
        if ("com.miui.mediaeditor".equals(lp.packageName)) {
            installGalleryMomentEntry(lp); return;
        }
        if (!PACKAGE.equals(lp.packageName) || !PACKAGE.equals(lp.processName)) return;
        String actualSha=sha256(lp.appInfo.sourceDir);
        if ("nezha".equals(Build.DEVICE) && NEZHA_STOCK_CAMERA_SHA.equals(actualSha)) {
            XposedHelpers.findAndHookMethod(NEZHA_STOCK_FEATURE,lp.classLoader,"h5",XC_MethodReplacement.returnConstant(true));
            log("STOCK_NATIVE capability enabled; feature=" + NEZHA_STOCK_FEATURE + "; method=h5");
            return;
        }
        boolean nezha="a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0".equals(actualSha);
        // The root installer checks the camera ABI before installing this APK.
        // App SELinux cannot read private vendor libraries during bindApplication.
        if (!(APK_SHA.equals(actualSha)||nezha)) {
            log("REJECTED target identity"); return;
        }
        ClassLoader loader = lp.classLoader;
        if (nezha) {
            String physicalDevice=Build.DEVICE;
            String physicalModel=Build.MODEL;
            String physicalMarket=(String)XposedHelpers.callStaticMethod(XposedHelpers.findClass("android.os.SystemProperties",null),"get","ro.product.marketname",physicalModel);
            installNezhaIdentity();
            installNezhaWatermarks(loader,physicalMarket,physicalModel);
            CameraStartup.install(loader);
            RearMenu.install(loader,physicalDevice);
            installMomentReadiness(loader);
            installColorDiagnostics(loader);
            installNezhaUpdatePolicy(loader);
            installNezhaStandaloneLens(loader,physicalDevice);
            installNezhaLensScale(loader);
            installNezhaSessionRepair(loader);
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.masterlive.MasterLiveModuleEntry",loader,"support",XC_MethodReplacement.returnConstant(false));
            XposedHelpers.findAndHookMethod("com.android.camera.module.loader.base.StartControl",loader,"create",int.class,new XC_MethodHook(){
                @Override protected void beforeHookedMethod(MethodHookParam p){p.args[0]=deliverableMode((Integer)p.args[0]);log("MODE_REQUEST="+p.args[0]);}
            });
            XposedHelpers.findAndHookMethod("com.android.camera.Camera",loader,"onNewIntent",Intent.class,new XC_MethodHook(){
                @Override protected void afterHookedMethod(MethodHookParam p){log("NEW_INTENT moment="+((Intent)p.args[0]).getBooleanExtra("leica_original_moment",false));}
            });
            XposedHelpers.findAndHookMethod("com.android.camera.features.mode.legendary.LegendaryEnter",loader,"support",XC_MethodReplacement.returnConstant(true));
            installLegend(loader,true);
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
    static String physicalLensFeature(String device) {
        if("pandora".equals(device))return "粝粑粓糐粓粗糐粚粛粈粗粝粛糐粮粟粐粚粑粌粟";
        if("popsicle".equals(device))return "씛씗씕앖씕씑앖씜씝씎씑씛씝앖씨씗씈씋씑씛씔씝";
        if("pudding".equals(device))return "므믌믎뮍믎믊뮍믇믆믕믊므믆뮍믳믖믇믇믊믍믄";
        return null;
    }
    static void installNezhaStandaloneLens(ClassLoader loader,final String device) throws Exception {
        String name=physicalLensFeature(device);
        if(name==null){log("HAL_STANDALONE unchanged device="+device);return;}
        final Class<?> source=XposedHelpers.findClass("㼝㼑㼓㽐㼓㼗㽐㼚㼛㼈㼗㼝㼛㽐㼰㼛㼄㼖㼟",loader);
        final Object hardware=XposedHelpers.newInstance(XposedHelpers.findClass(name,loader));
        // The inherited source method also serves other feature instances.
        // Preserve their original result and delegate only the Nezha receiver.
        // Presence and Pro-mode eligibility must agree, or the original lens
        // component rejects Standalone and resets the selection back to wide.
        for(final String method:new String[]{"y5","I5"})XposedBridge.hookMethod(source.getMethod(method),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !source.isInstance(p.thisObject))return;
                Object original=p.getResult(),actual=XposedHelpers.callMethod(hardware,method);
                p.setResult(actual);
                if(lensReports.add("standalone:"+device+":"+method+":"+actual))log("HAL_STANDALONE device="+device+" capability="+method+" source="+original+" actual="+actual);
            }
        });
    }
    static void installNezhaLensScale(ClassLoader loader) {
        Class<?> feature=XposedHelpers.findClass("㼝㼑㼓㽐㼓㼗㽐㼚㼛㼈㼗㼝㼛㽐㼰㼛㼄㼖㼟",loader);
        Object hardware=XposedHelpers.newInstance(XposedHelpers.findClass("粝粑粓糐粓粗糐粚粛粈粗粝粛糐粮粟粐粚粑粌粟",loader));
        // Target has a fixed tele lens, not Nezha's motorized optical zoom range.
        for(String method:new String[]{"D4","J1","K0"})XposedHelpers.findAndHookMethod(feature,method,new XC_MethodReplacement(){
            @Override protected Object replaceHookedMethod(MethodHookParam p){return XposedHelpers.callMethod(hardware,method);}
        });
        // Read the existing capability registry, not the source phone's preset zoom values.
        for(String method:new String[]{"A1","C1","x1","y0","v1"}) XposedHelpers.findAndHookMethod(feature,method,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !(p.getResult() instanceof SparseArray))return;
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
                    Float[] stops=lensStops(u,t);
                    @SuppressWarnings("unchecked") SparseArray<Object> table=((SparseArray<Object>)p.getResult()).clone();
                    // Legendary shares the rear-photo zoom UI table (163).
                    for(int mode:new int[]{256,163,167,171}) {
                        Float[] values=(mode==167 || mode==171)?physicalModeStops(mode,u,t):stops;
                        if(method.equals("y0") || method.equals("v1"))table.put(mode,values);
                        else {
                            @SuppressWarnings("unchecked") SparseArray<Float[]> existing=(SparseArray<Float[]>)table.get(mode);
                            SparseArray<Float[]> rear=existing==null?new SparseArray<>():existing.clone();
                            rear.put(0,values);table.put(mode,rear);
                        }
                    }
                    p.setResult(table);
                    if(lensReports.add(method+":"+u+":"+t))log("HAL_LENS_SCALE "+method+" ultra="+ultraId+":"+u+" tele="+teleId+":"+t+" auxiliary="+auxiliaryId+" standalone="+standaloneId+" stops="+Arrays.toString(stops)+" pro="+Arrays.toString(physicalModeStops(167,u,t))+" portrait="+Arrays.toString(physicalModeStops(171,u,t)));
                } catch(Throwable error){log("HAL_LENS_SCALE rejected: "+error);}
            }
        });
    }
    static int deliverableMode(int mode) { return mode==231 ? 256 : mode; }
    static void installNezhaUpdatePolicy(ClassLoader loader) {
        // Exact APK SHA is checked above; both startup and settings use this checker.
        XposedHelpers.findAndHookMethod("rr.i",loader,"a",android.app.Application.class,
            XposedHelpers.findClass("rr.a",loader),XposedHelpers.findClass("androidx.fragment.app.FragmentManager",loader),
            String.class,XposedHelpers.findClass("tr.c$a",loader),XC_MethodReplacement.returnConstant(null));
        XposedHelpers.findAndHookMethod("rr.i",loader,"c",android.app.Application.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(!p.hasThrowable() && p.getResult()!=null)XposedHelpers.callMethod(p.getResult(),"f0",false);
            }
        });
        log("NEZHA_UPDATE_DISABLED startup/settings check; upgrade preference hidden");
    }
    static String[] watermarkIdentity(String[] original, String market, String model) {
        if (original == null || original.length < 2) return original;
        String name=market == null ? "" : market.trim();
        if(name.isEmpty())name=model == null ? "" : model.trim();
        if(name.isEmpty())return original;
        String logo=original[0];
        if(logo!=null && name.regionMatches(true,0,logo+" ",0,logo.length()+1))name=name.substring(logo.length()+1).trim();
        if(name.isEmpty())return original;
        String[] copy=original.clone(); copy[1]=name; return copy;
    }
    static String watermarkVariant(String id,String[] identity) {
        if(identity==null || identity.length<2 || identity[0]==null || identity[1]==null)return id;
        List<String> shortIds=Arrays.asList("1","6","12","17","18","19","20","22");
        List<String> longIds=Arrays.asList("104","107","103","95","96","97","98","99");
        boolean longName=(identity[0]+" "+identity[1]).length()>17;
        int index=(longName?shortIds:longIds).indexOf(id);
        return index<0?id:(longName?longIds:shortIds).get(index);
    }
    static List<String> watermarkSupport(List<String> cloud,Collection<String> bundled) {
        LinkedHashSet<String> ids=new LinkedHashSet<>(cloud); ids.addAll(bundled); return new ArrayList<>(ids);
    }
    static void installNezhaWatermarks(ClassLoader loader,final String market,final String model) {
        XposedHelpers.findAndHookMethod("Je.b",loader,"v",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(!p.hasThrowable() && p.getResult() instanceof String[])p.setResult(watermarkIdentity((String[])p.getResult(),market,model));
            }
        });
        // The cloud list describes the physical phone, whereas this exact Camera
        // bundles LCC templates too. Keep local candidates; original filters still run.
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
        // Original filtering deletes template folders but only versions the asset cache.
        // Recopy once when the rendering identity changes; preserve userData and choices.
        final String schema="3:"+market+":"+model+":LCC";
        XposedHelpers.findAndHookMethod("S8.a",loader,"k",android.content.Context.class,java.io.File.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){
                android.content.Context c=(android.content.Context)p.args[0];
                java.io.File dir=(java.io.File)p.args[1];
                if(!new java.io.File(c.getFilesDir(),"watermarks").equals(dir))return;
                android.content.SharedPreferences state=c.getSharedPreferences("leica_watermark_compat",0);
                if(schema.equals(state.getString("identity","")))return;
                android.content.SharedPreferences prefs=c.getSharedPreferences("watermark_setting",0);
                String selected=prefs.getString("current_watermark","");
                String[] identity=watermarkIdentity((String[])XposedHelpers.callMethod(XposedHelpers.getStaticObjectField(XposedHelpers.findClass("Je.b$b",loader),"a"),"v"),market,model);
                if(!prefs.edit().remove("supported_watermark_list").putString("current_watermark",watermarkVariant(selected,identity)).commit()){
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
        log("WATERMARK_IDENTITY physical="+market+"; original template filters retained");
    }
    static String nezhaProperty(String key) {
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
    static void installLegend(ClassLoader loader, boolean nezha) {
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
        // Original resetConfigs clears C1.b. Reapply the original selector only
        // for a previously registered, still active Legendary session owner.
        Map<Object,WeakReference<Object>> owners=Collections.synchronizedMap(new WeakHashMap<>());
        ThreadLocal<Boolean> repairing=new ThreadLocal<>();
        Object legendKey=XposedHelpers.getStaticObjectField(XposedHelpers.findClass("ga.x0",loader),"f0");
        XposedHelpers.findAndHookMethod("com.android.camera.module.r",loader,"updateSessionParams",XposedHelpers.findClass("j6.k",loader),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable() || !p.thisObject.getClass().getName().equals("com.android.camera.features.mode.legendary.LegendaryModule"))return;
                try {
                    Object config=XposedHelpers.getObjectField(XposedHelpers.callMethod(p.args[0],"K0"),"b");
                    owners.put(config,new WeakReference<>(p.thisObject));
                } catch(Throwable error){log("LEGEND_SESSION_REGISTER rejected: "+error);}
            }
        });
        XposedHelpers.findAndHookMethod("sh.b",loader,"a",XposedHelpers.findClass("sh.c",loader),XposedHelpers.findClass("j9.C1",loader),new XC_MethodHook(){
            int reports;
            @Override protected void beforeHookedMethod(MethodHookParam p){
                Object config=p.args[1];WeakReference<Object> ref=owners.get(config);Object module=ref==null?null:ref.get();
                if(module==null)return;
                try {
                    Object manager=XposedHelpers.getObjectField(module,"mCameraManager");
                    Object current=manager==null?null:XposedHelpers.getObjectField(XposedHelpers.callMethod(manager,"K0"),"b");
                    Map<?,?> values=(Map<?,?>)XposedHelpers.getObjectField(config,"b");
                    boolean present; synchronized(config){present=values.containsKey(legendKey);}
                    if(missingLegendSession((Integer)XposedHelpers.callMethod(module,"getModuleIndex"),
                            (Boolean)XposedHelpers.callMethod(module,"isCreated"),
                            (Boolean)XposedHelpers.callMethod(module,"isDeparted"),current==config,present,Boolean.TRUE.equals(repairing.get()))) {
                        // Run on the original builder's worker thread. The original
                        // method reads the current M3/M9 selector and session settings.
                        repairing.set(true);
                        try {XposedHelpers.callMethod(module,"updateSessionParams",manager);} finally {repairing.remove();}
                        synchronized(config){present=values.containsKey(legendKey);}
                        if(reports++<40)log("LEGEND_SESSION_REAPPLY original=true ready="+present);
                    } else if(reports++<40)log("LEGEND_SESSION_CHECK present="+present+" sameManager="+(current==config));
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
        RearMenu.check();
        String[] wm={"xiaomi","17 Ultra by Leica","extra"};
        String[] physical=watermarkIdentity(wm,"Xiaomi 17 Pro Max","2509");
        if(physical==wm || !Arrays.equals(physical,new String[]{"xiaomi","17 Pro Max","extra"}) || !"17 Ultra by Leica".equals(wm[1]))throw new AssertionError("Watermark physical identity/copy");
        if(!"17 Pro".equals(watermarkIdentity(wm," Xiaomi 17 Pro ","x")[1]) || !"2509".equals(watermarkIdentity(wm,"","2509")[1]) || watermarkIdentity(wm,"","")!=wm || watermarkIdentity(new String[]{"xiaomi"},"Xiaomi 17 Pro","x").length!=1)throw new AssertionError("Watermark fallback/bounds");
        String[] shortName={"xiaomi","17 Pro"},longName={"xiaomi","17 Ultra by Leica"};
        for(String id:Arrays.asList("1","6","12","17","18","19","20","22"))if(!id.equals(watermarkVariant(watermarkVariant(id,longName),shortName)))throw new AssertionError("Watermark style family");
        if(!"1".equals(watermarkVariant("104",shortName)) || !"104".equals(watermarkVariant("1",longName)) || !"111".equals(watermarkVariant("111",shortName)) || !"1".equals(watermarkVariant("1",new String[]{"xiaomi","1234567890"})))throw new AssertionError("Watermark length boundary");
        List<String> cloud=new ArrayList<>(Arrays.asList("1","3","1000"));
        if(!watermarkSupport(cloud,Arrays.asList("1","88","111")).equals(Arrays.asList("1","3","1000","88","111")) || cloud.size()!=3 || !watermarkSupport(Collections.emptyList(),Arrays.asList("88")).equals(Arrays.asList("88")))throw new AssertionError("Bundled watermarks survive cloud refresh; cloud additions and input retained");
        if (!momentReady("ready:123", 100, 115) || momentReady("ready:123",100,116) || momentReady("ready:123",101,100) || momentReady("ready:123",0,0) || momentReady("pending",100,100) || momentReady("ready:",100,100)) throw new AssertionError("Moment readiness/heartbeat");
        if(deliverableMode(231)!=256 || deliverableMode(256)!=256 || deliverableMode(163)!=163 || deliverableMode(167)!=167)throw new AssertionError("Removed MasterLive navigation");
        if(physicalLensFeature("pandora")==null || physicalLensFeature("popsicle")==null || physicalLensFeature("pudding")==null || physicalLensFeature("unknown")!=null || physicalLensFeature(null)!=null)throw new AssertionError("Physical standalone feature scope");
        if(!Arrays.equals(physicalModeStops(167,.7f,5f),new Float[]{.7f,1f,5f}) || !Arrays.equals(physicalModeStops(171,.6f,2.6f),new Float[]{1f,2.6f}))throw new AssertionError("Physical mode lens ratios");
        if(!Arrays.equals(lensStops(.7f,5f),new Float[]{.7f,1f,2f,5f,10f}))throw new AssertionError("HAL lens stops");
        try {lensStops(Float.NaN,5);throw new AssertionError("Invalid lens accepted");}catch(IllegalArgumentException expected){}
        if(!"nezha".equals(nezhaProperty("ro.product.device")) || !"LCC".equals(nezhaProperty("ro.theme_customize")) || nezhaProperty("ro.product.vendor.device")!=null || nezhaProperty("ro.build.fingerprint")!=null || nezhaProperty("ro.product.device_for_attestation")!=null)throw new AssertionError("Scoped identity keys");
        if(originalEligible(163,0,0)||!originalEligible(167,0,0)||originalEligible(167,1,0)||originalEligible(167,0,1))throw new AssertionError("Style scope");
        List<Object> input=new ArrayList<>(Arrays.asList(new Object(),new Object(),new Object())); List<String> values=Arrays.asList("M3","M10R","M9");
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
        System.out.println("PASS: mode167-only Original; private M3/M9 identity and index; sorted idempotent session keys; original inputs preserved");
    }
}
