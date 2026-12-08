package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.widget.*;
import com.kobbin.leicaflavor.compat.*;

/** Keep user launches outside the camera process while the HAL is being restored. */
public class CameraStartup extends Activity {
    static final String WARMUP = "leica_runtime_warmup";
    static final String TARGET = "leica_camera_target";
    volatile boolean resumed, destroyed;
    boolean opening;
    TextView message;
    Intent target;
    static boolean ready(String phase, long heartbeat, long now) {
        return phase.matches("ready:[0-9]+") && heartbeat > 0 && now >= heartbeat && now-heartbeat <= 15;
    }
    static String property(String name) throws Exception {
        Process p=new ProcessBuilder("/system/bin/getprop",name).start();
        String value;
        try(java.io.BufferedReader in=new java.io.BufferedReader(new java.io.InputStreamReader(p.getInputStream()))){value=in.readLine();}
        if(p.waitFor()!=0)throw new java.io.IOException("getprop");
        return value==null?"":value.trim();
    }
    static LinearLayout panel(Activity a) {
        LinearLayout box=new LinearLayout(a);box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(android.view.Gravity.CENTER);box.setPadding(48,48,48,48);box.setBackgroundColor(0xff151515);
        ProgressBar progress=new ProgressBar(a);box.addView(progress);
        TextView text=new TextView(a);text.setTextColor(0xffeeeeee);text.setTextSize(18);
        text.setGravity(android.view.Gravity.CENTER);text.setPadding(0,32,0,32);
        text.setText("相机正在初始化，请稍候…");box.addView(text);
        return box;
    }
    private boolean openNativeNezhaCamera() {
        if (!"nezha".equals(Build.DEVICE)) return false;
        try {
            String sha=LeicaFlavor.sha256(getPackageManager().getApplicationInfo(LeicaFlavor.PACKAGE,0).sourceDir);
            if (!LeicaFlavor.NEZHA_STOCK_CAMERA_SHA.equals(sha)) {
                LeicaFlavor.log("CAMERA_STARTUP_STOCK_NATIVE_REJECTED sha="+sha);
                return false;
            }
            startActivity(new Intent().setClassName(LeicaFlavor.PACKAGE,"com.android.camera.Camera"));
            finish();
            LeicaFlavor.log("CAMERA_STARTUP_STOCK_NATIVE launched");
            return true;
        } catch (Exception e) {
            LeicaFlavor.log("CAMERA_STARTUP_STOCK_NATIVE_CHECK_FAILED "+e);
            return false;
        }
    }
    static void install(ClassLoader loader) {
        Class<?> camera=XposedHelpers.findClass("com.android.camera.Camera",loader);
        XposedBridge.hookMethod(XposedHelpers.findMethodBestMatch(camera,"onCreate",Bundle.class),new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(p.hasThrowable())return;
                Activity a=(Activity)p.thisObject;
                if(a.getIntent().getBooleanExtra(WARMUP,false)){
                    // Preview still runs to initialize the original CHI; only cover its UI.
                    a.addContentView(panel(a),new android.view.ViewGroup.LayoutParams(-1,-1));
                    LeicaFlavor.log("CAMERA_STARTUP_WARMUP original-preview=true");
                }else redirect(a,a.getIntent());
            }
        });
        XposedHelpers.findAndHookMethod(camera,"onNewIntent",Intent.class,new XC_MethodHook(){
            @Override protected void afterHookedMethod(MethodHookParam p){
                if(!p.hasThrowable())redirect((Activity)p.thisObject,(Intent)p.args[0]);
            }
        });
    }
    static void redirect(Activity a,Intent intent) {
        if(intent.getBooleanExtra(WARMUP,false)||a.isFinishing())return;
        Class<?> props=XposedHelpers.findClass("android.os.SystemProperties",null);
        String phase=(String)XposedHelpers.callStaticMethod(props,"get","sys.leica_camera.runtime","");
        long heartbeat=(Long)XposedHelpers.callStaticMethod(props,"getLong","sys.leica_camera.heartbeat",0L);
        if(ready(phase,heartbeat,SystemClock.elapsedRealtime()/1000))return;
        Intent wait=new Intent().setClassName("com.kobbin.leicaflavor","com.kobbin.leicaflavor.LeicaFlavor$Launch")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(TARGET,new Intent(intent));
        android.app.ActivityOptions options=android.app.ActivityOptions.makeBasic();
        options.setLaunchDisplayId(a.getDisplay().getDisplayId());
        a.startActivity(wait,options.toBundle());a.finish();
        LeicaFlavor.log("CAMERA_STARTUP_WAIT phase="+phase);
    }
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (openNativeNezhaCamera()) return;
        target=getIntent().getParcelableExtra(TARGET);
        if(target==null)target=new Intent().putExtra("leica_original_moment",true);
        target.setClassName("com.android.camera","com.android.camera.Camera");target.removeExtra(WARMUP);
        LinearLayout box=panel(this);message=(TextView)box.getChildAt(1);
        Button cancel=new Button(this);cancel.setText("返回");cancel.setOnClickListener(v->finish());box.addView(cancel);setContentView(box);
        Thread worker=new Thread(()->{
            while(!destroyed){
                if(resumed)try{
                    String phase=property("sys.leica_camera.runtime");
                    long beat=Long.parseLong("0"+property("sys.leica_camera.heartbeat"));
                    boolean ok=ready(phase,beat,SystemClock.elapsedRealtime()/1000);
                    runOnUiThread(()->{
                        if(!resumed||isFinishing()||isDestroyed()||opening)return;
                        if(ok){opening=true;android.app.ActivityOptions options=android.app.ActivityOptions.makeBasic();options.setLaunchDisplayId(getDisplay().getDisplayId());startActivity(target,options.toBundle());finish();return;}
                        message.setText("degraded".equals(phase)||"stopped".equals(phase)?
                            "相机恢复尚未完成，请在模块页点击操作重试，或返回稍后打开。":"相机正在初始化，请稍候…");
                    });
                }catch(Exception ignored){}
                try{Thread.sleep(1000);}catch(InterruptedException e){return;}
            }
        },"LeicaCameraStartup");worker.setDaemon(true);worker.start();
    }
    @Override protected void onResume(){super.onResume();resumed=true;}
    @Override protected void onPause(){resumed=false;super.onPause();}
    @Override protected void onDestroy(){destroyed=true;super.onDestroy();}
}
