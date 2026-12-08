package com.kobbin.leicaflavor;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/** Read-only, bounded Gallery classification metadata; no image/EXIF/account reads. */
final class GalleryDiagnostics {
    static String numeric(String value) {
        return value==null?"null":value.isEmpty()?"empty":value.length()<=256&&value.matches("(?::[0-9]+)+:|-?[0-9]+|\\[\\s*(?:[0-9]+(?:\\s*,\\s*[0-9]+)*)?\\s*\\]")?value:"non_numeric";
    }
    static boolean recentCamera(String path,long taken,long now) {
        return path!=null&&(path.startsWith("/storage/emulated/0/DCIM/Camera/")||path.startsWith("/sdcard/DCIM/Camera/"))
                &&taken>=now-1800000&&taken<=now+60000;
    }
    static String token(String path)throws Exception {
        byte[] digest=MessageDigest.getInstance("SHA-256").digest(path.substring(path.lastIndexOf('/')+1).getBytes(StandardCharsets.UTF_8));
        StringBuilder out=new StringBuilder();for(int i=0;i<6;i++)out.append(String.format(Locale.ROOT,"%02x",digest[i]&255));return out.toString();
    }
    static void snapshot() {
        System.out.println("GALLERY_DB_DIAGNOSTIC=recent_camera_metadata_only windowSeconds=1800 rowsPerTable=32 outputLimit=8");
        System.out.println("GALLERY_DB_FLAGS_ARE_STORED_VALUES; EXIF parser/UI decision not instrumented; older selected photos not covered");
        int emitted=0, matched=0;
        try(SQLiteDatabase db=SQLiteDatabase.openDatabase("/data/user/0/com.miui.gallery/databases/gallery.db",null,
                SQLiteDatabase.OPEN_READONLY|SQLiteDatabase.NO_LOCALIZED_COLLATORS)) {
            try(Cursor tables=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' LIMIT 48",null)) {
                while(tables.moveToNext()&&emitted<8) {
                    String table=tables.getString(0);if(!table.matches("[A-Za-z_][A-Za-z0-9_]*"))continue;
                    Set<String> columns=new HashSet<>();
                    try(Cursor info=db.rawQuery("PRAGMA table_info(\""+table+"\")",null)){while(info.moveToNext())columns.add(info.getString(1));}
                    if(!columns.containsAll(Arrays.asList("localFile","dateTaken"))||!columns.contains("specialTypeFlagsNew"))continue;
                    matched++;
                    String flags=columns.contains("specialTypeFlags")?"specialTypeFlags":"NULL";
                    // ponytail: inspect the latest 32 inserted rows; older selected images need a targeted probe.
                    try(Cursor rows=db.rawQuery("SELECT localFile,dateTaken,"+flags+",specialTypeFlagsNew FROM \""+table+"\" ORDER BY rowid DESC LIMIT 32",null)) {
                        long now=System.currentTimeMillis();
                        while(rows.moveToNext()&&emitted<8) {
                            String path=rows.getString(0);long taken=rows.getLong(1);
                            if(!recentCamera(path,taken,now))continue;
                            System.out.println("GALLERY_PHOTO token="+token(path)+" ageSeconds="+Math.max(0,(now-taken)/1000)
                                +" flagsNewStorageType="+rows.getType(3)+" specialTypeFlags="+numeric(rows.getString(2))+" specialTypeFlagsNew="+numeric(rows.getString(3)));
                            emitted++;
                        }
                    }
                }
            }
            System.out.println("GALLERY_DB_RESULT matchedTables="+matched+" emitted="+emitted+(matched==0?" schema_unsupported=true":""));
        }catch(Exception e){System.out.println("GALLERY_DB_UNAVAILABLE="+e.getClass().getSimpleName());}
    }
    public static void main(String[] args)throws Exception {
        if(!"non_numeric".equals(numeric("PRIVATE_URI"))||!"null".equals(numeric(null))
                ||!":1037:1042:".equals(numeric(":1037:1042:"))||!"empty".equals(numeric(""))
                ||!"[1, 2]".equals(numeric("[1, 2]"))||!"non_numeric".equals(numeric("1\nSECRET"))
                ||!recentCamera("/sdcard/DCIM/Camera/IMG.jpg",1000000,1001000)
                ||recentCamera("/sdcard/Download/private.jpg",1000000,1001000)
                ||recentCamera("/sdcard/DCIM/Camera/IMG.jpg",0,3000000)
                ||!token("/sdcard/DCIM/Camera/IMG.jpg").equals(token("/storage/emulated/0/DCIM/Camera/IMG.jpg")))
            throw new AssertionError("Gallery metadata bounds/privacy");
        System.out.println("Gallery metadata bounds/privacy passed");
    }
}
