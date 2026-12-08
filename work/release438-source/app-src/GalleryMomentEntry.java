package com.kobbin.leicaflavor;

import android.app.Activity;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.widget.Toast;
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
    private static boolean moduleBlocked() {
        try {
            return "blocked".equals(XposedHelpers.callStaticMethod(
                    XposedHelpers.findClass("android.os.SystemProperties", null),
                    "get", "sys.leica_camera.guard", ""));
        } catch (Throwable unavailable) {
            return false;
        }
    }
    private static boolean protectedMode(String mode) {
        return "M3".equals(mode) || "M9".equals(mode) || "M10R".equals(mode);
    }
    private static boolean protectedDescriptor(Object descriptor) {
        if (descriptor == null) return false;
        Object value = XposedHelpers.getObjectField(descriptor, "b");
        return value instanceof Enum && protectedMode(((Enum<?>) value).name());
    }
    static void installEnhancementHooks(ClassLoader loader) {
        installEnhancementHooks(loader, false);
    }
    static void installEnhancementHooks(ClassLoader loader, boolean current) {
        Class<?> manager = XposedHelpers.findClass(current ? "sv.q" : "rv.r", loader);
        Class<?> result = XposedHelpers.findClass("com.miui.mediaeditor.legendary.entity.BizRenderResult", loader);
        XposedHelpers.findAndHookMethod("com.miui.mediaeditor.legendary.LegendaryActivity$b", loader, "h",
                new XC_MethodHook() {
                    @Override protected void beforeHookedMethod(MethodHookParam p) {
                        if (!moduleBlocked()) return;
                        Activity activity = (Activity) XposedHelpers.getObjectField(p.thisObject, "a");
                        Object viewModel = XposedHelpers.callMethod(activity, "y0");
                        if (!protectedDescriptor(XposedHelpers.callMethod(viewModel, "n0"))) return;
                        p.setResult(null);
                        Toast.makeText(activity, "模块状态校验失败，请重新安装正式包并重启", Toast.LENGTH_SHORT).show();
                    }
                });
        XposedHelpers.findAndHookMethod(manager, "J", manager, Uri.class, Bitmap.class,
                XposedHelpers.findClass(current ? "uv.i" : "tv.i", loader), result,
                XposedHelpers.findClass("com.miui.gallery.editor.photo.app.a", loader),
                XposedHelpers.findClass(current ? "mv.c0" : "lv.h0", loader), String.class, String.class, boolean.class, int.class,
                new XC_MethodHook() {
                    @Override protected void beforeHookedMethod(MethodHookParam p) {
                        if (!moduleBlocked()) return;
                        Object descriptor = ((Integer) p.args[10] & 32) == 0 ? p.args[6] : null;
                        if (descriptor == null && p.args[5] != null) {
                            Object editor = p.args[5];
                            Object metadata = XposedHelpers.callMethod(editor, "m");
                            String style = null;
                            try {
                                Object photo = XposedHelpers.callMethod(editor, "p");
                                Object parsed = XposedHelpers.getObjectField(photo, "l");
                                style = (String) XposedHelpers.getObjectField(parsed, "e");
                            } catch (Throwable unavailable) {}
                            Class<?> parser = XposedHelpers.findClass(current ? "mv.i0" : "lv.n0", loader);
                            descriptor = XposedHelpers.callStaticMethod(parser, "b", style, metadata);
                            if (descriptor == null && metadata != null) descriptor = XposedHelpers.callStaticMethod(parser, "a", metadata);
                        }
                        if (!protectedDescriptor(descriptor)) return;
                        p.setResult(XposedHelpers.getStaticObjectField(
                                XposedHelpers.findClass(current ? "sv.q$a$b" : "rv.r$a$b", loader), "a"));
                        LeicaFlavor.log("GALLERY_ENHANCEMENT_BLOCKED module integrity");
                    }
                });
        XposedBridge.hookAllMethods(manager, "d", new XC_MethodHook() {
            int count;
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (count++ >= 120) return;
                Object result = p.getResult();
                Log.i("LeicaColorDiag", "COLOR_ENHANCE_QUEUE timeMs=" + System.currentTimeMillis()
                        + " failed=" + p.hasThrowable() + " resultClass="
                        + (result == null ? "null" : result.getClass().getName()));
            }
        });
        LeicaFlavor.log("GALLERY_ENHANCEMENT_HOOKS_READY");
    }
    static void install(ClassLoader loader) {
        install(loader, false);
    }
    static void install(ClassLoader loader, boolean current) {
        EditorTaskHistory.install(loader, current);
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
        if (!protectedMode("M3") || !protectedMode("M9") || !protectedMode("M10R")
                || protectedMode("M10") || protectedMode(null))
            throw new AssertionError("Module integrity gate mode whitelist");
        System.out.println("Gallery provider, root-only readiness, and integrity gate mode checks passed");
    }
}
