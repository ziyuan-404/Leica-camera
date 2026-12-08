package com.kobbin.leicaflavor;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Disconnected host candidate for the 319 MakerNote serialization seam.
 * A caller may use a non-null result only after rf.g.d() completed in memory.
 */
public final class M10RStyleExifNoteMerge {
    public static final boolean CANDIDATE_ENABLED = true;

    private static final byte[] PREFIX = {'X','i','a','o','m','i',0};
    private static final int[] WIDTH = {0,1,1,2,4,8,1,1,2,4,8,4,8};
    private static final int[] HDR_IDS = {1,2,3,4,5};
    private static final int[] HDR_TYPES = {4,4,4,11,4};
    private static final int[] MARKER_IDS = {49,50,51};
    private static final int[] MARKER_VALUES = {0,3,0};

    private M10RStyleExifNoteMerge() {}

    /** Default-off style-only entry. Final JPEG/RAW/meta acceptance is a separate save-time audit. */
    public static byte[] mergeDefaultOff(byte[] sourceNote, byte[] completedOriginalHdrNote) {
        return CANDIDATE_ENABLED ? mergeVerified(sourceNote, completedOriginalHdrNote) : null;
    }

    /** Used only behind the parent hook's separate default-off switch and exact capture-binding gate. */
    static byte[] mergeVerified(byte[] sourceNote, byte[] completedOriginalHdrNote) {
        return merge(sourceNote, completedOriginalHdrNote);
    }

    /** Preflight validator for an M9-style note; refuses malformed or V2/reserved notes before serialization. */
    static byte[] safeOriginalStyleFallback(byte[] sourceNote) {
        try {
            Note source=parse(sourceNote,true);
            if (source.version!=1 || source.littleEndian || source.entries.isEmpty()) return null;
            for (Entry entry:source.entries) if (isReserved(entry.id)) return null;
            return sourceNote.clone();
        } catch (IOException | RuntimeException rejected) {
            return null;
        }
    }

    /** Host-only toggle; never called from the production source tree. */
    static byte[] mergeForHostTest(byte[] sourceNote, byte[] completedOriginalHdrNote, boolean enableForTest) {
        return enableForTest ? merge(sourceNote, completedOriginalHdrNote) : null;
    }

    private static byte[] merge(byte[] sourceBytes, byte[] baseBytes) {
        try {
            Note source=parse(sourceBytes, true);
            // rf.g.d() always appends a four-byte zero trailer; accept only
            // that exact pinned writer convention for the staged base.
            Note base=parse(baseBytes, true);
            if (source.version!=1 || base.version!=source.version || source.littleEndian || base.littleEndian ||
                    source.entries.isEmpty() || base.entries.size()!=5 || !base.zeroTrailer) return null;

            Set<Integer> baseIds=new HashSet<>();
            for (int i=0;i<HDR_IDS.length;i++) {
                Entry entry=find(base, HDR_IDS[i]);
                if (entry==null || entry.type!=HDR_TYPES[i] || entry.count!=1 || entry.value.length!=4 ||
                        !baseIds.add(entry.id)) return null;
            }
            if (baseIds.size()!=base.entries.size()) return null;
            for (Entry e:source.entries) {
                if (isReserved(e.id)) return null;
                int hdr=indexOf(HDR_IDS,e.id);
                if (hdr>=0 && (e.type!=HDR_TYPES[hdr] || e.count!=1 || e.value.length!=4)) return null;
            }
            for (Entry e:base.entries) if (isReserved(e.id)) return null;

            List<Entry> outputEntries=new ArrayList<>(base.entries);
            for (Entry e:source.entries) {
                if (indexOf(HDR_IDS,e.id)>=0) continue; // rf.g.d() intentionally rewrote these HDR values.
                if (baseIds.contains(e.id) || contains(outputEntries,e.id)) return null;
                outputEntries.add(e);
            }
            for (int i=0;i<MARKER_IDS.length;i++) outputEntries.add(longEntry(MARKER_IDS[i],MARKER_VALUES[i]));
            return encode(new Note(source.version,false,outputEntries,base.zeroTrailer));
        } catch (IOException | RuntimeException rejected) {
            return null;
        }
    }

    private static final class Entry {
        final int id,type,count;
        final byte[] value, rawBlock;
        Entry(int id,int type,int count,byte[] value,byte[] rawBlock) {
            this.id=id; this.type=type; this.count=count; this.value=value; this.rawBlock=rawBlock;
        }
    }

    private static final class Note {
        final int version;
        final boolean littleEndian, zeroTrailer;
        final List<Entry> entries;
        Note(int version,boolean littleEndian,List<Entry> entries,boolean zeroTrailer) {
            this.version=version; this.littleEndian=littleEndian; this.entries=entries; this.zeroTrailer=zeroTrailer;
        }
    }

    private static Note parse(byte[] input, boolean allowZeroTrailer) throws IOException {
        if (input==null || input.length<12 || input.length>65535) throw new IOException("note size");
        for (int i=0;i<PREFIX.length;i++) if (input[i]!=PREFIX[i]) throw new IOException("prefix");
        int version=input[7]&255;
        if (version!=1) throw new IOException("unsupported note version");
        boolean little;
        if (input[8]=='M' && input[9]=='M') little=false;
        else if (input[8]=='I' && input[9]=='I') little=true;
        else throw new IOException("byte order");
        int count=readU16(input,10,little);
        if (count==0 || count>256) throw new IOException("entry count");
        long cursor=12;
        List<Entry> entries=new ArrayList<>(); Set<Integer> seen=new HashSet<>();
        for (int i=0;i<count;i++) {
            if (cursor+8>input.length) throw new IOException("truncated entry header");
            int start=(int)cursor;
            int id=readU16(input,start,little), type=readU16(input,start+2,little);
            long n=readU32(input,start+4,little);
            if (id==0 || !seen.add(id) || type<=0 || type>=WIDTH.length || n==0) throw new IOException("entry header");
            long valueLength=n*WIDTH[type];
            if (valueLength>4) throw new IOException("out-of-line value");
            long blockLength=8+Math.max(4L,valueLength);
            if (cursor+blockLength>input.length) throw new IOException("truncated entry value");
            int end=(int)(cursor+blockLength);
            entries.add(new Entry(id,type,(int)n,Arrays.copyOfRange(input,start+8,start+8+(int)valueLength),
                    Arrays.copyOfRange(input,start,end)));
            cursor+=blockLength;
        }
        int remaining=input.length-(int)cursor;
        boolean footer=remaining==4 && input[(int)cursor]==0 && input[(int)cursor+1]==0 &&
                input[(int)cursor+2]==0 && input[(int)cursor+3]==0;
        if (remaining!=0 && (!allowZeroTrailer || !footer)) throw new IOException("unknown trailer");
        return new Note(version,little,entries,footer);
    }

    private static byte[] encode(Note note) throws IOException {
        if (note.version!=1 || note.littleEndian || note.entries.size()>256) throw new IOException("output header");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        out.write(PREFIX); out.write(note.version); out.write('M'); out.write('M');
        writeU16(out,note.entries.size(),false);
        Set<Integer> seen=new HashSet<>();
        for (Entry e:note.entries) {
            if (!seen.add(e.id) || e.rawBlock.length!=8+Math.max(4,e.value.length)) throw new IOException("output entry");
            out.write(e.rawBlock);
        }
        if (note.zeroTrailer) out.write(new byte[4]);
        if (out.size()>65535) throw new IOException("output too large");
        return out.toByteArray();
    }

    private static Entry longEntry(int id,int value) throws IOException {
        ByteArrayOutputStream out=new ByteArrayOutputStream(12);
        writeU16(out,id,false); writeU16(out,4,false); writeU32(out,1,false); writeU32(out,value,false);
        byte[] block=out.toByteArray();
        return new Entry(id,4,1,Arrays.copyOfRange(block,8,12),block);
    }

    private static int readU16(byte[] b,int p,boolean little) {
        int a=b[p]&255,c=b[p+1]&255; return little ? a|(c<<8) : (a<<8)|c;
    }

    private static long readU32(byte[] b,int p,boolean little) {
        long a=b[p]&255L,c=b[p+1]&255L,d=b[p+2]&255L,e=b[p+3]&255L;
        return little ? a|(c<<8)|(d<<16)|(e<<24) : (a<<24)|(c<<16)|(d<<8)|e;
    }

    private static void writeU16(ByteArrayOutputStream out,int v,boolean little) {
        if (little) { out.write(v); out.write(v>>>8); } else { out.write(v>>>8); out.write(v); }
    }

    private static void writeU32(ByteArrayOutputStream out,int v,boolean little) {
        if (little) { out.write(v); out.write(v>>>8); out.write(v>>>16); out.write(v>>>24); }
        else { out.write(v>>>24); out.write(v>>>16); out.write(v>>>8); out.write(v); }
    }

    private static boolean isReserved(int id) { return id>=43 && id<=52; }
    private static int indexOf(int[] values,int wanted) { for (int i=0;i<values.length;i++) if (values[i]==wanted) return i; return -1; }
    private static Entry find(Note note,int id) { for (Entry e:note.entries) if (e.id==id) return e; return null; }
    private static boolean contains(List<Entry> entries,int id) { for (Entry e:entries) if (e.id==id) return true; return false; }
    // Package-private host inspection helpers; not part of an app integration path.
    static int countForHostTest(byte[] note) throws IOException { return parse(note,true).entries.size(); }
    static int findBlockStartForHostTest(byte[] note,int wantedId) throws IOException {
        Note parsed=parse(note,true); int cursor=12;
        for (Entry e:parsed.entries) { if (e.id==wantedId) return cursor; cursor+=e.rawBlock.length; }
        return -1;
    }
    static int findBlockLengthForHostTest(byte[] note,int wantedId) throws IOException {
        Note parsed=parse(note,true); Entry e=find(parsed,wantedId); return e==null?-1:e.rawBlock.length;
    }
    static int valueForHostTest(byte[] note,int wantedId) throws IOException {
        Note parsed=parse(note,true); Entry e=find(parsed,wantedId);
        if (e==null || e.value.length!=4) return Integer.MIN_VALUE;
        return (int)readU32(e.value,0,parsed.littleEndian);
    }
    static int typeForHostTest(byte[] note,int wantedId) throws IOException { Entry e=find(parse(note,true),wantedId); return e==null?-1:e.type; }
    static int countValueForHostTest(byte[] note,int wantedId) throws IOException { Entry e=find(parse(note,true),wantedId); return e==null?-1:e.count; }
}
