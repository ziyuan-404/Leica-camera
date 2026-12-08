package com.kobbin.leicaflavor;

import com.kobbin.leicaflavor.hkbottomcandidate.resources.R;
import java.io.File;
import java.io.InputStream;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Exact hash and package-ID contract for the added bottom-overlay resource sidecar. */
final class BottomControlResourcesContract {
    static final String SHA256 = "4c44e4c27d419391cf86a9bea3766a57772bd75baacdd0d6e2b6329687892c42";
    static final long SIZE = 13700L;
    private static final Object LOCK = new Object();
    private static volatile boolean verified;

    private BottomControlResourcesContract() {}

    static void verify(String path) throws Exception {
        if (path == null || path.isEmpty()) throw new SecurityException("bottom resource path missing");
        File file = new File(path);
        if (!file.isAbsolute() || !file.isFile() || Files.isSymbolicLink(file.toPath()) || file.length() != SIZE
                || !SHA256.equals(sha256(file)))
            throw new SecurityException("bottom resource sidecar identity/hash mismatch");
        if ((R.layout.hk_legendary_bottom_overlay_candidate >>> 24) != 0x80
                || (R.id.hk_candidate_bottom_owner_tag >>> 24) != 0x80
                || (R.drawable.hk_candidate_m3_state >>> 24) != 0x80
                || (R.drawable.hk_candidate_m9_state >>> 24) != 0x80
                || (R.drawable.hk_candidate_m10r_state >>> 24) != 0x80)
            throw new SecurityException("bottom resource sidecar package ID changed");
        synchronized (LOCK) {
            if (verified) return;
            Set<String> entries = new HashSet<>();
            try (ZipFile zip = new ZipFile(file)) {
                Enumeration<? extends ZipEntry> all = zip.entries();
                while (all.hasMoreElements()) {
                    ZipEntry entry = all.nextElement();
                    if (!entry.isDirectory()) entries.add(entry.getName());
                }
            }
            if (!entries.contains("AndroidManifest.xml") || !entries.contains("resources.arsc")
                    || !entries.contains("res/layout/hk_legendary_bottom_overlay_candidate.xml")
                    || !entries.contains("res/drawable/hk_candidate_m3_state.xml")
                    || !entries.contains("res/drawable/hk_candidate_m9_state.xml")
                    || !entries.contains("res/drawable/hk_candidate_m10r_state.xml"))
                throw new SecurityException("bottom sidecar lacks its pinned resource closure");
            for (String entry : entries) {
                if (entry.startsWith("lib/") || entry.startsWith("assets/")
                        || entry.endsWith(".dex") || entry.endsWith(".class"))
                    throw new SecurityException("bottom sidecar unexpectedly contains executable payload");
            }
            verified = true;
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new java.io.FileInputStream(file)) {
            byte[] bytes = new byte[32768];
            for (int count; (count = input.read(bytes)) != -1;) digest.update(bytes, 0, count);
        }
        StringBuilder result = new StringBuilder();
        for (byte value : digest.digest()) result.append(String.format(java.util.Locale.ROOT, "%02x", value & 255));
        return result.toString();
    }
}
