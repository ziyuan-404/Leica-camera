package com.kobbin.leicaflavor;

import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteOrder;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;

/** Isolated local style-marker experiment. It has no V2 schema/parser/writer hook. */
public final class M10RStyleMarkerPreserver {
    public static final boolean CANDIDATE_INTEGRATION_ENABLED = true;
    public static final boolean STYLE_MARKER_INTEGRATION_ENABLED = true;

    static final String LEGEND_KEY = "com.xiaomi.sessionparams.legendMode";
    static final String CAMERA_PACKAGE = "com.android.camera";
    static final String CAMERA_SHA = "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0";
    static final byte M10R_LEGEND_VALUE = 3;

    private static final ThreadLocal<Deque<Scope>> SCOPES = new ThreadLocal<Deque<Scope>>() {
        @Override protected Deque<Scope> initialValue() { return new ArrayDeque<>(); }
    };
    private static volatile boolean installed;
    private static final Object DIAGNOSTIC_LOCK = new Object();
    private static final int DIAGNOSTIC_LOG_BUDGET = 48;
    private static int diagnosticLogs;
    private static final String SOURCE_EXIF_BINDING_KEY="m10r-style-source-exif-binding";

    private M10RStyleMarkerPreserver() {}

    /** Bounded save-path status only; never logs MakerNote/JPEG/RAW bytes or image data. */
    private static void diagnostic(String event,String fields) {
        synchronized (DIAGNOSTIC_LOCK) {
            if (diagnosticLogs>=DIAGNOSTIC_LOG_BUDGET) return;
            diagnosticLogs++;
        }
        try { Log.i("LeicaMarkerTrace",event+" "+fields); } catch (Throwable ignored) {}
    }

    private static String modeSummary(Byte mode) {
        return mode==null ? "absent" : "Byte("+mode.byteValue()+")";
    }

    private static int makerNoteEntryCount(byte[] note) {
        try { return M10RStyleExifNoteMerge.countForHostTest(note); }
        catch (Throwable ignored) { return -1; }
    }

    /** Immutable save authorization captured from this builder's exact CaptureResult request. */
    static final class CaptureBinding {
        final Object builder, context, result, request;
        final byte legendMode;
        CaptureBinding(Object builder,Object context,Object result,Object request,byte legendMode) {
            this.builder=builder; this.context=context; this.result=result; this.request=request;
            this.legendMode=legendMode;
        }
    }

    /** Same-photo source EXIF evidence for save paths whose CaptureResult was discarded upstream. */
    static final class SourceExifBinding {
        final Object builder, context, exif, legendDescriptor;
        final byte[] legendBytes;
        SourceExifBinding(Object builder,Object context,Object exif,Object legendDescriptor,byte[] legendBytes) {
            this.builder=builder; this.context=context; this.exif=exif; this.legendDescriptor=legendDescriptor;
            this.legendBytes=legendBytes.clone();
        }
    }

    static final class Scope {
        final CaptureBinding binding;
        final Object exif;
        int exifGetterDepth;
        Object sourceMakerNote;
        byte[] sourceMakerNoteBytes;
        Scope(CaptureBinding binding,Object exif) { this.binding=binding; this.exif=exif; }
    }

    static boolean exactSourceLegendByte3(int format,int count,byte[] bytes) {
        return format==1 && count==1 && bytes!=null && bytes.length==1 && bytes[0]==M10R_LEGEND_VALUE;
    }

    static boolean sourceLegendBindingMatches(Object expectedDescriptor,Object currentDescriptor,int format,int count,
                                              byte[] originalBytes,byte[] currentBytes) {
        return expectedDescriptor!=null && expectedDescriptor==currentDescriptor &&
                exactSourceLegendByte3(format,count,currentBytes) && originalBytes!=null &&
                Arrays.equals(originalBytes,currentBytes);
    }

    static boolean shouldApplySourceExifAfterD(boolean originalThrew,Object binding) {
        return !originalThrew && binding!=null;
    }

    static SourceExifBinding sourceBindingForHostTest(Object builder,Object context,Object exif,Object descriptor,
                                                       int format,int count,byte[] bytes) {
        return builder==null || context==null || exif==null || descriptor==null ||
                !exactSourceLegendByte3(format,count,bytes) ? null : new SourceExifBinding(builder,context,exif,descriptor,bytes);
    }

    static byte[] prepareSourceExifMerge(byte[] sourceNote,OriginalWriterCall writer) throws Throwable {
        if (M10RStyleExifNoteMerge.safeOriginalStyleFallback(sourceNote)==null || writer==null) return null;
        ByteArrayOutputStream staged=new ByteArrayOutputStream();
        writer.write(staged);
        return M10RStyleExifNoteMerge.mergeVerified(sourceNote,staged.toByteArray());
    }

    static boolean replaceMakerNoteDescriptor(HashMap ifd,Object expected,Object replacement) {
        if (ifd==null || expected==null || replacement==null) return false;
        synchronized (ifd) {
            if (ifd.get("MakerNote")!=expected) return false;
            ifd.put("MakerNote",replacement);
            return ifd.get("MakerNote")==replacement;
        }
    }

    private static SourceExifBinding sourceExifBinding(Object builder,Object context,Object exif,
            Class<?> builderClass,Class<?> contextClass,Class<?> exifClass,Class<?> descriptorClass,
            Method exifTag,Field descriptorFormat,Field descriptorCount,Field descriptorBytes) throws Exception {
        if (builder==null || builder.getClass()!=builderClass || context==null || context.getClass()!=contextClass ||
                exif==null || exif.getClass()!=exifClass || builder.getClass().getClassLoader()!=exifClass.getClassLoader() ||
                contextClass.getClassLoader()!=exifClass.getClassLoader()) return null;
        Object descriptor=exifTag.invoke(exif,"legendmode");
        if (descriptor==null || descriptor.getClass()!=descriptorClass || descriptor.getClass().getClassLoader()!=exifClass.getClassLoader()) return null;
        int format=descriptorFormat.getInt(descriptor), count=descriptorCount.getInt(descriptor);
        byte[] bytes=(byte[])descriptorBytes.get(descriptor);
        if (!exactSourceLegendByte3(format,count,bytes)) return null;
        return new SourceExifBinding(builder,context,exif,descriptor,bytes);
    }

    private static boolean sameSourceExifBinding(SourceExifBinding binding,Class<?> builderClass,Class<?> contextClass,
            Class<?> exifClass,Class<?> descriptorClass,Field contextField,Field exifField,Method exifTag,
            Field descriptorFormat,Field descriptorCount,Field descriptorBytes) {
        try {
            if (binding==null || binding.builder.getClass()!=builderClass || binding.context.getClass()!=contextClass ||
                    binding.exif.getClass()!=exifClass || builderClass.getClassLoader()!=exifClass.getClassLoader() ||
                    contextClass.getClassLoader()!=exifClass.getClassLoader() || contextField.get(binding.builder)!=binding.context ||
                    exifField.get(binding.builder)!=binding.exif) return false;
            Object current=exifTag.invoke(binding.exif,"legendmode");
            if (current==null || current.getClass()!=descriptorClass || current.getClass().getClassLoader()!=exifClass.getClassLoader()) return false;
            return sourceLegendBindingMatches(binding.legendDescriptor,current,descriptorFormat.getInt(current),
                    descriptorCount.getInt(current),binding.legendBytes,(byte[])descriptorBytes.get(current));
        } catch (Throwable changed) { return false; }
    }

    private static final class MakerNoteSnapshot {
        final HashMap ifd;
        final Object descriptor;
        final byte[] bytes;
        MakerNoteSnapshot(HashMap ifd,Object descriptor,byte[] bytes) {
            this.ifd=ifd; this.descriptor=descriptor; this.bytes=bytes.clone();
        }
    }

    private static MakerNoteSnapshot makerNoteSnapshot(Object exif,Class<?> descriptorClass,Method exifTag,
            Field descriptorFormat,Field descriptorCount,Field descriptorBytes,Field ifdsField) throws Exception {
        Object descriptor=exifTag.invoke(exif,"MakerNote");
        if (descriptor==null || descriptor.getClass()!=descriptorClass ||
                descriptor.getClass().getClassLoader()!=descriptorClass.getClassLoader()) return null;
        int format=descriptorFormat.getInt(descriptor), count=descriptorCount.getInt(descriptor);
        byte[] bytes=(byte[])descriptorBytes.get(descriptor);
        Object[] ifds=(Object[])ifdsField.get(exif);
        if (format!=7 || bytes==null || bytes.length==0 || count!=bytes.length || ifds.length<=1 ||
                !(ifds[1] instanceof HashMap)) return null;
        HashMap ifd=(HashMap)ifds[1];
        if (ifd.get("MakerNote")!=descriptor) return null;
        return new MakerNoteSnapshot(ifd,descriptor,bytes);
    }

    private static boolean sameMakerNoteSnapshot(Object exif,MakerNoteSnapshot expected,Class<?> descriptorClass,
            Method exifTag,Field descriptorFormat,Field descriptorCount,Field descriptorBytes,Field ifdsField) {
        try {
            MakerNoteSnapshot current=makerNoteSnapshot(exif,descriptorClass,exifTag,descriptorFormat,descriptorCount,descriptorBytes,ifdsField);
            if (current==null || expected==null || current.ifd!=expected.ifd || current.descriptor!=expected.descriptor) return false;
            return Arrays.equals(expected.bytes,current.bytes);
        } catch (Throwable changed) { return false; }
    }

    private static boolean applySourceExifMarker(SourceExifBinding binding,Object actualBuilder,Class<?> builderClass,
            Class<?> contextClass,Class<?> exifClass,Class<?> descriptorClass,Field contextField,Field exifField,
            Method exifTag,Field descriptorFormat,Field descriptorCount,Field descriptorBytes,Field makerNoteIfds,
            Constructor<?> noteConstructor,Method serialize,Constructor<?> writerConstructor,
            Constructor<?> descriptorConstructor) throws Throwable {
        if (binding==null || actualBuilder!=binding.builder ||
                !sameSourceExifBinding(binding,builderClass,contextClass,exifClass,descriptorClass,contextField,
                        exifField,exifTag,descriptorFormat,descriptorCount,descriptorBytes)) return false;
        MakerNoteSnapshot source=makerNoteSnapshot(binding.exif,descriptorClass,exifTag,descriptorFormat,
                descriptorCount,descriptorBytes,makerNoteIfds);
        if (source==null || M10RStyleExifNoteMerge.safeOriginalStyleFallback(source.bytes)==null) return false;
        Object note=noteConstructor.newInstance((Object)source.bytes.clone());
        byte[] merged=prepareSourceExifMerge(source.bytes,output -> {
            Object writer=writerConstructor.newInstance(output,ByteOrder.BIG_ENDIAN);
            XposedBridge.invokeOriginalMethod(serialize,note,new Object[]{writer});
        });
        if (merged==null || !sameSourceExifBinding(binding,builderClass,contextClass,exifClass,descriptorClass,
                contextField,exifField,exifTag,descriptorFormat,descriptorCount,descriptorBytes) ||
                !sameMakerNoteSnapshot(binding.exif,source,descriptorClass,exifTag,descriptorFormat,
                        descriptorCount,descriptorBytes,makerNoteIfds)) return false;
        synchronized (source.ifd) {
            if (!sameSourceExifBinding(binding,builderClass,contextClass,exifClass,descriptorClass,
                    contextField,exifField,exifTag,descriptorFormat,descriptorCount,descriptorBytes) ||
                    !sameMakerNoteSnapshot(binding.exif,source,descriptorClass,exifTag,descriptorFormat,
                            descriptorCount,descriptorBytes,makerNoteIfds)) return false;
            Object replacement=descriptorConstructor.newInstance(7,merged.length,merged.clone());
            return replaceMakerNoteDescriptor(source.ifd,source.descriptor,replacement);
        }
    }

    private static CaptureBinding captureBinding(Object builder,Object context,Object result,Object request,Byte mode) {
        if (builder==null || context==null || !(result instanceof CaptureResult) ||
                !(request instanceof CaptureRequest) || mode==null || mode.byteValue()!=M10R_LEGEND_VALUE) return null;
        return new CaptureBinding(builder,context,result,request,mode.byteValue());
    }

    private static boolean captureBindingMatches(CaptureBinding binding,Object builder,Object context,Object result,
                                                 Object request,Byte actualMode) {
        return binding!=null && binding.legendMode==M10R_LEGEND_VALUE &&
                binding.builder==builder && binding.context==context && binding.result==result &&
                binding.request==request && actualMode!=null && actualMode.byteValue()==binding.legendMode;
    }

    static CaptureBinding captureBindingForHostTest(Object builder,Object context,Object result,Object request,Byte mode) {
        if (builder==null || context==null || result==null || request==null ||
                mode==null || mode.byteValue()!=M10R_LEGEND_VALUE) return null;
        return new CaptureBinding(builder,context,result,request,mode.byteValue());
    }

    static boolean captureBindingMatchesForHostTest(CaptureBinding binding,Object builder,Object context,Object result,
                                                    Object request,Byte mode) {
        return captureBindingMatches(binding,builder,context,result,request,mode);
    }

    interface OriginalWriterCall { void write(OutputStream temporaryOutput) throws Throwable; }

    static final class PreparedStyleOutput {
        final byte[] originalWriterBytes, selectedBytes;
        final boolean mergeApplied;
        PreparedStyleOutput(byte[] originalWriterBytes,byte[] selectedBytes,boolean mergeApplied) {
            this.originalWriterBytes=originalWriterBytes.clone(); this.selectedBytes=selectedBytes.clone();
            this.mergeApplied=mergeApplied;
        }
    }

    static PreparedStyleOutput prepareStyleOutputForHostTest(byte[] sourceNote,CaptureBinding binding,
            Byte mode,OriginalWriterCall writer,boolean enabled) throws Throwable {
        return prepareStyleOutput(sourceNote,binding,mode,writer,enabled);
    }

    static boolean revalidateCaptureBindingForHostTest(CaptureBinding binding,Object builder,Object context,
            Object result,Object request,Byte mode) {
        return captureBindingMatches(binding,builder,context,result,request,mode);
    }

    private static PreparedStyleOutput prepareStyleOutput(byte[] sourceNote,CaptureBinding binding,Byte mode,
            OriginalWriterCall writer,boolean enabled) throws Throwable {
        if (!enabled || binding==null ||
                !captureBindingMatches(binding,binding.builder,binding.context,binding.result,binding.request,mode)) return null;
        if (M10RStyleExifNoteMerge.safeOriginalStyleFallback(sourceNote)==null || writer==null) return null;
        ByteArrayOutputStream staged=new ByteArrayOutputStream();
        writer.write(staged); // One original rf.g.d() call, with only the private memory writer.
        byte[] originalWriterBytes=staged.toByteArray();
        byte[] transformed;
        try { transformed=M10RStyleExifNoteMerge.mergeVerified(sourceNote,originalWriterBytes); }
        catch (Throwable mergeFailure) { transformed=null; }
        // Merge failure is the original 319 rf.g.d() byte sequence, not the older source note.
        return new PreparedStyleOutput(originalWriterBytes,transformed==null?originalWriterBytes:transformed,transformed!=null);
    }

    private static final class WriterTarget {
        final Object writer;
        final ByteArrayOutputStream bytes;
        WriterTarget(Object writer,ByteArrayOutputStream bytes) { this.writer=writer; this.bytes=bytes; }
    }

    interface CommitFaultInjector { void before(String stage,ByteArrayOutputStream target) throws Throwable; }

    static final class CommitFailure extends Exception {
        CommitFailure(String message,Throwable cause) { super(message,cause); }
    }

    private static WriterTarget pristineMemoryWriter(Object object,Class<?> writerClass,Field output,Field order,Field count)
            throws Exception {
        if (object==null || object.getClass()!=writerClass || order.get(object)!=ByteOrder.BIG_ENDIAN || count.getInt(object)!=0)
            return null;
        Object stream=output.get(object);
        if (stream==null || stream.getClass()!=ByteArrayOutputStream.class) return null;
        ByteArrayOutputStream bytes=(ByteArrayOutputStream)stream;
        return bytes.size()==0?new WriterTarget(object,bytes):null;
    }

    /** Any commit error is fatal to this builder call, even if rollback restores the original bytes. */
    private static byte[] commitPrepared(WriterTarget target,byte[] selected,byte[] originalWriterBytes,Field count,
                                         CommitFaultInjector faults) throws CommitFailure {
        if (target==null || selected==null || originalWriterBytes==null)
            throw new CommitFailure("commit inputs missing",null);
        try {
            if (target.bytes.size()!=0 || count.getInt(target.writer)!=0)
                throw new CommitFailure("builder writer ceased to be pristine",null);
        } catch (CommitFailure noTouch) {
            throw noTouch;
        } catch (Throwable preflightFailure) {
            throw new CommitFailure("unable to verify pristine builder writer",preflightFailure);
        }
        try {
            inject(faults,"initial",target.bytes);
            count.setInt(target.writer,0);
            target.bytes.write(originalWriterBytes);
            count.setInt(target.writer,originalWriterBytes.length);
        } catch (Throwable initialFailure) {
            throw rollbackAndFail(target,originalWriterBytes,count,faults,"initial baseline write",initialFailure);
        }
        try {
            inject(faults,"growth",target.bytes);
            target.bytes.write(selected); // Pre-grow while the baseline bytes remain available for rollback.
        } catch (Throwable growthFailure) {
            throw rollbackAndFail(target,originalWriterBytes,count,faults,"growth preflight",growthFailure);
        }
        try {
            target.bytes.reset();
            inject(faults,"selected",target.bytes);
            target.bytes.write(selected);
            count.setInt(target.writer,selected.length);
            return selected;
        } catch (Throwable selectedFailure) {
            throw rollbackAndFail(target,originalWriterBytes,count,faults,"selected write",selectedFailure);
        }
    }

    private static void inject(CommitFaultInjector faults,String stage,ByteArrayOutputStream target) throws Throwable {
        if (faults!=null) faults.before(stage,target);
    }

    private static CommitFailure rollbackAndFail(WriterTarget target,byte[] baseline,Field count,
                                                  CommitFaultInjector faults,String stage,Throwable failure) {
        try {
            target.bytes.reset();
            inject(faults,"restore",target.bytes);
            target.bytes.write(baseline);
            count.setInt(target.writer,baseline.length);
        } catch (Throwable restoreFailure) {
            try { failure.addSuppressed(restoreFailure); } catch (Throwable ignored) { }
            target.bytes.reset();
            try { count.setInt(target.writer,0); } catch (Throwable clearFailure) {
                try { failure.addSuppressed(clearFailure); } catch (Throwable ignored) { }
            }
        }
        return new CommitFailure("marker writer commit aborted at "+stage,failure);
    }

    static byte[] commitPreparedForHostTest(Object object,Class<?> writerClass,Field output,Field order,Field count,
                                            byte[] selected,byte[] originalWriterBytes,CommitFaultInjector faults)
            throws Exception {
        WriterTarget target=pristineMemoryWriter(object,writerClass,output,order,count);
        if (target==null) throw new CommitFailure("host builder writer not pristine",null);
        return commitPrepared(target,selected,originalWriterBytes,count,faults);
    }

    private static Field field(Class<?> owner,String name,Class<?> type) throws Exception {
        Field value=owner.getDeclaredField(name); value.setAccessible(true);
        if (value.getType()!=type) throw new IllegalStateException("Style marker ABI field "+owner.getName()+"."+name);
        return value;
    }

    private static Method method(Class<?> owner,String name,Class<?>... args) throws Exception {
        Method value=owner.getDeclaredMethod(name,args); value.setAccessible(true); return value;
    }

    /** Exact 319 identity/loader guard and same builder/CaptureResult/request scope; no V2 hooks are installed. */
    public static synchronized void install(ClassLoader loader,String packageName,String processName,String cameraSha,
                                            boolean requested) throws Exception {
        if (!requested || installed) return;
        if (loader==null || !CAMERA_PACKAGE.equals(packageName) || !CAMERA_PACKAGE.equals(processName) ||
                !CAMERA_SHA.equals(cameraSha)) throw new SecurityException("M10R style source identity");

        Class<?> saveBuilder=Class.forName("k7.d$a",false,loader), saveContext=Class.forName("k7.d$b",false,loader);
        Class<?> exif=Class.forName("rf.b",false,loader), maker=Class.forName("rf.g",false,loader),
                descriptor=Class.forName("rf.b$d",false,loader);
        Class<?> writer=Class.forName("rf.b$c",false,loader);
        for (Class<?> type:new Class<?>[]{saveBuilder,saveContext,exif,maker,writer,descriptor})
            if (type.getClassLoader()!=loader) throw new IllegalStateException("Style marker defining-loader mismatch");

        Field contextField=field(saveBuilder,"k",saveContext), exifField=field(saveBuilder,"b",exif);
        Field captureResultField=field(saveContext,"a",CaptureResult.class);
        Field descriptorFormat=field(descriptor,"a",int.class), descriptorCount=field(descriptor,"b",int.class),
                descriptorBytes=field(descriptor,"d",byte[].class), makerNoteIfds=field(exif,"f",HashMap[].class);
        Field writerOutput=field(writer,"a",OutputStream.class), writerOrder=field(writer,"b",ByteOrder.class),
                writerCount=field(writer,"c",int.class);
        Method save=method(saveBuilder,"d"), getter=method(exif,"z"), exifTag=method(exif,"i",String.class),
                serialize=method(maker,"d",writer);
        Constructor<?> noteConstructor=maker.getDeclaredConstructor(byte[].class); noteConstructor.setAccessible(true);
        Constructor<?> writerConstructor=writer.getConstructor(OutputStream.class,ByteOrder.class);
        Constructor<?> descriptorConstructor=descriptor.getConstructor(int.class,int.class,byte[].class);
        if (save.getReturnType()!=void.class || getter.getReturnType()!=maker || exifTag.getReturnType()!=descriptor ||
                serialize.getReturnType()!=void.class ||
                !OutputStream.class.isAssignableFrom(writer) || writerConstructor.getDeclaringClass()!=writer)
            throw new IllegalStateException("Style marker method/stream ABI");

        List<XC_MethodHook.Unhook> hooks=new ArrayList<>();
        try {
            hooks.add(XposedBridge.hookMethod(save,new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    try {
                        if (p.thisObject==null || p.thisObject.getClass()!=saveBuilder) {
                            diagnostic("save-entry","builderExact=false"); return;
                        }
                        Object context=contextField.get(p.thisObject);
                        if (context==null || context.getClass()!=saveContext) {
                            diagnostic("save-entry","builderExact=true contextExact=false"); return;
                        }
                        Object result=captureResultField.get(context);
                        // The older request-bound serializer path remains unchanged whenever a CaptureResult exists.
                        // Only the observed null-result save path may use the same builder's original EXIF mode tag.
                        if (result==null) {
                            Object owner=exifField.get(p.thisObject);
                            SourceExifBinding sourceBinding=sourceExifBinding(p.thisObject,context,owner,saveBuilder,
                                    saveContext,exif,descriptor,exifTag,descriptorFormat,descriptorCount,descriptorBytes);
                            if (sourceBinding!=null) {
                                p.setObjectExtra(SOURCE_EXIF_BINDING_KEY,sourceBinding);
                                diagnostic("source-exif-scope","created=true mode=Byte(3)");
                            }
                        }
                        if (!(result instanceof CaptureResult)) {
                            diagnostic("save-entry","builderExact=true contextExact=true resultCapture=false resultPresent="+(result!=null)); return;
                        }
                        CaptureRequest request=((CaptureResult)result).getRequest();
                        if (request==null) {
                            diagnostic("save-entry","builderExact=true contextExact=true resultCapture=true requestPresent=false"); return;
                        }
                        Byte mode;
                        try { mode=request.get(new CaptureRequest.Key<Byte>(LEGEND_KEY,Byte.class)); }
                        catch (Throwable keyReadFailure) {
                            diagnostic("save-request","context=true result=true request=true keyReadError="+keyReadFailure.getClass().getSimpleName()); return;
                        }
                        diagnostic("save-request","context=true result=true request=true keyPresent="+(mode!=null)+" mode="+modeSummary(mode));
                        CaptureBinding binding=captureBinding(p.thisObject,context,result,request,mode);
                        if (binding==null) { diagnostic("save-scope","created=false"); return; }
                        Object owner=exifField.get(p.thisObject);
                        if (owner==null || owner.getClass()!=exif) {
                            diagnostic("save-scope","created=false exifOwnerExact=false"); return;
                        }
                        Scope scope=new Scope(binding,owner);
                        p.setObjectExtra("m10r-style-marker-scope",scope); SCOPES.get().push(scope);
                        diagnostic("save-scope","created=true mode="+modeSummary(mode));
                    } catch (Throwable error) {
                        diagnostic("save-entry","error="+error.getClass().getSimpleName());
                    }
                }
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    Object sourceValue=p.getObjectExtra(SOURCE_EXIF_BINDING_KEY);
                    if (sourceValue instanceof SourceExifBinding) {
                        SourceExifBinding sourceBinding=(SourceExifBinding)sourceValue;
                        if (!shouldApplySourceExifAfterD(p.hasThrowable(),sourceBinding)) {
                            diagnostic("source-exif-merge","applied=false reason=original-threw");
                        } else {
                            try {
                                boolean applied=applySourceExifMarker(sourceBinding,p.thisObject,saveBuilder,saveContext,
                                        exif,descriptor,contextField,exifField,exifTag,descriptorFormat,
                                        descriptorCount,descriptorBytes,makerNoteIfds,noteConstructor,serialize,
                                        writerConstructor,descriptorConstructor);
                                diagnostic("source-exif-merge","applied="+applied);
                            } catch (Throwable error) {
                                diagnostic("source-exif-merge","applied=false error="+error.getClass().getSimpleName());
                            }
                        }
                        p.setObjectExtra(SOURCE_EXIF_BINDING_KEY,null);
                    }
                    Object value=p.getObjectExtra("m10r-style-marker-scope");
                    if (value instanceof Scope) removeScope((Scope)value);
                }
            }));
            hooks.add(XposedBridge.hookMethod(getter,new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    Scope scope=current();
                    if (scope!=null && p.thisObject==scope.exif) {
                        scope.exifGetterDepth++;
                        diagnostic("rf.b.z","observed=true scope=true");
                    }
                }
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    Scope scope=current(); if (scope!=null && p.thisObject==scope.exif && scope.exifGetterDepth>0) scope.exifGetterDepth--;
                }
            }));
            hooks.add(XposedBridge.hookMethod(noteConstructor,new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    Scope scope=current();
                    if (scope==null || scope.exifGetterDepth<=0 || p.args.length!=1 || !(p.args[0] instanceof byte[])) return;
                    scope.sourceMakerNote=p.thisObject; scope.sourceMakerNoteBytes=((byte[])p.args[0]).clone();
                    diagnostic("rf.g-constructor","observed=true sourceBytes="+scope.sourceMakerNoteBytes.length+
                            " sourceEntries="+makerNoteEntryCount(scope.sourceMakerNoteBytes));
                }
            }));
            hooks.add(XposedBridge.hookMethod(serialize,new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws Throwable {
                    Scope scope=current();
                    diagnostic("rf.g-serialize","observed=true scope="+(scope!=null)+
                            " sourceSame="+(scope!=null&&scope.sourceMakerNote==p.thisObject)+
                            " sourceCaptured="+(scope!=null&&scope.sourceMakerNoteBytes!=null)+
                            " writerArgs="+(p.args==null?0:p.args.length));
                    if (!STYLE_MARKER_INTEGRATION_ENABLED || scope==null || p.args.length!=1 ||
                            !writer.isInstance(p.args[0]) || scope.sourceMakerNote!=p.thisObject ||
                            scope.sourceMakerNoteBytes==null ||
                            !sameBuilderRequestBinding(scope,contextField,captureResultField)) return;
                    try {
                        if (M10RStyleExifNoteMerge.safeOriginalStyleFallback(scope.sourceMakerNoteBytes)==null) return;
                    } catch (Throwable noProof) { return; }
                    WriterTarget target;
                    try { target=pristineMemoryWriter(p.args[0],writer,writerOutput,writerOrder,writerCount); }
                    catch (Throwable unknownWriterState) { return; }
                    if (target==null) return;
                    PreparedStyleOutput prepared;
                    try {
                        prepared=prepareStyleOutput(scope.sourceMakerNoteBytes,scope.binding,
                                Byte.valueOf(M10R_LEGEND_VALUE),temporaryOutput -> {
                            Object temporaryWriter=writerConstructor.newInstance(temporaryOutput,ByteOrder.BIG_ENDIAN);
                            XposedBridge.invokeOriginalMethod(serialize,p.thisObject,new Object[]{temporaryWriter});
                        },STYLE_MARKER_INTEGRATION_ENABLED);
                    } catch (Throwable serializationFailure) {
                        diagnostic("rf.g-serialize","writerCompleted=false error="+serializationFailure.getClass().getSimpleName());
                        p.setThrowable(serializationFailure); // No retry; the real builder writer is untouched.
                        return;
                    }
                    if (prepared==null) { diagnostic("rf.g-serialize","prepared=false"); return; } // Stock method runs once.
                    diagnostic("merge-outcome","sourceBytes="+scope.sourceMakerNoteBytes.length+
                            " sourceEntries="+makerNoteEntryCount(scope.sourceMakerNoteBytes)+
                            " baseBytes="+prepared.originalWriterBytes.length+
                            " baseEntries="+makerNoteEntryCount(prepared.originalWriterBytes)+
                            " merged="+prepared.mergeApplied);
                    try {
                        if (!sameBuilderRequestBinding(scope,contextField,captureResultField)) {
                            p.setThrowable(new IllegalStateException("319 save builder/CaptureResult/request changed during EXIF serialization"));
                            return;
                        }
                    } catch (Throwable changedBinding) {
                        p.setThrowable(changedBinding);
                        return;
                    }
                    try {
                        commitPrepared(target,prepared.selectedBytes,prepared.originalWriterBytes,writerCount,null);
                        p.setResult(null);
                    } catch (Throwable commitFailure) {
                        p.setThrowable(commitFailure); // Roll back if possible, then abort; never report empty/partial bytes as success.
                    }
                }
            }));
            installed=true;
            diagnostic("install-ready","saveMethod=k7.d$a.d exifGetter=rf.b.z maker=rf.g.d sourceExif=legendmode3");
        } catch (Throwable error) {
            for (XC_MethodHook.Unhook hook:hooks) hook.unhook();
            if (error instanceof Exception) throw (Exception)error;
            throw new RuntimeException(error);
        }
    }

    private static Scope current() { Deque<Scope> stack=SCOPES.get(); return stack.isEmpty()?null:stack.peek(); }
    private static boolean sameBuilderRequestBinding(Scope scope,Field contextField,Field captureResultField) {
        try {
            if (scope==null) return false;
            CaptureBinding binding=scope.binding;
            if (contextField.get(binding.builder)!=binding.context ||
                    captureResultField.get(binding.context)!=binding.result) return false;
            CaptureRequest currentRequest=((CaptureResult)binding.result).getRequest();
            if (currentRequest!=binding.request) {
                diagnostic("binding-recheck","requestSame=false"); return false;
            }
            Byte actual=currentRequest.get(new CaptureRequest.Key<Byte>(LEGEND_KEY,Byte.class));
            boolean matches=captureBindingMatches(binding,binding.builder,binding.context,binding.result,currentRequest,actual);
            if (!matches) diagnostic("binding-recheck","requestSame=true keyPresent="+(actual!=null)+" mode="+modeSummary(actual));
            return matches;
        } catch (Throwable changedBinding) {
            diagnostic("binding-recheck","error="+changedBinding.getClass().getSimpleName()); return false;
        }
    }

    private static void removeScope(Scope scope) {
        Deque<Scope> stack=SCOPES.get(); stack.removeFirstOccurrence(scope); if (stack.isEmpty()) SCOPES.remove();
    }

    static boolean installHookDisabledForHostTest(ClassLoader loader,String packageName,String processName,String sha)
            throws Exception {
        install(loader,packageName,processName,sha,CANDIDATE_INTEGRATION_ENABLED);
        return !installed;
    }
}
