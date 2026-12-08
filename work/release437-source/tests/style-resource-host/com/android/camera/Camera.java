package com.android.camera;
import java.io.File;
public class Camera extends android.app.Activity {
    private final File cacheDir;
    public Camera(File cacheDir) { this.cacheDir = cacheDir; }
    @Override public File getCacheDir() { return cacheDir; }
}
