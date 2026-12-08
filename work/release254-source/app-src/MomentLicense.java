package com.kobbin.leicaflavor;

import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

/** Signed offline grant; the private signing key never belongs in this app. */
final class MomentLicense {
    static final long WINDOW = 600;
    static long[] verify(String code, String publicKey) throws Exception {
        if (code == null || code.length() > 512) throw new Exception("激活码格式不正确");
        String[] a = code.trim().split("\\.", -1);
        if (a.length != 5 || !"LC1".equals(a[0]) || !a[1].matches("[0-9]{10,11}") ||
                !a[2].matches("[0-9]{10,11}") || !a[3].matches("[0-9a-f]{32}") ||
                !a[4].matches("[A-Za-z0-9_-]{80,110}")) throw new Exception("激活码格式不正确");
        long start = Long.parseLong(a[1]), end = Long.parseLong(a[2]);
        if (end - start != WINDOW) throw new Exception("激活码有效期不正确");
        Signature signature = Signature.getInstance("SHA256withECDSA");
        signature.initVerify(KeyFactory.getInstance("EC").generatePublic(
                new X509EncodedKeySpec(Base64.getDecoder().decode(publicKey))));
        signature.update(("LC1|" + a[1] + "|" + a[2] + "|" + a[3]).getBytes(StandardCharsets.US_ASCII));
        if (!signature.verify(Base64.getUrlDecoder().decode(a[4]))) throw new Exception("激活码无效，请检查后重试");
        return new long[]{start, end};
    }
    static void activate(String code, String key, long now) throws Exception {
        long[] window = verify(code, key);
        if (now < window[0]) throw new Exception("设备时间早于签发时间，请检查系统时间");
        if (now >= window[1]) throw new Exception("激活码已过期，请获取新的激活码");
    }
    static boolean remembered(String code, String key, long activatedAt, long now) {
        try {
            long[] window = verify(code, key);
            return activatedAt >= window[0] && activatedAt < window[1] && now >= activatedAt;
        } catch (Exception e) { return false; }
    }
    public static void main(String[] args) throws Exception {
        String code = args[0], key = args[1]; long issued = verify(code, key)[0];
        activate(code,key,issued); activate(code,key,issued+599);
        for (long now : new long[]{issued-1,issued+600}) {
            boolean rejected=false; try { activate(code,key,now); } catch (Exception e) { rejected=true; }
            if (!rejected) throw new AssertionError("invalid redemption time accepted");
        }
        String[] a=code.split("\\."); a[3]=(a[3].charAt(0)=='0'?"1":"0")+a[3].substring(1);
        boolean rejected=false;try{verify(String.join(".",a),key);}catch(Exception e){rejected=true;}
        if(!rejected)throw new AssertionError("tampered grant accepted");
        if(!remembered(code,key,issued+20,issued+999999)||remembered(code,key,issued+600,issued+601))
            throw new AssertionError("remembered activation boundary");
        System.out.println("PASS: signed10-minute grant, expiry/future/tamper rejection, permanent remembered activation");
    }
}
