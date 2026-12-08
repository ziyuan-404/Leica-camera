package com.kobbin.leicaflavor;

import android.os.Bundle;
import de.robv.android.xposed.*;

/** Official provider contract only; never alters photo eligibility or upload data. */
final class GalleryMomentEntry {
    private static int reports, suppressed;
    private static long windowStart;
    static String callerKind(Object caller) {
        return caller==null?"none":"com.miui.gallery".equals(caller)?"gallery":
                "com.miui.mediaeditor".equals(caller)?"editor":"other";
    }
    static String schemeKind(String scheme) {
        return scheme==null?"none":"content".equals(scheme)?"content":"file".equals(scheme)?"file":"other";
    }
    static String key(String method) {
        if ("method_is_device_support_capabilities".equals(method)) return "method_is_legend_available";
        if ("method_is_legend_available".equals(method)) return "key_common_is_available";
        return null;
    }
    private static Bundle galleryReadyProbe(int callingUid,int providerPid) {
        if(!galleryReadyCallerAllowed(callingUid))return null;
        Bundle result=new Bundle();
        result.putBoolean("leica_gallery_ready",true);
        result.putInt("provider_pid",providerPid);
        return result;
    }
    private static boolean galleryReadyCallerAllowed(int callingUid) {
        return callingUid==0;
    }
    static void install(ClassLoader loader) {
        EditorTaskHistory.install(loader);
        XposedBridge.hookAllMethods(android.app.Activity.class,"onResume",new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if(!p.thisObject.getClass().getName().equals("com.miui.mediaeditor.legendary.LegendaryActivity"))return;
                try {
                    android.content.Intent intent=((android.app.Activity)p.thisObject).getIntent();
                    android.net.Uri data=intent==null?null:intent.getData();
                    report("legend_activity_resume","instance="+System.identityHashCode(p.thisObject)
                        +" dataPresent="+(data!=null)+" scheme="+schemeKind(data==null?null:data.getScheme())
                        +" readGrant="+(intent!=null&&(intent.getFlags()&1)!=0));
                }catch(Throwable e){report("legend_activity_resume","unavailable="+e.getClass().getSimpleName());}
            }
        });
        XposedHelpers.findAndHookMethod("com.miui.mediaeditor.provider.MediaEditorProviderForGallery",loader,
                "call",String.class,String.class,Bundle.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if("leica_camera_gallery_ready_v1".equals((String)p.args[0])) {
                    p.setResult(galleryReadyProbe(android.os.Binder.getCallingUid(),android.os.Process.myPid()));
                    return;
                }
                if(key((String)p.args[0])!=null)report((String)p.args[0],"phase=request thread="+Thread.currentThread().getId());
            }
            @Override protected void afterHookedMethod(MethodHookParam p) {
                String method=(String)p.args[0], key=key(method);
                if(key==null)return;
                Object caller;
                try { caller=XposedHelpers.callMethod(p.thisObject,"getCallingPackage"); }
                catch(Throwable e){report(method,"caller_unavailable="+e.getClass().getSimpleName());return;}
                if(!"com.miui.gallery".equals(caller)){report(method,"caller="+callerKind(caller)+" adapted=false");return;}
                if(p.hasThrowable()) {report(method,"provider_exception="+p.getThrowable().getClass().getSimpleName());return;}
                if(!(p.getResult() instanceof Bundle)){report(method,"bundle_missing");return;}
                Bundle result=(Bundle)p.getResult();
                // The signed provider's cases 19 and 3 define these keys. A missing
                // key indicates a changed API; retain that result for diagnosis.
                if(!result.containsKey(key)){report(method,"contract_key_missing");return;}
                Object value=result.get(key);
                if(!(value instanceof Boolean)){report(method,"contract_type_mismatch adapted=false");return;}
                boolean before=(Boolean)value;
                result.putBoolean(key,true);
                report(method,"phase=result caller=gallery original="+before+" adapted=true thread="+Thread.currentThread().getId());
            }
        });
        android.util.Log.i("LeicaGalleryEntry","provider_hook_installed");
    }
    private static synchronized void report(String method,String state) {
        long now=android.os.SystemClock.elapsedRealtime();
        if(now-windowStart>=60000||windowStart==0){
            if(suppressed>0)android.util.Log.i("LeicaGalleryEntry","rate_limit suppressed="+suppressed);
            windowStart=now;reports=0;suppressed=0;
        }
        if(reports++<60)android.util.Log.i("LeicaGalleryEntry",method+" "+state+" elapsedMs="+now);
        else suppressed++;
    }
    public static void main(String[] args) {
        if(!"method_is_legend_available".equals(key("method_is_device_support_capabilities"))
                || !"key_common_is_available".equals(key("method_is_legend_available"))
                || !"other".equals(callerKind("PRIVATE_CALLER")) || !"other".equals(schemeKind("PRIVATE_SCHEME"))
                || key("method_is_xm_legend_available")!=null || key(null)!=null || key("")!=null)
            throw new AssertionError("Gallery provider contract whitelist");
        if(!galleryReadyCallerAllowed(0)||galleryReadyCallerAllowed(1000)||galleryReadyCallerAllowed(2000))
            throw new AssertionError("non-root Gallery readiness must fail closed");
        System.out.println("Gallery provider contract and root-only caller gate checks passed");
    }
}
