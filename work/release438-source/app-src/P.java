package com.kobbin.leicaflavor;

import android.os.Build;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

/** Root-owned signed state verification; never touches photographs or accounts. */
public final class P {
    private static final String EDITOR_PACKAGE="com.miui.mediaeditor";
    private static final String EDITOR_AUTHORITY="com.miui.mediaeditor.api";
    private static final String EDITOR_SIGNER_SHA256="c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025";
    private static final String RUNDIR="/data/adb/leica-camera-runtime";
    private static final String MODULEDIR="/data/adb/modules/leica_camera_nezha28";
    static String digest(File file)throws Exception{
        MessageDigest sha=MessageDigest.getInstance("SHA-256");byte[] b=new byte[65536];
        try(InputStream in=new FileInputStream(file)){int n;while((n=in.read(b))!=-1)sha.update(b,0,n);}
        StringBuilder out=new StringBuilder();for(byte v:sha.digest())out.append(String.format("%02x",v&255));return out.toString();
    }
    static byte[] index(File root)throws Exception{
        byte[] index=Files.readAllBytes(new File(root,"runtime.sha256").toPath());
        Signature signature=Signature.getInstance("SHA256withECDSA");
        signature.initVerify(KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(Base64.getDecoder().decode(MomentLicenseKey.VALUE))));
        signature.update("LCIDX1\n".getBytes(StandardCharsets.US_ASCII));signature.update(index);
        if(!signature.verify(Files.readAllBytes(new File(root,".guard-proof").toPath())))throw new Exception("Y1");
        return index;
    }
    static boolean repairControls(File root)throws Exception{
        byte[] index=index(root);
        java.util.Map<String,String> expected=new java.util.HashMap<>();
        for(String row:new String(index,StandardCharsets.UTF_8).split("\n")){
            if(row.length()<67||!row.substring(64,66).equals("  "))throw new Exception("Y2");
            expected.put(row.substring(66),row.substring(0,64));
        }
        String bundleHash=expected.get("controls.zip");
        if(bundleHash==null)return false;
        File bundle=new File(root,"controls.zip");
        if(!digest(bundle).equals(bundleHash))throw new Exception("Y3:controls.zip");
        java.util.Map<File,byte[]> controls=new java.util.LinkedHashMap<>();
        try(java.util.zip.ZipInputStream zip=new java.util.zip.ZipInputStream(new FileInputStream(bundle))){
            java.util.zip.ZipEntry entry;
            while((entry=zip.getNextEntry())!=null){
                String name=entry.getName();File target=new File(root,name);
                if(!name.endsWith(".sh")||name.contains("/")||!expected.containsKey(name)||controls.containsKey(target)
                    ||!target.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator)||controls.size()>=32)throw new Exception("Y2:controls");
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] part=new byte[4096];int n;
                while((n=zip.read(part))!=-1){bytes.write(part,0,n);if(bytes.size()>65536)throw new Exception("Y2:control-size");}
                byte[] data=bytes.toByteArray();
                MessageDigest sha=MessageDigest.getInstance("SHA-256");sha.update(data);
                StringBuilder actual=new StringBuilder();for(byte v:sha.digest())actual.append(String.format("%02x",v&255));
                if(!actual.toString().equals(expected.get(name)))throw new Exception("Y3:control-content");
                controls.put(target,data);
            }
        }
        boolean changed=false;
        for(java.util.Map.Entry<File,byte[]> control:controls.entrySet()){
            File target=control.getKey();
            if(target.isFile()&&digest(target).equals(expected.get(target.getName())))continue;
            java.nio.file.Path temporary=Files.createTempFile(root.toPath(),"lc-control-",".tmp");
            Files.write(temporary,control.getValue());
            Files.move(temporary,target.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING,java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            target.setReadable(true,false);target.setExecutable(true,false);
            System.err.println("STATE_CONTROL_RESTORED "+target.getName());changed=true;
        }
        return changed;
    }
    static String verify(File root)throws Exception{
        return verify(root,false);
    }
    static String verify(File root,boolean cleanup)throws Exception{
        byte[] index=index(root);
        String adapter=null;
        boolean stockEditorPolicyIndexed=false;
        for(String row:new String(index,StandardCharsets.UTF_8).split("\n")){
            if(row.length()<67||!row.substring(0,64).matches("[0-9a-f]{64}")||!row.substring(64,66).equals("  "))throw new Exception("Y2");
            String path=row.substring(66);File file=new File(root,path);
            if(!file.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator))throw new Exception("Y2");
            if(path.equals("stock-editor.sha256"))stockEditorPolicyIndexed=true;
            boolean ownApk=path.startsWith("Leica-camera-")&&path.endsWith(".apk");
            boolean cleanupFile=path.equals("uninstall.sh")||path.equals("root-runtime.sh")||path.equals("camera-install.sh");
            if(ownApk||cleanupFile||(!cleanup&&(path.equals("original-editor.apk")||path.equals("stock-editor.sha256")
                    ||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))))
                if(!digest(file).equals(row.substring(0,64)))throw new Exception("Y3:"+path);
            if(ownApk){if(adapter!=null)throw new Exception("Y2");adapter=row.substring(0,64);}
        }
        if(adapter==null||(new File(root,"stock-editor.sha256").exists()&&!stockEditorPolicyIndexed))throw new Exception("Y2");return adapter;
    }
    private static String applicationPath(String name)throws Exception{
        // Check the active package, not obsolete /data/app directories or filenames.
        Object manager=Class.forName("android.app.AppGlobals").getMethod("getPackageManager").invoke(null);
        Class<?> api=Class.forName("android.content.pm.IPackageManager");
        android.content.pm.ApplicationInfo info=(android.content.pm.ApplicationInfo)api
            .getMethod("getApplicationInfo",String.class,long.class,int.class)
            .invoke(manager,name,0L,0);
        return info==null?null:info.sourceDir;
    }
    private static void installed(String expected)throws Exception{
        String path=applicationPath("com.kobbin.leicaflavor");
        if(path==null||!digest(new File(path)).equals(expected))throw new Exception("Y4:active-adapter");
    }
    private static boolean owned(String name,String expected,boolean system)throws Exception{
        String path=applicationPath(name);
        if(path==null||!digest(new File(path)).equals(expected))return false;
        // The read-only factory view reverts on reboot; it is not an installed
        // /data/app update and PackageManager correctly refuses to uninstall it.
        return !system||path.startsWith("/data/app/");
    }
    private static final class EditorSnapshot{
        String path="",sha="";
        long version;
        final java.util.List<String> parts=new java.util.ArrayList<>();
        final java.util.List<String> signers=new java.util.ArrayList<>();
        int moduleEnabled=-1;
        boolean editorScope;
        boolean cameraScope;
        String scopeError;
    }
    private static String signatureSha(android.content.pm.Signature signer)throws Exception{
        byte[] sha=MessageDigest.getInstance("SHA-256").digest(signer.toByteArray());
        StringBuilder hex=new StringBuilder();for(byte value:sha)hex.append(String.format("%02x",value&255));return hex.toString();
    }
    private static EditorSnapshot editorSnapshot()throws Exception{
        EditorSnapshot state=new EditorSnapshot();
        String path=applicationPath(EDITOR_PACKAGE);
        if(path!=null){state.path=path;state.sha=digest(new File(path));state.parts.add(path);}
        Object manager=Class.forName("android.app.AppGlobals").getMethod("getPackageManager").invoke(null);
        android.content.pm.PackageInfo info=(android.content.pm.PackageInfo)Class.forName("android.content.pm.IPackageManager")
            .getMethod("getPackageInfo",String.class,long.class,int.class).invoke(manager,EDITOR_PACKAGE,0x08000000L,0);
        state.version=info==null?0:info.getLongVersionCode();
        if(info!=null&&info.applicationInfo!=null&&info.applicationInfo.splitSourceDirs!=null)
            for(String part:info.applicationInfo.splitSourceDirs)state.parts.add(part);
        if(info!=null&&info.signingInfo!=null)
            for(android.content.pm.Signature signer:info.signingInfo.getApkContentsSigners())state.signers.add(signatureSha(signer));
        try(android.database.sqlite.SQLiteDatabase db=android.database.sqlite.SQLiteDatabase.openDatabase(
                "/data/adb/lspd/config/modules_config.db",null,android.database.sqlite.SQLiteDatabase.OPEN_READONLY
                |android.database.sqlite.SQLiteDatabase.NO_LOCALIZED_COLLATORS)){
            boolean modern;
            try(android.database.Cursor c=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name='modules_state'",null)){modern=c.moveToFirst();}
            try(android.database.Cursor c=db.rawQuery(modern?"SELECT enabled FROM modules_state WHERE module_pkg_name=? AND user_id=0":"SELECT enabled FROM modules WHERE module_pkg_name=?",new String[]{"com.kobbin.leicaflavor"})){
                state.moduleEnabled=c.moveToFirst()?c.getInt(0):-1;
            }
            String query=modern?"SELECT COUNT(*) FROM scope WHERE module_pkg_name=? AND app_pkg_name=? AND user_id=0":"SELECT COUNT(*) FROM scope WHERE mid IN (SELECT mid FROM modules WHERE module_pkg_name=?) AND app_pkg_name=? AND user_id=0";
            for(String pkg:new String[]{"com.android.camera",EDITOR_PACKAGE}){
                try(android.database.Cursor c=db.rawQuery(query,new String[]{"com.kobbin.leicaflavor",pkg})){
                    boolean allowed=c.moveToFirst()&&c.getInt(0)>0;
                    if(pkg.equals(EDITOR_PACKAGE))state.editorScope=allowed;else state.cameraScope=allowed;
                }
            }
        }catch(Exception e){state.scopeError=e.getClass().getSimpleName();}
        return state;
    }
    private static void editorState()throws Exception{
        EditorSnapshot state=editorSnapshot();
        System.out.println("EDITOR_APK="+state.path);
        for(String part:state.parts)System.out.println("EDITOR_PART="+part);
        System.out.println("EDITOR_SHA="+state.sha);
        System.out.println("EDITOR_VERSION="+state.version);
        for(String signer:state.signers)System.out.println("EDITOR_SIGNER="+signer);
        System.out.println("LSPOSED_MODULE_ENABLED="+state.moduleEnabled);
        System.out.println("LSPOSED_CAMERA_SCOPE="+state.cameraScope);
        System.out.println("LSPOSED_EDITOR_SCOPE="+state.editorScope);
        if(state.scopeError!=null)System.out.println("LSPOSED_SCOPE_QUERY_UNAVAILABLE="+state.scopeError);
    }
    private static String indexedDigest(File root,String wanted)throws Exception{
        String found=null;
        for(String row:new String(index(root),StandardCharsets.UTF_8).split("\n")){
            if(row.length()<67||!row.substring(0,64).matches("[0-9a-f]{64}")||!row.substring(64,66).equals("  "))throw new Exception("Y2");
            if(row.substring(66).equals(wanted)){if(found!=null)throw new Exception("Y2");found=row.substring(0,64);}
        }
        if(found==null)throw new Exception("Y2:"+wanted);return found;
    }
    private static String expectedEditorSha(File root)throws Exception{
        File policy=new File(root,"stock-editor.sha256");
        if(!policy.exists())return indexedDigest(root,"original-editor.apk");
        if(!policy.isFile()||Files.isSymbolicLink(policy.toPath())||!"nezha".equals(Build.DEVICE))throw new Exception("H1:stock-editor-policy");
        if(!digest(policy).equals(indexedDigest(root,"stock-editor.sha256")))throw new Exception("H1:stock-editor-policy-signature");
        String expected=new String(Files.readAllBytes(policy.toPath()),StandardCharsets.US_ASCII).trim();
        if(!expected.matches("[0-9a-f]{64}"))throw new Exception("H1:stock-editor-policy-format");
        return expected;
    }
    private static android.content.pm.ProviderInfo resolvedProvider(String authority)throws Exception{
        Object manager=Class.forName("android.app.AppGlobals").getMethod("getPackageManager").invoke(null);
        Class<?> api=Class.forName("android.content.pm.IPackageManager");
        return (android.content.pm.ProviderInfo)api.getMethod("resolveContentProvider",String.class,long.class,int.class)
            .invoke(manager,authority,0L,0);
    }
    private static boolean hasAuthority(String authorities,String expected){
        if(authorities==null)return false;
        for(String authority:authorities.split(";"))if(expected.equals(authority.trim()))return true;
        return false;
    }
    private static void verifyEditorReady(File root)throws Exception{
        EditorSnapshot state=editorSnapshot();
        if(!expectedEditorSha(root).equals(state.sha))throw new Exception("H1:editor-sha");
        if(!state.signers.contains(EDITOR_SIGNER_SHA256))throw new Exception("H1:editor-signer");
        if(state.scopeError!=null)throw new Exception("H1:scope-query");
        if(state.moduleEnabled!=1||!state.editorScope)throw new Exception("H1:editor-scope");
        android.content.pm.ProviderInfo provider=resolvedProvider(EDITOR_AUTHORITY);
        if(provider==null||!EDITOR_PACKAGE.equals(provider.packageName)||!hasAuthority(provider.authority,EDITOR_AUTHORITY))
            throw new Exception("H1:provider-owner");
        if(provider.applicationInfo==null||!EDITOR_PACKAGE.equals(provider.applicationInfo.packageName))throw new Exception("H1:provider-app");
    }
    private static long ownerStartTicks(int pid)throws Exception{
        String stat=new String(Files.readAllBytes(new File("/proc/"+pid+"/stat").toPath()),StandardCharsets.US_ASCII);
        int end=stat.lastIndexOf(") ");if(end<0)throw new Exception("H2:owner-stat");
        String[] fields=stat.substring(end+2).trim().split("\\s+");
        if(fields.length<=19)throw new Exception("H2:owner-stat");
        return Long.parseLong(fields[19]);
    }
    private static String bootId()throws Exception{
        return new String(Files.readAllBytes(new File("/proc/sys/kernel/random/boot_id").toPath()),StandardCharsets.US_ASCII).trim();
    }
    private static File ownerFile(String kind,String boot,int pid,long start){
        return new File(RUNDIR,"provider-holder-"+kind+"."+boot+"."+pid+"."+start);
    }
    private static boolean ownerActive(File root,int pid,long start,String boot){
        try{
            if(!boot.equals(bootId())||ownerStartTicks(pid)!=start)return false;
            if(!root.getCanonicalPath().equals(new File(MODULEDIR).getCanonicalPath()))return false;
            return !new File(root,"disable").exists()&&!new File(root,"remove").exists()
                &&!new File("/data/adb/modules_update/leica_camera_nezha28").exists();
        }catch(Exception ignored){return false;}
    }
    private static int currentPid()throws Exception{
        return (Integer)Class.forName("android.os.Process").getMethod("myPid").invoke(null);
    }
    private static int currentUid()throws Exception{
        return (Integer)Class.forName("android.os.Process").getMethod("myUid").invoke(null);
    }
    private static boolean binderAlive(Object provider)throws Exception{
        Object binder=Class.forName("android.os.IInterface").getMethod("asBinder").invoke(provider);
        Class<?> ib=Class.forName("android.os.IBinder");
        return binder!=null&&(Boolean)ib.getMethod("isBinderAlive").invoke(binder)
            &&(Boolean)ib.getMethod("pingBinder").invoke(binder);
    }
    private static void holdEditorProvider(File root,int ownerPid,long ownerTicks,String ownerBoot)throws Exception{
        File run=new File(RUNDIR);
        File stop=ownerFile("stop",ownerBoot,ownerPid,ownerTicks),ready=ownerFile("ready",ownerBoot,ownerPid,ownerTicks),done=ownerFile("done",ownerBoot,ownerPid,ownerTicks);
        Object manager=null,token=null,holder=null,provider=null;
        java.lang.reflect.Method remove=null;
        boolean acquireAttempted=false,normalRelease=false;
        Throwable failure=null;
        try{
            if(currentUid()!=0)throw new Exception("H2:root-only");
            String expected=verify(root);installed(expected);verifyEditorReady(root);
            if(!ownerActive(root,ownerPid,ownerTicks,ownerBoot))throw new Exception("H2:owner");
            Files.createDirectories(run.toPath());
            if(!run.getCanonicalPath().equals(stop.getParentFile().getCanonicalPath())||stop.exists())throw new Exception("H2:stop-state");
            if(ready.exists()&&!ready.delete())throw new Exception("H2:ready-state");
            if(done.exists()&&!done.delete())throw new Exception("H2:done-state");
            Class<?> amClass=Class.forName("android.app.ActivityManager"),iam=Class.forName("android.app.IActivityManager"),ib=Class.forName("android.os.IBinder");
            java.lang.reflect.Method acquire=iam.getMethod("getContentProviderExternal",String.class,int.class,ib,String.class);
            remove=iam.getMethod("removeContentProviderExternalAsUser",String.class,ib,int.class);
            manager=amClass.getMethod("getService").invoke(null);
            token=Class.forName("android.os.Binder").getConstructor().newInstance();
            acquireAttempted=true;
            holder=acquire.invoke(manager,EDITOR_AUTHORITY,0,token,"leica-camera-boot-holder");
            if(holder==null)throw new Exception("H3:provider-missing");
            provider=holder.getClass().getField("provider").get(holder);
            if(provider==null||!binderAlive(provider))throw new Exception("H3:binder-dead");
            if(!ownerActive(root,ownerPid,ownerTicks,ownerBoot)||!resolvedOwnerMatches())throw new Exception("H2:owner-changed");
            String status="GALLERY_PROVIDER_HOLDER_READY "+currentPid()+" "+ownerPid+" "+ownerTicks+" "+ownerBoot+"\n";
            java.nio.file.Path tmp=Files.createTempFile(run.toPath(),"provider-holder-ready-",".tmp");
            Files.write(tmp,status.getBytes(StandardCharsets.US_ASCII));
            if(!tmp.toFile().setReadable(true,true)||!tmp.toFile().setWritable(true,true))throw new Exception("H2:ready-permissions");
            Files.move(tmp,ready.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING,java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            System.out.print(status);System.out.flush();
            while(!stop.exists()&&ownerActive(root,ownerPid,ownerTicks,ownerBoot)){
                if(!binderAlive(provider))throw new Exception("H3:binder-died");
                Thread.sleep(1000L);
            }
        }catch(Throwable error){failure=error;}
        finally{
            if(acquireAttempted&&manager!=null&&token!=null&&remove!=null){
                try{remove.invoke(manager,EDITOR_AUTHORITY,token,0);normalRelease=true;}
                catch(Throwable error){if(failure==null)failure=error;}
            }else if(acquireAttempted&&failure==null)failure=new Exception("H3:release-unavailable");
            provider=null;holder=null;token=null;manager=null;
            if(ready.exists())ready.delete();
            boolean successful=normalRelease&&failure==null;
            String status=successful?"GALLERY_PROVIDER_HOLDER_RELEASED\n":"GALLERY_PROVIDER_HOLDER_FAILED\n";
            try{
                java.nio.file.Path tmp=Files.createTempFile(run.toPath(),"provider-holder-done-",".tmp");
                Files.write(tmp,status.getBytes(StandardCharsets.US_ASCII));
                Files.move(tmp,done.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING,java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            }catch(Throwable markerError){if(failure==null)failure=markerError;}
            if(successful){System.out.print(status);System.out.flush();}
            else{System.err.print(status);System.err.flush();}
        }
        if(failure!=null)throw new Exception("H3:holder",failure);
    }
    private static boolean resolvedOwnerMatches()throws Exception{
        android.content.pm.ProviderInfo provider=resolvedProvider(EDITOR_AUTHORITY);
        return provider!=null&&EDITOR_PACKAGE.equals(provider.packageName)&&hasAuthority(provider.authority,EDITOR_AUTHORITY)
            &&provider.applicationInfo!=null&&EDITOR_PACKAGE.equals(provider.applicationInfo.packageName);
    }
    private static void restoreEditorScope(File root)throws Exception{
        if(!new String(Files.readAllBytes(new File(root,"editor-scope-preserve").toPath()),StandardCharsets.UTF_8).trim().equals("1"))return;
        try(android.database.sqlite.SQLiteDatabase db=android.database.sqlite.SQLiteDatabase.openDatabase(
                "/data/adb/lspd/config/modules_config.db",null,android.database.sqlite.SQLiteDatabase.OPEN_READWRITE
                |android.database.sqlite.SQLiteDatabase.NO_LOCALIZED_COLLATORS)){
            boolean modern;
            try(android.database.Cursor c=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name='modules_state'",null)){modern=c.moveToFirst();}
            db.beginTransaction();
            try{
                String sql=modern?"INSERT OR IGNORE INTO scope(module_pkg_name,app_pkg_name,user_id) VALUES (?,?,0)":"INSERT OR IGNORE INTO scope(mid,app_pkg_name,user_id) SELECT mid,?,0 FROM modules WHERE module_pkg_name=?";
                db.execSQL(sql,modern?new Object[]{"com.kobbin.leicaflavor","com.miui.mediaeditor"}:new Object[]{"com.miui.mediaeditor","com.kobbin.leicaflavor"});
                db.setTransactionSuccessful();
            }finally{db.endTransaction();}
        }
        Files.write(new File(root,"editor-scope-reboot").toPath(),Files.readAllBytes(new File("/proc/sys/kernel/random/boot_id").toPath()));
        System.out.println("GALLERY_EDITOR_SCOPE_RESTORED_REBOOT_REQUIRED");
    }
    public static void main(String[] args)throws Exception{
        boolean check=args.length==2&&args[0].equals("--check");
        boolean repair=args.length==2&&args[0].equals("--repair");
        boolean files=args.length==2&&args[0].equals("--repair-files");
        boolean uninstall=args.length==2&&args[0].equals("--uninstall");
        boolean cameraPath=args.length==2&&args[0].equals("--camera-path");
        boolean editor=args.length==2&&args[0].equals("--editor");
        boolean scope=args.length==2&&args[0].equals("--restore-editor-scope");
        boolean gallery=args.length==2&&args[0].equals("--gallery");
        boolean hold=args.length==5&&args[0].equals("--hold-editor-provider");
        if(!check&&!repair&&!files&&!uninstall&&!cameraPath&&!editor&&!scope&&!gallery&&!hold&&args.length!=1)throw new IllegalArgumentException();
        File root=new File(args.length>1?args[1]:args[0]).getCanonicalFile();
        try{
            if(hold){
                int ownerPid=Integer.parseInt(args[2]);long ownerTicks=Long.parseLong(args[3]);String ownerBoot=args[4];
                if(ownerPid<=0||ownerTicks<=0||!ownerBoot.matches("[0-9a-fA-F-]{36}"))throw new Exception("H2:owner-args");
                holdEditorProvider(root,ownerPid,ownerTicks,ownerBoot);
                return;
            }
            if(repair||files)repairControls(root);
            String expected=null;
            if(editor||gallery||cameraPath)index(root);else expected=verify(root,uninstall);
            if(gallery)GalleryDiagnostics.snapshot();
            else if(editor)editorState();
            else if(cameraPath){
                String path=applicationPath("com.android.camera");
                if(path!=null)System.out.println(path);
            }
            else if(scope){installed(expected);restoreEditorScope(root);}
            else if(uninstall){
                if(owned("com.android.camera",indexedDigest(root,"original-camera.apk"),true))System.out.println("LC_CAMERA_UPDATE");
                if(owned("com.kobbin.leicaflavor",expected,false))System.out.println("LC_ADAPTER");
            }else if(!check&&!files)installed(expected);
        }catch(Exception e){
            if(!check&&!editor&&!scope&&!gallery&&!hold&&!cameraPath&&!uninstall&&root.getPath().equals("/data/adb/modules/leica_camera_nezha28")){
                new FileOutputStream(new File(root,"disable")).close();
                new ProcessBuilder("/system/bin/setprop","sys.leica_camera.guard","blocked").start().waitFor();
            }
            Throwable reason=e instanceof java.lang.reflect.InvocationTargetException?((java.lang.reflect.InvocationTargetException)e).getCause():e;
            if(hold)System.err.println("GALLERY_PROVIDER_HOLDER_FAILED");
            else System.err.println("Leica camera: 状态校验失败，请重新安装正式包并重启。 code="+reason.getClass().getSimpleName()+":"+reason.getMessage());
            System.exit(1);
        }
    }
}
