package de.robv.android.xposed;
public abstract class XC_MethodHook {
    public static class MethodHookParam {
        public Object[] args; private Object result; private Throwable throwable;
        public Object getResult(){ return result; }
        public void setResult(Object value){ result=value; }
        public boolean hasThrowable(){ return throwable!=null; }
        public void setThrowable(Throwable value){ throwable=value; }
    }
    public final class Unhook {}
    protected void beforeHookedMethod(MethodHookParam p) throws Throwable {}
    protected void afterHookedMethod(MethodHookParam p) throws Throwable {}
    public final void runAfter(MethodHookParam p) throws Throwable { afterHookedMethod(p); }
}
