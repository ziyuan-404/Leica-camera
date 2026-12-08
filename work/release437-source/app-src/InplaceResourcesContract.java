package com.kobbin.leicaflavor;

import java.io.*;
import java.security.*;
import java.util.*;
import org.json.JSONObject;

/** Generated from verified original members; resource carrier is never installed. */
public final class InplaceResourcesContract {
    public static final String PARENT_SHA="4637b77d5b365260f8089318179206d42d0ba842fb08109f203f1ea9d3908f63",DERIVED_SHA="37c2ca3f5878fff499ad921653faee509096a66a50f2fc0e511ddeab9d29821f",RECEIPT_SHA="6b151d21b908ab4b37f8fc03117ea152ff627b2a8c16a7e3b0051aaae96d26e4",MEMBERS_SHA="aee0dadf2ab49b90fd690c2918b20e7ca66e4a007a36b607d77c43c567263afe";
    private static String digest(File file)throws Exception{MessageDigest digest=MessageDigest.getInstance("SHA-256");try(InputStream in=new FileInputStream(file)){byte[] b=new byte[65536];for(int n;(n=in.read(b))>0;)digest.update(b,0,n);}StringBuilder out=new StringBuilder();for(byte b:digest.digest())out.append(String.format(Locale.ROOT,"%02x",b&255));return out.toString();}
    public static void verify(String path)throws Exception{
        File apk=new File(path),receipt=new File(path+".receipt.json"),members=new File(path+".members.json");
        if(!DERIVED_SHA.equals(digest(apk))||!RECEIPT_SHA.equals(digest(receipt))||!MEMBERS_SHA.equals(digest(members)))throw new SecurityException("Exact derived resource carrier/receipts required");
        if(receipt.length()>8192)throw new SecurityException("Receipt size bound");byte[] bytes=new byte[(int)receipt.length()];try(DataInputStream in=new DataInputStream(new FileInputStream(receipt))){in.readFully(bytes);}
        JSONObject r=new JSONObject(new String(bytes,"UTF-8"));
        if(!r.getBoolean("resourceOnly")||!r.getBoolean("allMemberBytesOriginal")||!r.getBoolean("zipalignVerified")||!PARENT_SHA.equals(r.getString("parentApkSHA256"))||!DERIVED_SHA.equals(r.getString("derivedSHA256"))||!MEMBERS_SHA.equals(r.getString("membersSHA256")))throw new SecurityException("Original parent/member provenance contract");
    }
}
