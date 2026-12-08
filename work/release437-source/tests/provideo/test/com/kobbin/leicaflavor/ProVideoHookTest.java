package com.kobbin.leicaflavor;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedHelpers;
import java.util.Arrays;
public final class ProVideoHookTest {
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    static Object run(int face,Object mode,Object flag,Object result) throws Throwable {
        g2.a.GLOBAL.face=face;
        XC_MethodHook.MethodHookParam param=new XC_MethodHook.MethodHookParam();
        param.args=new Object[]{mode,flag}; param.setResult(result);
        XposedHelpers.callback.runAfter(param); return param.getResult();
    }
    public static void main(String[] args) throws Throwable {
        LeicaFlavor.installPuddingProVideoZoom(ProVideoHookTest.class.getClassLoader(),"pandora");
        check(XposedHelpers.callback==null);
        LeicaFlavor.installPuddingProVideoZoom(ProVideoHookTest.class.getClassLoader(),"pudding");
        check(XposedHelpers.callback!=null);
        float[] old={.6f,1f,3.2f,4.3f};
        for(boolean flag:new boolean[]{false,true}) {
            check(Arrays.equals((float[])run(0,180,flag,old),new float[]{.6f,1f,2.6f,4.3f}));
            check(run(1,180,flag,old)==old);
            check(run(2,180,flag,old)==old);
            check(run(0,167,flag,old)==old);
        }
        check(run(0,180,"bad",old)==old);
        check(run(0,180,false,"bad").equals("bad"));
        g2.a.GLOBAL.error=true; check(run(0,180,false,old)==old); g2.a.GLOBAL.error=false;
        check(Arrays.equals(old,new float[]{.6f,1f,3.2f,4.3f}));
        System.out.println("PASS actual U hook dispatch: both flags; rear/front/rear; mode/device/type/error guards");
    }
}
