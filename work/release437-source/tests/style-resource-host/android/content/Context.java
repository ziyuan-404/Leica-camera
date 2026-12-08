package android.content;
import android.content.pm.ApplicationInfo;
import java.io.File;
public abstract class Context {
    public abstract File getCacheDir();
    public String getPackageName() { return "com.android.camera"; }
    public ApplicationInfo getApplicationInfo() { return new ApplicationInfo(); }
}
