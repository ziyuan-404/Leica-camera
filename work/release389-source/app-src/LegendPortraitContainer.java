package com.kobbin.leicaflavor;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Rebase genuine Legend assets when the OEM appends its portrait tail after their directory. */
final class LegendPortraitContainer {
    private static final byte[] XMP = "http://ns.adobe.com/xap/1.0/\0".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] FOOTER = "MCBOKEHENCRYPT".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] DEPTH_HEADER = {
            'M','C','B','O','K','E','H','S','O','T',0,0,0,0,0,0
    };
    private static final byte[] DEPTH_EOT = {
            'M','C','B','O','K','E','H','E','O','T',0,0,0,0,0,0
    };
    private static final int ENCRYPT_HEADER_BYTES = 32;
    private static final int ENCRYPT_SIZE_OFFSET = 16;
    private static final int MAX_JPEG_HEADER = 1048576;
    private static final Pattern ITEMS=Pattern.compile("<MiContainer:Item\\b([^<>]*)/>");
    private static final Pattern ATTR=Pattern.compile("([A-Za-z_][A-Za-z0-9_.:-]*)=\"([^\"]*)\"");
    private static final Pattern INDENT=Pattern.compile("\\n( +)(?=<)");
    private LegendPortraitContainer() {}

    private static void require(boolean ok,String message) throws IOException {
        if (!ok) throw new IOException(message);
    }
    private static Map<String,String> attributes(String text) throws IOException {
        Map<String,String> result=new HashMap<>(); Matcher m=ATTR.matcher(text);
        while(m.find()) require(result.put(m.group(1),m.group(2))==null,"duplicate XML attribute");
        return result;
    }
    private static int number(String value,int maximum) throws IOException {
        require(value!=null && value.matches("[0-9]{1,10}"),"numeric attribute");
        long n=Long.parseLong(value);require(n<=maximum,"attribute bounds");return (int)n;
    }
    private static int u16(byte[] b,int p) { return (b[p]&255)*256+(b[p+1]&255); }
    private static long u32le(byte[] b,int p) {
        return (b[p]&255L)|((b[p+1]&255L)<<8)|((b[p+2]&255L)<<16)|((b[p+3]&255L)<<24);
    }
    private static boolean zeros(byte[] b,int p,int count) {
        if(p<0 || p>b.length-count)return false;
        for(int i=0;i<count;i++)if(b[p+i]!=0)return false;
        return true;
    }
    private static boolean starts(byte[] b,int p,byte[] value) {
        if(p<0 || p>b.length-value.length)return false;
        for(int i=0;i<value.length;i++)if(b[p+i]!=value[i])return false;
        return true;
    }
    private static String hash(byte[] b,int p,int count) throws IOException {
        try {
            MessageDigest digest=MessageDigest.getInstance("SHA-256");digest.update(b,p,count);
            StringBuilder s=new StringBuilder(64);
            for(byte v:digest.digest()){int n=v&255;s.append(Character.forDigit(n>>>4,16)).append(Character.forDigit(n&15,16));}
            return s.toString();
        } catch(java.security.NoSuchAlgorithmException e) { throw new IOException(e); }
    }
    private static int[] primaryXmp(byte[] b) throws IOException {
        require(b.length>=4 && (b[0]&255)==255 && (b[1]&255)==216,"JPEG header");
        int p=2;int[] found=null;int limit=Math.min(b.length,MAX_JPEG_HEADER);
        while(p+4<=limit) {
            require((b[p]&255)==255,"JPEG marker");int marker=b[p+1]&255;
            if(marker==218 || marker==217)break;
            require(marker!=0 && marker!=255 && marker!=216,"JPEG segment marker");
            int size=u16(b,p+2);require(size>=2 && p<=limit-2-size,"JPEG segment bounds");
            if(marker==225 && size>=2+XMP.length && starts(b,p+4,XMP)) {
                require(found==null,"multiple primary XMP segments");found=new int[]{p+4+XMP.length,size-2-XMP.length};
            }
            p+=2+size;
        }
        return found;
    }

    /**
     * Check the OEM encrypted-depth record only inside the XMP-declared depth payload.
     * Its total byte count is stored little-endian at record+16 and includes the 32-byte
     * record header. Current stock captures use either a header-only 32-byte record or
     * a longer encrypted tail. The MCBOKEHSOT/EOT envelope identifies its native stream.
     */
    static void verifyPortraitFooter(byte[] data,int depthStart,int depthLength) throws IOException {
        require(data!=null && depthStart>=0 && depthLength>=64
                && (long)depthStart+depthLength==data.length,"portrait footer");
        require(starts(data,depthStart,DEPTH_HEADER),"portrait footer");
        int valid=0;
        int depthEnd=depthStart+depthLength;
        for(int p=depthStart+DEPTH_HEADER.length+DEPTH_EOT.length;p<=depthEnd-ENCRYPT_HEADER_BYTES;p++) {
            if(!starts(data,p-DEPTH_EOT.length,DEPTH_EOT) || !starts(data,p,FOOTER))continue;
            if(!zeros(data,p+FOOTER.length,2) || !zeros(data,p+20,12))continue;
            long recordLength=u32le(data,p+ENCRYPT_SIZE_OFFSET);
            if(recordLength<ENCRYPT_HEADER_BYTES || recordLength>depthLength)continue;
            if((long)p+recordLength!=data.length)continue;
            valid++;
        }
        require(valid==1,"portrait footer");
    }
    private static final class Asset {
        final Map<String,String> a;final String tag;final int length,offset,prefix;final String sha;
        Asset(String tag,Map<String,String> a,int maximum) throws IOException {
            this.tag=tag;this.a=a;length=number(a.get("MiItem:length"),maximum);
            offset=number(a.get("MiItem:Offset"),maximum);prefix=number(a.get("MiItem:SHA_length"),1048576);sha=a.get("MiItem:SHA");
            require(length>0 && offset>=length && prefix>0 && prefix<=length && sha!=null && sha.matches("[0-9a-f]{64}"),"asset extent/hash");
        }
        boolean valid(byte[] data,int extra) throws IOException {
            long start=(long)data.length-offset-extra;
            return start>=0 && start+length<=data.length-extra && hash(data,(int)start,prefix).equals(sha);
        }
    }

    /** True only for a Legend asset entry in the first JPEG XMP; no payload validity is implied. */
    static boolean hasLegendAssetDirectory(byte[] original) {
        try {
            require(original!=null && original.length<=268435456,"JPEG size");
            int[] segment=primaryXmp(original);if(segment==null)return false;
            String xml=new String(original,segment[0],segment[1],StandardCharsets.UTF_8);
            require(Arrays.equals(xml.getBytes(StandardCharsets.UTF_8),Arrays.copyOfRange(original,segment[0],segment[0]+segment[1])),"XMP UTF-8");
            Matcher item=ITEMS.matcher(xml);
            while(item.find()) {
                Map<String,String> a=attributes(item.group(1));
                if(!"EOF".equals(a.get("MiItem:OffsetType")))continue;
                String name=a.get("MiItem:name");
                if("Legend.M9".equals(name)||"Legend.MONOPAN".equals(name))return true;
            }
            return false;
        } catch(IOException | RuntimeException rejected) {
            return false;
        }
    }

    /** null means unchanged; rejected inputs and the caller's original array are never modified. */
    static byte[] repair(byte[] original) throws IOException {
        require(original!=null && original.length<=268435456,"JPEG size");
        int[] segment=primaryXmp(original);if(segment==null)return null;
        String xml=new String(original,segment[0],segment[1],StandardCharsets.UTF_8);
        require(Arrays.equals(xml.getBytes(StandardCharsets.UTF_8),Arrays.copyOfRange(original,segment[0],segment[0]+segment[1])),"XMP UTF-8");
        require(!xml.contains("<!DOCTYPE") && !xml.contains("<!ENTITY"),"XMP declarations");
        List<Asset> assets=new ArrayList<>();Matcher item=ITEMS.matcher(xml);Map<String,Asset> names=new HashMap<>();
        while(item.find()) {
            Map<String,String> a=attributes(item.group(1));if(!"EOF".equals(a.get("MiItem:OffsetType")))continue;
            require(assets.size()<2,"asset count");Asset v=new Asset(item.group(),a,original.length);
            String name=a.get("MiItem:name");require(names.put(name,v)==null,"duplicate asset");assets.add(v);
        }
        if(assets.isEmpty())return null;
        boolean normal=true;for(Asset a:assets)normal &= a.valid(original,0);
        if(normal)return null;
        if(names.containsKey("Legend.MONOPAN")) {
            require(assets.size()==1 && names.containsKey("Legend.MONOPAN"),"MONOPAN assets");
            require("image/jpeg".equals(names.get("Legend.MONOPAN").a.get("MiItem:Mime")),"MONOPAN MIME");
        } else {
            require(assets.size()==2 && names.containsKey("Legend.M9") && names.containsKey("Legend.M9.meta"),"M9 assets");
            Asset raw=names.get("Legend.M9");require("image/mipiraw10".equals(raw.a.get("MiItem:Mime")) && raw.length==15728640,"M9 RAW contract");
            require("meta/protobuf".equals(names.get("Legend.M9.meta").a.get("MiItem:Mime")),"M9 metadata contract");
        }
        Matcher meta=Pattern.compile("\\b[A-Za-z_][A-Za-z0-9_.-]*:XMPMeta=\"([^\"]*)\"").matcher(xml);
        require(meta.find(),"portrait metadata absent");String depth=meta.group(1);
        require(!meta.find(),"duplicate portrait metadata");
        // Decode only predefined entities; no XML parser or external entity expansion is used.
        depth=depth.replace("&quot;","\"").replace("&apos;","'").replace("&lt;","<").replace("&gt;",">").replace("&amp;","&");
        Matcher dm=Pattern.compile("<depthmap\\b([^<>]*)/>").matcher(depth);require(dm.find(),"portrait depth map");
        Map<String,String> d=attributes(dm.group(1));require(!dm.find(),"duplicate depth map");
        require("4".equals(d.get("version")),"portrait version");
        int rawLength=number(d.get("rawlength"),original.length),depthLength=number(d.get("depthlength"),original.length);
        int delta=number(d.get("rawoffset"),original.length),depthOffset=number(d.get("depthoffset"),original.length);
        require(rawLength>2 && depthLength>32 && (long)rawLength+depthLength==delta && depthOffset==depthLength,"portrait extents");
        int portraitStart=original.length-delta;
        require(portraitStart>segment[0]+segment[1] && starts(original,portraitStart,new byte[]{(byte)255,(byte)216}),"portrait sharp JPEG");
        int depthStart=portraitStart+rawLength;
        verifyPortraitFooter(original,depthStart,depthLength);
        List<int[]> spans=new ArrayList<>();for(Asset a:assets) {
            require(a.valid(original,delta),"genuine Legend prefix mismatch");int start=original.length-delta-a.offset;
            require(start>segment[0]+segment[1],"Legend payload overlaps XMP");spans.add(new int[]{start,start+a.length});
        }
        java.util.Collections.sort(spans,(a,b)->Integer.compare(a[0],b[0]));
        require(spans.get(spans.size()-1)[1]==portraitStart,"Legend tail boundary");
        for(int i=1;i<spans.size();i++)require(spans.get(i-1)[1]==spans.get(i)[0],"Legend payload order");
        StringBuffer replaced=new StringBuffer();item=ITEMS.matcher(xml);
        while(item.find()) {
            Map<String,String> a=attributes(item.group(1));String tag=item.group();
            if("EOF".equals(a.get("MiItem:OffsetType"))) {
                Asset asset=names.get(a.get("MiItem:name"));require(asset!=null,"unknown asset");
                long newOffset=(long)asset.offset+delta;require(newOffset<=original.length,"rebased offset bounds");
                tag=tag.replace("MiItem:Offset=\""+asset.offset+"\"","MiItem:Offset=\""+newOffset+"\"");
            }
            item.appendReplacement(replaced,Matcher.quoteReplacement(tag));
        }
        item.appendTail(replaced);String updated=replaced.toString();
        int growth=updated.getBytes(StandardCharsets.UTF_8).length-segment[1];require(growth>=0 && growth<=64,"offset size growth");
        if(growth>0) {
            // Keep all file and portrait offsets stable by consuming XML indentation only.
            Matcher padding=INDENT.matcher(updated);List<int[]> spaces=new ArrayList<>();
            while(padding.find())spaces.add(new int[]{padding.start(1),padding.end(1)});
            StringBuilder compact=new StringBuilder(updated);int left=growth;
            for(int i=spaces.size()-1;i>=0 && left>0;i--) {
                int[] span=spaces.get(i);int take=Math.min(left,span[1]-span[0]);compact.delete(span[1]-take,span[1]);left-=take;
            }
            require(left==0,"XMP indentation space");updated=compact.toString();
        }
        byte[] replacement=updated.getBytes(StandardCharsets.UTF_8);require(replacement.length==segment[1],"fixed XMP size");
        byte[] result=original.clone();System.arraycopy(replacement,0,result,segment[0],replacement.length);
        Matcher verified=ITEMS.matcher(updated);int count=0;
        while(verified.find()) {Map<String,String>a=attributes(verified.group(1));if(!"EOF".equals(a.get("MiItem:OffsetType")))continue;
            require(new Asset(verified.group(),a,result.length).valid(result,0),"repaired asset verification");count++;}
        require(count==assets.size(),"repaired asset count");return result;
    }
}
