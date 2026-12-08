package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.widget.*;
import de.robv.android.xposed.*;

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
        return StartupProperties.read(name);
    }
    static boolean stockBackendAvailable() {
        try {
            return "popsicle-os4080".equals(property("sys.leica_camera.stock_backend"))
                    && "blocked".equals(property("sys.leica_camera.guard"));
        } catch (Exception unavailable) {
            return false;
        }
    }
    static final int LEICA_RED = 0xffe20612;
    static final String INITIALIZING = "相机正在初始化，请稍候";

    /** The module's Leica script (res/drawable/leica_mark, 108-unit viewport), drawable in any process. */
    static final String LEICA_SCRIPT = "M41.943,51.746 L42.504,52.308 Q41.019,54.173 39.905,55.024 Q38.791,55.875 38.266,55.875 Q37.832,55.875 37.832,55.097 Q37.832,53.159 40.385,49.120 Q42.540,45.625 42.540,45.226 Q42.540,44.882 42.251,44.882 Q41.743,44.882 39.697,47.164 Q37.650,49.446 34.644,53.612 Q31.239,58.248 29.972,60.240 Q32.380,60.475 33.929,60.847 Q35.477,61.218 38.420,62.051 Q41.363,62.884 42.758,63.029 Q41.055,64.967 40.412,65.664 Q39.769,66.361 39.425,66.506 Q38.882,66.742 37.813,66.533 Q36.745,66.325 34.427,65.727 Q32.109,65.130 30.089,64.731 Q28.070,64.333 26.404,64.333 Q25.462,64.333 24.783,64.550 Q24.104,64.768 22.900,65.266 Q21.695,65.764 21.206,65.764 Q20.500,65.764 20.500,65.184 Q20.500,64.858 20.735,64.442 Q21.333,63.482 21.894,62.612 Q22.456,61.743 23.090,61.254 Q23.724,60.765 24.919,60.493 Q26.114,60.222 28.070,60.204 Q31.022,55.676 33.576,52.172 Q36.129,48.667 38.221,46.259 Q40.313,43.850 41.888,42.610 Q43.464,41.369 44.388,41.369 Q45.040,41.369 45.402,41.731 Q45.764,42.093 45.764,42.745 Q45.764,44.919 41.943,51.746 Z M47.034,60.421 L47.034,60.874 Q47.034,61.942 47.559,62.540 Q48.085,63.138 48.936,63.138 Q49.823,63.138 50.774,62.721 Q51.725,62.305 52.666,61.616 Q53.608,60.928 54.966,59.769 L54.966,60.874 Q52.920,63.337 51.127,64.650 Q49.334,65.963 47.487,65.963 Q45.875,65.963 44.933,64.713 Q43.992,63.464 43.992,61.290 Q43.992,59.389 44.879,57.840 Q45.766,56.292 47.777,54.571 Q49.153,53.394 50.511,52.797 Q51.870,52.199 52.938,52.199 Q53.789,52.199 54.287,52.588 Q54.785,52.978 54.785,53.756 Q54.785,54.897 53.934,56.029 Q53.083,57.161 51.335,58.275 Q49.588,59.389 47.034,60.421 Z M47.215,59.244 Q48.845,58.610 50.004,57.668 Q51.163,56.727 51.716,55.866 Q52.268,55.006 52.268,54.608 Q52.268,54.191 51.888,54.191 Q51.562,54.191 50.828,54.608 Q50.095,55.024 49.343,55.694 Q48.592,56.364 47.994,57.270 Q47.396,58.175 47.215,59.244 Z M61.724,51.674 Q61.271,51.674 60.864,51.330 Q60.456,50.986 60.456,50.460 Q60.456,49.663 61.217,48.686 Q61.978,47.708 62.793,47.708 Q63.336,47.708 63.698,48.043 Q64.060,48.378 64.060,49.012 Q64.060,49.790 63.318,50.732 Q62.575,51.674 61.724,51.674 Z M62.956,59.769 L62.956,61.091 Q61.199,63.355 59.678,64.505 Q58.156,65.655 57.088,65.655 Q55.603,65.655 54.878,64.097 Q54.154,62.540 54.154,60.693 Q54.154,59.986 54.299,59.343 Q54.444,58.701 54.643,58.284 Q54.842,57.867 55.385,56.980 Q57.957,52.978 60.094,52.978 Q61.199,52.978 61.199,53.829 Q61.199,54.408 60.484,55.640 Q59.768,56.871 59.207,57.397 Q57.631,58.918 57.151,59.516 Q56.671,60.113 56.671,60.874 Q56.671,61.526 57.160,61.960 Q57.649,62.395 58.428,62.395 Q59.279,62.395 60.302,61.770 Q61.326,61.145 62.956,59.769 Z M73.027,59.805 L73.027,61.019 Q71.090,62.920 69.867,63.971 Q68.645,65.021 67.585,65.601 Q66.526,66.180 65.512,66.180 Q64.516,66.180 63.682,65.392 Q62.849,64.605 62.378,63.328 Q61.908,62.051 61.908,60.620 Q61.908,59.389 62.451,58.429 Q62.994,57.469 64.552,55.948 Q66.399,54.137 67.984,53.150 Q69.568,52.163 70.474,52.163 Q71.126,52.163 71.579,52.615 Q72.031,53.068 72.031,53.756 Q72.031,54.336 71.434,55.404 Q70.836,56.473 70.094,57.261 Q69.351,58.049 68.916,58.049 Q68.445,58.049 68.445,57.541 Q68.464,57.397 68.473,57.270 Q68.482,57.143 68.482,57.016 Q68.482,56.799 68.328,56.772 Q68.174,56.745 67.956,56.908 Q66.145,58.175 65.475,58.692 Q64.805,59.208 64.416,59.733 Q64.027,60.258 64.027,60.838 Q64.027,61.906 64.715,62.576 Q65.403,63.246 66.508,63.246 Q67.649,63.246 69.251,62.368 Q70.854,61.490 73.027,59.805 Z M74.406,56.527 Q77.159,54.028 79.749,52.815 Q82.339,51.601 83.751,51.601 Q84.131,51.601 84.457,51.918 Q84.783,52.235 84.974,52.652 Q85.164,53.068 85.164,53.267 Q85.164,53.593 84.910,53.747 Q84.657,53.901 84.023,54.119 Q84.150,54.408 84.349,54.861 Q84.548,55.314 84.657,55.595 Q84.765,55.875 84.765,56.093 Q84.765,56.527 83.887,57.714 Q83.009,58.900 82.655,59.461 Q82.302,60.023 82.302,60.838 Q82.302,62.178 83.534,62.178 Q84.802,62.178 87.500,59.805 L87.500,60.910 Q82.918,65.999 80.944,65.999 Q80.238,65.999 79.939,65.537 Q79.640,65.075 79.640,64.170 Q79.640,62.739 80.672,60.023 Q78.028,62.956 76.742,64.197 Q75.457,65.438 74.624,65.438 Q74.225,65.438 73.627,64.749 Q73.030,64.061 72.568,62.966 Q72.106,61.870 72.106,60.693 Q72.106,59.842 72.269,59.271 Q72.432,58.701 72.903,58.103 Q73.374,57.505 74.406,56.527 Z M83.081,54.535 Q78.372,56.690 76.371,58.193 Q74.370,59.697 74.370,61.290 Q74.370,61.870 74.569,62.241 Q74.768,62.612 75.113,62.612 Q75.312,62.612 75.819,62.359 Q77.720,61.236 79.296,59.434 Q80.872,57.632 83.081,54.535 Z";

    static android.graphics.Path leicaScript() {
        android.graphics.Path out = new android.graphics.Path();
        String[] tokens = LEICA_SCRIPT.trim().split("\\s+");
        for (int i = 0; i < tokens.length; i++) {
            String t = tokens[i];
            char op = t.charAt(0);
            if (op == 'Z') { out.close(); continue; }
            float[] a = point(t.substring(1));
            if (op == 'M') out.moveTo(a[0], a[1]);
            else if (op == 'L') out.lineTo(a[0], a[1]);
            else if (op == 'Q') { float[] b = point(tokens[++i]); out.quadTo(a[0], a[1], b[0], b[1]); }
        }
        return out;
    }

    private static float[] point(String xy) {
        int comma = xy.indexOf(',');
        return new float[]{Float.parseFloat(xy.substring(0, comma)), Float.parseFloat(xy.substring(comma + 1))};
    }

    /** Red Leica dot with the white script, breathing slowly while the runtime loads. */
    static final class LeicaDot extends View {
        final android.graphics.Paint red = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        final android.graphics.Paint white = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        final android.graphics.Path script = leicaScript();
        final long start = SystemClock.uptimeMillis();
        LeicaDot(Activity a) {
            super(a);
            red.setColor(LEICA_RED);
            white.setColor(0xffffffff);
        }
        @Override protected void onDraw(android.graphics.Canvas c) {
            float size = Math.min(getWidth(), getHeight());
            float phase = ((SystemClock.uptimeMillis() - start) % 2400L) / 2400f;
            float breath = (float) (0.5 - 0.5 * Math.cos(2 * Math.PI * phase));
            float scale = size / 108f * (0.97f + 0.03f * breath);
            c.save();
            c.translate(getWidth() / 2f, getHeight() / 2f);
            c.scale(scale, scale);
            c.translate(-54f, -54f);
            red.setAlpha(Math.round(255 * (0.82f + 0.18f * breath)));
            c.drawCircle(54f, 54f, 54f, red);
            c.drawPath(script, white);
            c.restore();
            if (isAttachedToWindow()) postInvalidateOnAnimation();
        }
    }

    /**
     * The stock camera's own red-dot Leica logo (drawable/ic_logo_leica). The warm-up cover runs
     * inside the camera and reads it directly; the wait page borrows the camera's resources.
     */
    static View stockLogo(Activity a) {
        android.graphics.drawable.Drawable logo = null;
        try {
            android.content.Context camera = "com.android.camera".equals(a.getPackageName()) ? a
                    : a.createPackageContext("com.android.camera", 0);
            for (String name : new String[]{"ic_logo_leica", "leica_logo"}) {
                int id = camera.getResources().getIdentifier(name, "drawable", "com.android.camera");
                if (id != 0) { logo = camera.getResources().getDrawable(id, null); break; }
            }
        } catch (Exception | LinkageError unavailable) {
            LeicaFlavor.log("CAMERA_STARTUP_LOGO_UNAVAILABLE " + unavailable);
        }
        if (logo == null) return new LeicaDot(a);
        ImageView view = new ImageView(a);
        view.setImageDrawable(logo);
        view.setScaleType(ImageView.ScaleType.FIT_CENTER);
        // Slow breathing instead of a progress bar.
        android.animation.ObjectAnimator breath = android.animation.ObjectAnimator.ofPropertyValuesHolder(view,
                android.animation.PropertyValuesHolder.ofFloat(View.ALPHA, 1f, .72f),
                android.animation.PropertyValuesHolder.ofFloat(View.SCALE_X, 1f, .965f),
                android.animation.PropertyValuesHolder.ofFloat(View.SCALE_Y, 1f, .965f));
        breath.setDuration(1200);
        breath.setRepeatCount(android.animation.ValueAnimator.INFINITE);
        breath.setRepeatMode(android.animation.ValueAnimator.REVERSE);
        breath.setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator());
        view.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) { breath.start(); }
            @Override public void onViewDetachedFromWindow(View v) { breath.cancel(); }
        });
        return view;
    }

    /** Shared Leica-styled loading screen (boot warm-up cover and the startup wait page). */
    static LinearLayout panel(Activity a) {
        float d = a.getResources().getDisplayMetrics().density;
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(android.view.Gravity.CENTER);
        box.setBackgroundColor(0xff000000);
        box.setClickable(true);

        box.addView(stockLogo(a), new LinearLayout.LayoutParams(Math.round(76 * d), Math.round(76 * d)));

        TextView text = new TextView(a);
        text.setTag("message");
        text.setText(INITIALIZING);
        text.setTextColor(0x8cffffff);
        text.setTextSize(13);
        text.setLetterSpacing(0.08f);
        text.setGravity(android.view.Gravity.CENTER);
        text.setLineSpacing(0, 1.3f);
        LinearLayout.LayoutParams textLp = new LinearLayout.LayoutParams(Math.round(280 * d), -2);
        textLp.topMargin = Math.round(36 * d);
        box.addView(text, textLp);
        return box;
    }

    // Resolved at runtime: the shipped adapter has ByronStockCamera, the compile classpath does not.
    static boolean byronOpen(Activity a) {
        try {
            return (Boolean) Class.forName("com.kobbin.leicaflavor.ByronStockCamera")
                    .getDeclaredMethod("open", Activity.class).invoke(null, a);
        } catch (ReflectiveOperationException | RuntimeException e) {
            LeicaFlavor.log("CAMERA_STARTUP_BYRON_UNAVAILABLE " + e);
            return false;
        }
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
        if(stockBackendAvailable()){
            LeicaFlavor.log("CAMERA_STARTUP_STOCK_BACKEND display="+a.getDisplay().getDisplayId());
            return;
        }
        Intent wait=new Intent().setClassName("com.kobbin.leicaflavor","com.kobbin.leicaflavor.LeicaFlavor$Launch")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(TARGET,new Intent(intent));
        android.app.ActivityOptions options=android.app.ActivityOptions.makeBasic();
        options.setLaunchDisplayId(a.getDisplay().getDisplayId());
        a.startActivity(wait,options.toBundle());a.finish();
        LeicaFlavor.log("CAMERA_STARTUP_WAIT phase="+phase);
    }
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (byronOpen(this)) return;
        if (openNativeNezhaCamera()) return;
        target=getIntent().getParcelableExtra(TARGET);
        if(target==null){
            target=new Intent();
            if(!stockBackendAvailable())target.putExtra("leica_original_moment",true);
        }
        target.setClassName("com.android.camera","com.android.camera.Camera");target.removeExtra(WARMUP);
        LinearLayout box=panel(this);message=(TextView)box.findViewWithTag("message");
        setContentView(box);
        getWindow().setStatusBarColor(0xff000000);getWindow().setNavigationBarColor(0xff000000);
        Thread worker=new Thread(()->{
            while(!destroyed){
                if(resumed)try{
                    String phase=property("sys.leica_camera.runtime");
                    long beat=Long.parseLong("0"+property("sys.leica_camera.heartbeat"));
                    boolean ok=ready(phase,beat,SystemClock.elapsedRealtime()/1000)||stockBackendAvailable();
                    runOnUiThread(()->{
                        if(!resumed||isFinishing()||isDestroyed()||opening)return;
                        if(ok){opening=true;android.app.ActivityOptions options=android.app.ActivityOptions.makeBasic();options.setLaunchDisplayId(getDisplay().getDisplayId());startActivity(target,options.toBundle());finish();return;}
                        message.setText("degraded".equals(phase)||"stopped".equals(phase)?
                            "相机恢复尚未完成\n请在模块页点击操作重试，或返回稍后打开":INITIALIZING);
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
