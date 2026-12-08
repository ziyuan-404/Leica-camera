package com.kobbin.leicaflavor;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.text.InputType;
import android.view.Gravity;
import android.view.Window;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Base64;
import java.util.Collections;
import java.util.Set;
import java.util.WeakHashMap;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import de.robv.android.xposed.*;

final class MomentActivation {
    private static final String STORE="leica_moment_grant", KEY="leica_moment_grant_v1";
    private static final Set<Activity> shown=Collections.newSetFromMap(new WeakHashMap<Activity,Boolean>());
    static boolean blocked() {
        try { return "blocked".equals(XposedHelpers.callStaticMethod(
                XposedHelpers.findClass("android.os.SystemProperties",null),"get","sys.leica_camera.guard","")); }
        catch(Throwable e) { return false; }
    }
    private static SecretKey key() throws Exception {return key(KEY);}
    private static SecretKey key(String alias) throws Exception {
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");store.load(null);
        if(store.containsAlias(alias))return (SecretKey)store.getKey(alias,null);
        KeyGenerator generator=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }
    static boolean allowed(Context context) {
        if(blocked())return false;
        try {
            String saved=context.getSharedPreferences(STORE,0).getString("grant",null);
            if(saved==null)return false;
            String[] parts=saved.split("\\.",2);
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.getDecoder().decode(parts[0])));
            String[] grant=new String(cipher.doFinal(Base64.getDecoder().decode(parts[1])),StandardCharsets.UTF_8).split("\n",2);
            return MomentLicense.remembered(grant[1],MomentLicenseKey.VALUE,Long.parseLong(grant[0]),System.currentTimeMillis()/1000);
        }catch(Exception e){return false;}
    }
    private static void remember(Context context,String code) throws Exception {
        long now=System.currentTimeMillis()/1000;
        MomentLicense.activate(code,MomentLicenseKey.VALUE,now);
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());
        byte[] encrypted=cipher.doFinal((now+"\n"+code.trim()).getBytes(StandardCharsets.UTF_8));
        String saved=Base64.getEncoder().encodeToString(cipher.getIV())+"."+Base64.getEncoder().encodeToString(encrypted);
        if(!context.getSharedPreferences(STORE,0).edit().putString("grant",saved).commit())throw new Exception("授权保存失败，请重试");
    }
    private static String mode(Object vm) {
        try {
            Object descriptor=XposedHelpers.callMethod(vm,"n0");
            Object value=XposedHelpers.getObjectField(descriptor,"b");
            return value instanceof Enum?((Enum<?>)value).name():"";
        }catch(Throwable e){return "";}
    }
    private static boolean target(Object vm){String mode=mode(vm);return "M3".equals(mode)||"M9".equals(mode)||"M10R".equals(mode);}
    private static final String TRIAL_KEY="leica_moment_trial_v1";
    private static MomentTrial trial;
    private static boolean trialFailed;
    private static final ThreadLocal<String> processing=new ThreadLocal<>();
    private static final java.util.Map<String,Boolean> early=new java.util.LinkedHashMap<>();
    private static Context app(){return (Context)XposedHelpers.callStaticMethod(
        XposedHelpers.findClass("android.app.ActivityThread",null),"currentApplication");}
    private static synchronized MomentTrial trial(Context c) throws Exception {
        if(trialFailed)throw new Exception("免费额度记录不可用");
        if(trial!=null)return trial;
        try {
            KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
            String saved=c.getSharedPreferences(STORE,0).getString("trial",null);
            if(saved==null){
                if(ks.containsAlias(TRIAL_KEY))throw new Exception("额度记录缺失");
                trial=new MomentTrial();saveTrial(c);return trial;
            }
            if(!ks.containsAlias(TRIAL_KEY))throw new Exception("额度密钥缺失");
            String[] parts=saved.split("\\.",2);
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,key(TRIAL_KEY),new GCMParameterSpec(128,Base64.getDecoder().decode(parts[0])));
            cipher.updateAAD(TRIAL_KEY.getBytes(StandardCharsets.UTF_8));
            trial=MomentTrial.decode(new String(cipher.doFinal(Base64.getDecoder().decode(parts[1])),StandardCharsets.UTF_8));
            return trial;
        }catch(Exception e){trialFailed=true;throw e;}
    }
    private static void saveTrial(Context c) throws Exception {
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key(TRIAL_KEY));
        cipher.updateAAD(TRIAL_KEY.getBytes(StandardCharsets.UTF_8));
        String saved=Base64.getEncoder().encodeToString(cipher.getIV())+"."+Base64.getEncoder().encodeToString(
            cipher.doFinal(trial.encode().getBytes(StandardCharsets.UTF_8)));
        if(!c.getSharedPreferences(STORE,0).edit().putString("trial",saved).commit()){trialFailed=true;throw new Exception("免费额度保存失败");}
    }
    private static synchronized boolean free(Context c){
        if(blocked()||c==null)return false;
        try{return trial(c).remaining()>0;}catch(Exception e){LeicaFlavor.log("MOMENT_TRIAL state unavailable");return false;}
    }
    private static synchronized void completed(String id,boolean success){
        Context c=app();if(c==null||id==null||(trial==null&&allowed(c)))return;
        try{
            MomentTrial t=trial(c);
            if(t.finish(id,success)){saveTrial(c);LeicaFlavor.log("MOMENT_TRIAL terminal success="+success+" used="+t.used+" pending="+t.pending.size());}
            else {early.put(id,success);if(early.size()>32)early.remove(early.keySet().iterator().next());}
        }catch(Exception e){trialFailed=true;LeicaFlavor.log("MOMENT_TRIAL terminal persistence failed");}
    }
    static void install(ClassLoader loader) {
        Class<?> manager=XposedHelpers.findClass("rv.r",loader);
        Class<?> result=XposedHelpers.findClass("com.miui.mediaeditor.legendary.entity.BizRenderResult",loader);
        Class<?> success=XposedHelpers.findClass("com.miui.mediaeditor.legendary.entity.BizRenderResult$Success",loader);
        Class<?> saved=XposedHelpers.findClass("com.miui.mediaeditor.legendary.entity.LegendSaveResult",loader);
        // Scope the official save coroutine constructor: only reached after processing success
        // passed the manager's cancellation and late-callback checks; saving has not started.
        XposedHelpers.findAndHookMethod(manager,"a",result,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p){processing.set((String)XposedHelpers.getStaticObjectField(manager,"E"));}
            @Override protected void afterHookedMethod(MethodHookParam p){processing.remove();}
        });
        XposedBridge.hookAllConstructors(XposedHelpers.findClass("rv.m0",loader),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                String id=processing.get();if(!p.hasThrowable()&&id!=null)completed(id,true);
            }
        });
        // Shared manager publication occurs after canceled/late-result checks and real saving.
        XposedHelpers.findAndHookMethod(manager,"C",result,String.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable())return;
                Object status=p.args[0];String name=status.getClass().getSimpleName();
                if(success.isInstance(status)){
                    if(saved.isInstance(XposedHelpers.getObjectField(status,"a")))completed((String)p.args[1],true);
                }else if("Cancel".equals(name)||"Error".equals(name)||"Reset".equals(name))completed((String)p.args[1],false);
            }
        });
        XposedHelpers.findAndHookMethod(manager,"h",manager,android.net.Uri.class,String.class,int.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p) throws Throwable {
                if(p.hasThrowable())return;
                synchronized(MomentActivation.class){
                    if(trial==null){Context c=app();if(c==null||allowed(c))return;trial(c);}
                    Set<?> canceled=(Set<?>)XposedHelpers.getStaticObjectField(manager,"y");
                    for(String id:new java.util.ArrayList<>(trial.pending))if(canceled.contains(id))completed(id,false);
                }
            }
        });
        XposedHelpers.findAndHookMethod("com.miui.mediaeditor.legendary.LegendaryActivity$b",loader,"h",new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                Activity activity=(Activity)XposedHelpers.getObjectField(p.thisObject,"a");
                Object vm=XposedHelpers.callMethod(activity,"y0");
                if(!target(vm)||allowed(activity)||free(activity))return;
                p.setResult(null);
                synchronized(MomentActivation.class){
                    if(!blocked()&&!trialFailed&&trial!=null&&trial.used<3){
                        android.widget.Toast.makeText(activity,"免费增强任务处理中，请等待完成或取消后重试",0).show();return;
                    }
                }
                prompt(activity,()->{
                    try { if(!activity.isFinishing()&&!activity.isDestroyed())XposedBridge.invokeOriginalMethod(p.method,p.thisObject,p.args); }
                    catch(Throwable e){android.widget.Toast.makeText(activity,"已激活，请重新点击效果增强",0).show();}
                });
            }
        });
        XposedHelpers.findAndHookMethod(manager,"J",manager,android.net.Uri.class,Bitmap.class,
            XposedHelpers.findClass("tv.i",loader),result,XposedHelpers.findClass("com.miui.gallery.editor.photo.app.a",loader),
            XposedHelpers.findClass("lv.h0",loader),String.class,String.class,boolean.class,int.class,new XC_MethodHook(){
            @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                Context c=app();if(c!=null&&allowed(c))return;
                int mask=(Integer)p.args[10];String existing=(mask&64)==0?(String)p.args[7]:null;
                Object descriptor=(mask&32)==0?p.args[6]:null;
                String type="";
                synchronized(MomentActivation.class){if(c!=null){try{type=trial(c).modes.get(existing);}catch(Exception e){trialFailed=true;}}}
                if(type==null||type.isEmpty()){
                    if(descriptor==null&&p.args[5]!=null){
                        Object editor=p.args[5],metadata=XposedHelpers.callMethod(editor,"m");String style=null;
                        try{Object photo=XposedHelpers.callMethod(editor,"p");Object parsed=XposedHelpers.getObjectField(photo,"l");style=(String)XposedHelpers.getObjectField(parsed,"e");}catch(Throwable ignored){}
                        Class<?> parser=XposedHelpers.findClass("lv.n0",loader);
                        descriptor=XposedHelpers.callStaticMethod(parser,"b",style,metadata);
                        if(descriptor==null)descriptor=XposedHelpers.callStaticMethod(parser,"a",metadata);
                    }
                    if(descriptor!=null)type=((Enum<?>)XposedHelpers.getObjectField(descriptor,"b")).name();
                }
                if(!"M3".equals(type)&&!"M9".equals(type)&&!"M10R".equals(type))return;
                synchronized(MomentActivation.class){
                    if(!blocked()&&c!=null){
                        try{
                            MomentTrial t=trial(c);
                            if(existing!=null&&(t.pending.contains(existing)||t.finished.contains(existing)))return;
                            String reservation="reserve_"+java.util.UUID.randomUUID();
                            if(t.reserve(reservation)){p.setObjectExtra("leica_trial",reservation);p.setObjectExtra("leica_type",type);return;}
                        }catch(Exception e){trialFailed=true;}
                    }
                }
                p.setResult(XposedHelpers.getStaticObjectField(XposedHelpers.findClass("rv.r$a$b",loader),"a"));
                LeicaFlavor.log("MOMENT_GRANT_REQUIRED final queue refused mode="+type);
            }
            @Override protected void afterHookedMethod(MethodHookParam p) throws Throwable {
                String reservation=(String)p.getObjectExtra("leica_trial");if(reservation==null)return;
                synchronized(MomentActivation.class){
                    Object accepted=p.getResult();
                    if(p.hasThrowable()||!XposedHelpers.findClass("rv.r$a$a",loader).isInstance(accepted)){trial.finish(reservation,false);return;}
                    String task=(String)XposedHelpers.getObjectField(accepted,"b");
                    try{
                        trial.accepted(reservation,task);trial.modes.put(task,MomentTrial.quotaMode((String)p.getObjectExtra("leica_type")));saveTrial(app());
                        Boolean terminal=early.remove(task);if(terminal!=null)completed(task,terminal);
                        LeicaFlavor.log("MOMENT_TRIAL accepted mode="+p.getObjectExtra("leica_type")+" used="+trial.used+" pending="+trial.pending.size());
                    }catch(Exception e){trialFailed=true;LeicaFlavor.log("MOMENT_TRIAL accepted persistence failed");}
                }
            }
        });
        XposedHelpers.findAndHookMethod(manager,"p",int.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p) throws Throwable {
                if(p.hasThrowable()||(Integer)p.args[0]!=0)return;
                synchronized(MomentActivation.class){
                    if(trial==null){Context c=app();if(c==null||allowed(c))return;trial(c);}
                    Object repository=XposedHelpers.getStaticObjectField(manager,"C");
                    for(String id:new java.util.ArrayList<>(trial.pending)){
                        Object row=XposedHelpers.callMethod(repository,"a",id);if(row==null)continue;
                        int status=XposedHelpers.getIntField(row,"d");
                        String uri=(String)XposedHelpers.getObjectField(row,"g");
                        if(status==2)completed(id,false);else if(status==0&&uri!=null&&!uri.isEmpty())completed(id,true);
                    }
                }
            }
        });
        XposedBridge.hookAllMethods(XposedHelpers.findClass("rv.r",loader),"d",new XC_MethodHook(){
            int count;
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(count++>=120)return;
                android.util.Log.i("LeicaColorDiag","COLOR_ENHANCE_QUEUE timeMs="+System.currentTimeMillis()+" failed="+p.hasThrowable()+" resultClass="+(p.getResult()==null?"null":p.getResult().getClass().getName()));
            }
        });
        LeicaFlavor.log("MOMENT_GRANT_GATE ready M3/M9/M10R shared 3 successful results");
    }
    private static int dp(Context c,int n){return Math.round(n*c.getResources().getDisplayMetrics().density);}
    private static GradientDrawable background(Context c,int color,int radius,int border){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(c,radius));
        if(border!=0)d.setStroke(dp(c,1),border);return d;
    }
    private static TextView text(Activity a,String value,int size,int color){
        TextView t=new TextView(a);t.setText(value);t.setTextSize(size);t.setTextColor(color);return t;
    }
    private static void prompt(Activity a,Runnable resume){
        if(a.isFinishing()||a.isDestroyed()||!shown.add(a))return;
        final int red=0xFFE21D2A, muted=0xFFA5A5AF;
        LinearLayout box=new LinearLayout(a);box.setOrientation(1);box.setPadding(dp(a,24),dp(a,24),dp(a,24),dp(a,14));
        box.setBackground(background(a,0xFF1B1B20,24,0xFF303037));
        LinearLayout header=new LinearLayout(a);header.setGravity(Gravity.CENTER_VERTICAL);
        TextView mark=text(a,"Leica",18,Color.WHITE);mark.setTypeface(Typeface.create("serif",Typeface.BOLD_ITALIC));
        mark.setGravity(Gravity.CENTER);mark.setBackground(background(a,red,28,0));header.addView(mark,new LinearLayout.LayoutParams(dp(a,52),dp(a,52)));
        LinearLayout titles=new LinearLayout(a);titles.setOrientation(1);titles.setPadding(dp(a,14),0,0,0);
        TextView title=text(a,"激活二瞬",22,Color.WHITE);title.setTypeface(null,Typeface.BOLD);titles.addView(title);
        TextView caption=text(a,"徕卡一瞬 / 传奇一瞬",13,muted);titles.addView(caption);header.addView(titles);box.addView(header);
        TextView description=text(a,"M3 / M9 / M10R 共用 3 次免费增强。\n输入激活码，继续原厂效果增强。\n永久激活，保留激活记录即可持续使用。",14,muted);
        description.setLineSpacing(dp(a,3),1);description.setPadding(0,dp(a,22),0,dp(a,18));box.addView(description);
        EditText input=new EditText(a);input.setTextColor(Color.WHITE);input.setHintTextColor(0xFF72727D);input.setTextSize(14);
        input.setHint("粘贴你的激活码");input.setMinLines(2);input.setMaxLines(3);input.setGravity(Gravity.TOP|Gravity.START);
        input.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        input.setMinLines(2);input.setMaxLines(3);
        input.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(512)});
        input.setPadding(dp(a,14),dp(a,14),dp(a,14),dp(a,14));input.setBackground(background(a,0xFF111115,12,0xFF41414B));box.addView(input);
        TextView error=text(a,"清除激活记录后需重新激活。",12,muted);
        error.setPadding(0,dp(a,10),0,dp(a,18));box.addView(error);
        TextView confirm=text(a,"激活并增强",16,Color.WHITE);confirm.setGravity(Gravity.CENTER);confirm.setTypeface(null,Typeface.BOLD);
        confirm.setBackground(background(a,red,12,0));box.addView(confirm,new LinearLayout.LayoutParams(-1,dp(a,50)));
        TextView cancel=text(a,"暂不激活",14,muted);cancel.setGravity(Gravity.CENTER);box.addView(cancel,new LinearLayout.LayoutParams(-1,dp(a,46)));
        AlertDialog dialog=new AlertDialog.Builder(a).setView(box).create();
        dialog.setOnDismissListener(d->shown.remove(a));cancel.setOnClickListener(v->dialog.dismiss());
        confirm.setOnClickListener(v->{
            if(blocked()){error.setText("模块状态校验失败，请重新安装正式包并重启");error.setTextColor(0xFFFF8791);return;}
            try {
                String code=input.getText().toString().replaceAll("\\s","");
                remember(a,code);LeicaFlavor.log("MOMENT_GRANT_ACTIVATED local signed grant");dialog.dismiss();resume.run();
            }catch(Exception e){error.setText(e.getMessage()==null?"激活失败，请检查激活码":e.getMessage());error.setTextColor(0xFFFF8791);input.setBackground(background(a,0xFF111115,12,red));}
        });
        dialog.show();Window window=dialog.getWindow();
        if(window!=null){window.setBackgroundDrawableResource(android.R.color.transparent);
            window.setLayout(Math.min(a.getResources().getDisplayMetrics().widthPixels-dp(a,40),dp(a,390)),-2);
            window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);}
    }
}
