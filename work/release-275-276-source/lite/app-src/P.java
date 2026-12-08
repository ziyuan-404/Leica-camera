package com.kobbin.leicaflavor;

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
        byte[] index=index(root);
        String adapter=null;
        boolean stockEditorPolicyIndexed=false;
        for(String row:new String(index,StandardCharsets.UTF_8).split("\n")){
            if(row.length()<67||!row.substring(0,64).matches("[0-9a-f]{64}")||!row.substring(64,66).equals("  "))throw new Exception("Y2");
            String path=row.substring(66);File file=new File(root,path);
            if(!file.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator))throw new Exception("Y2");
            if(path.equals("stock-editor.sha256"))stockEditorPolicyIndexed=true;
            boolean ownApk=path.startsWith("Leica-camera-")&&path.endsWith(".apk");
            if(ownApk||path.equals("stock-editor.sha256")||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))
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
    private static String indexedDigest(File root,String wanted)throws Exception{
        String found=null;
        for(String row:new String(index(root),StandardCharsets.UTF_8).split("\n")){
            if(row.length()<67||!row.substring(0,64).matches("[0-9a-f]{64}")||!row.substring(64,66).equals("  "))throw new Exception("Y2");
            if(row.substring(66).equals(wanted)){if(found!=null)throw new Exception("Y2");found=row.substring(0,64);}
        }
        if(found==null)throw new Exception("Y2:"+wanted);return found;
    }
    public static void main(String[] args)throws Exception{
        boolean check=args.length==2&&args[0].equals("--check");
        boolean repair=args.length==2&&args[0].equals("--repair");
        boolean files=args.length==2&&args[0].equals("--repair-files");
        boolean uninstall=args.length==2&&args[0].equals("--uninstall");
        if(!check&&!repair&&!files&&!uninstall&&args.length!=1)throw new IllegalArgumentException("unsupported option");
        File root=new File(args[check||repair||files||uninstall?1:0]).getCanonicalFile();
        try{
            if(repair||files||uninstall)repairControls(root);
            String expected=verify(root);
            if(uninstall){
                if(!new File(root,"stock-editor.sha256").exists()&&owned("com.android.camera","a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0",true))System.out.println("LC_CAMERA_UPDATE");
                if(owned("com.kobbin.leicaflavor",expected,false))System.out.println("LC_ADAPTER");
            }else if(!check&&!files)installed(expected);
        }catch(Exception e){
            if(!check&&root.getPath().equals("/data/adb/modules/leica_camera_nezha28")){
                new FileOutputStream(new File(root,"disable")).close();
                new ProcessBuilder("/system/bin/setprop","sys.leica_camera.guard","blocked").start().waitFor();
            }
            Throwable reason=e instanceof java.lang.reflect.InvocationTargetException?((java.lang.reflect.InvocationTargetException)e).getCause():e;
            System.err.println("Leica camera: 状态校验失败，请重新安装正式包并重启。 code="+reason.getClass().getSimpleName()+":"+reason.getMessage());
            System.exit(1);
        }
    }
}