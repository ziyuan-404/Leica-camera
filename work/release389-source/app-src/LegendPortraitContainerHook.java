package com.kobbin.leicaflavor;

import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XC_MethodHook.MethodHookParam;
import com.kobbin.leicaflavor.compat.XC_MethodHook.Unhook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

/** Repairs the complete in-memory JPEG only inside the OEM Legend XMP serializer. */
final class LegendPortraitContainerHook {
    private static final String TAG = "LeicaPortraitContainer";
    private static final String SCOPE_EXTRA = "leica.portrait.container.scope";
    private static final String CALL_EXTRA = "leica.portrait.container.call";
    private static final int MAX_CAPTURE_BYTES = 268435456;
    private static final int MAX_DIAGNOSTIC_LOGS = 8;
    private static final ThreadLocal<Deque<Scope>> ACTIVE_SCOPES = new ThreadLocal<>();
    private static final List<Unhook> HOOKS = new ArrayList<>();
    private static final AtomicInteger DIAGNOSTIC_LOGS = new AtomicInteger();
    private static boolean installed;

    private LegendPortraitContainerHook() {}

    static synchronized void install(ClassLoader loader, String pkg, String process, String sha) throws Exception {
        if (installed) return;
        if (loader == null || !"com.android.camera".equals(pkg) || !pkg.equals(process)
                || !"a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0".equals(sha))
            throw new SecurityException("Portrait container camera identity");

        Class<?> serializer = Class.forName("Qg.s", false, loader);
        Class<?> parser = Class.forName("Ra.a", false, loader);
        Class<?> result = Class.forName("Qg.s$a", false, loader);
        Class<?> saveTask = Class.forName("p7.c", false, loader);
        Class<?> parallelTask = Class.forName("Rh.r", false, loader);
        for (Class<?> type : new Class<?>[]{serializer, parser, result, saveTask, parallelTask})
            if (type.getClassLoader() != loader) throw new IllegalStateException("Portrait serializer loader");

        Field parserField = serializer.getDeclaredField("a");
        Field inputField = serializer.getDeclaredField("b");
        Field validField = serializer.getDeclaredField("d");
        if (parserField.getType() != parser || inputField.getType() != byte[].class || validField.getType() != boolean.class)
            throw new IllegalStateException("Portrait serializer field ABI");
        parserField.setAccessible(true);
        Method jpegMethod = serializer.getDeclaredMethod("h");
        Method outputMethod = serializer.getDeclaredMethod("i", OutputStream.class);
        Method arrayWriter = parser.getDeclaredMethod("f", byte[].class);
        Method streamWriter = parser.getDeclaredMethod("g", ByteArrayInputStream.class, OutputStream.class);
        Method deferredSave = saveTask.getDeclaredMethod("e", parallelTask, OutputStream.class);
        if (jpegMethod.getReturnType() != result || outputMethod.getReturnType() != void.class
                || arrayWriter.getReturnType() != byte[].class || streamWriter.getReturnType() != boolean.class
                || deferredSave.getReturnType() != void.class)
            throw new IllegalStateException("Portrait serializer method ABI");
        jpegMethod.setAccessible(true);
        outputMethod.setAccessible(true);
        arrayWriter.setAccessible(true);
        streamWriter.setAccessible(true);
        deferredSave.setAccessible(true);

        try {
            HOOKS.add(XposedBridge.hookMethod(jpegMethod, serializerScope(parserField, inputField, validField, serializer, parser, false)));
            HOOKS.add(XposedBridge.hookMethod(outputMethod, serializerScope(parserField, inputField, validField, serializer, parser, true)));
            HOOKS.add(XposedBridge.hookMethod(streamWriter, streamCapture(parserField, serializer, parser)));
            installed = true;
            Log.i(TAG, "installed OEM Ra.a.g inside Qg.s.h/i; captureLimitBytes=" + MAX_CAPTURE_BYTES);
        } catch (Throwable error) {
            for (int i = HOOKS.size() - 1; i >= 0; i--) {
                try { HOOKS.get(i).unhook(); } catch (Throwable ignored) {}
            }
            HOOKS.clear();
            if (error instanceof Exception) throw (Exception) error;
            if (error instanceof Error) throw (Error) error;
            throw new IllegalStateException(error);
        }
    }

    private static XC_MethodHook serializerScope(final Field parserField, final Field inputField,
                                                 final Field validField, final Class<?> serializer,
                                                 final Class<?> parser, final boolean outputPath) {
        return new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.thisObject == null || p.thisObject.getClass() != serializer) return;
                try {
                    Object parserObject = parserField.get(p.thisObject);
                    if (parserObject == null || parserObject.getClass() != parser) return;
                    Object inputValue = inputField.get(p.thisObject);
                    if (!(inputValue instanceof byte[])) return;
                    byte[] input = (byte[]) inputValue;
                    if (!LegendPortraitContainer.hasLegendAssetDirectory(input)) return;
                    if (!validField.getBoolean(p.thisObject)) {
                        logBounded("scopeRefused reason=serializerInvalid inputBytes=" + input.length);
                        return;
                    }
                    OutputStream original = null;
                    StickyOutputStream sticky = null;
                    if (outputPath) {
                        if (p.args == null || p.args.length != 1 || !(p.args[0] instanceof OutputStream)) return;
                        original = (OutputStream) p.args[0];
                        sticky = new StickyOutputStream(original);
                    }
                    Scope scope = new Scope(p.thisObject, parserObject, original, sticky);
                    scope.inputBytes = input.length;
                    p.setObjectExtra(SCOPE_EXTRA, scope);
                    if (outputPath) p.args[0] = sticky;
                    Deque<Scope> stack = ACTIVE_SCOPES.get();
                    if (stack == null) {
                        stack = new ArrayDeque<>();
                        ACTIVE_SCOPES.set(stack);
                    }
                    stack.push(scope);
                } catch (Throwable error) {
                    if (outputPath && p.args != null && p.args.length == 1
                            && p.args[0] instanceof StickyOutputStream) {
                        StickyOutputStream sticky = (StickyOutputStream) p.args[0];
                        p.args[0] = sticky.delegate;
                    }
                    logBounded("scopeSkipped error=" + error.getClass().getSimpleName());
                }
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                Object value = p.getObjectExtra(SCOPE_EXTRA);
                if (!(value instanceof Scope)) return;
                Scope scope = (Scope) value;
                if (outputPath && p.args != null && p.args.length == 1 && p.args[0] == scope.stickyOutput)
                    p.args[0] = scope.originalOutput;
                closeScope(scope);
            }
        };
    }

    private static XC_MethodHook streamCapture(final Field parserField, final Class<?> serializer,
                                                final Class<?> parser) {
        return new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if (p.thisObject == null || p.thisObject.getClass() != parser || p.args == null || p.args.length != 2
                        || !(p.args[0] instanceof ByteArrayInputStream) || !(p.args[1] instanceof OutputStream)) return;
                int inputBytes = ((ByteArrayInputStream) p.args[0]).available();
                Scope scope = currentScope(parserField, serializer, parser, p.thisObject, inputBytes);
                if (scope == null) return;
                try {
                    OutputStream original = (OutputStream) p.args[1];
                    BoundedCapture capture = new BoundedCapture(MAX_CAPTURE_BYTES);
                    GCall call = new GCall(scope, capture, original, inputBytes);
                    p.setObjectExtra(CALL_EXTRA, call);
                    p.args[1] = capture;
                } catch (Throwable error) {
                    logBounded("captureSkipped error=" + error.getClass().getSimpleName());
                }
            }

            @Override protected void afterHookedMethod(MethodHookParam p) {
                Object value = p.getObjectExtra(CALL_EXTRA);
                if (!(value instanceof GCall)) return;
                finishStreamCall(p, (GCall) value, parserField, serializer, parser);
            }
        };
    }

    private static Scope currentScope(Field parserField, Class<?> serializer, Class<?> parser,
                                      Object parserObject, int inputBytes) {
        Deque<Scope> stack = ACTIVE_SCOPES.get();
        if (stack == null || stack.isEmpty()) return null;
        Scope scope = stack.peek();
        if (scope.thread != Thread.currentThread() || scope.serializer.getClass() != serializer
                || scope.parser != parserObject || scope.parser.getClass() != parser) return null;
        try {
            if (parserField.get(scope.serializer) != parserObject) return null;
            // Both OEM serializer entry points create a fresh ByteArrayInputStream over b.
            // Matching the bounded length prevents capturing unrelated same-parser work.
            return scope.inputBytes == inputBytes ? scope : null;
        }
        catch (Throwable ignored) { return null; }
    }

    private static void closeScope(Scope scope) {
        if (scope.thread != Thread.currentThread()) return;
        Deque<Scope> stack = ACTIVE_SCOPES.get();
        if (stack == null) return;
        if (stack.peek() == scope) stack.pop();
        else stack.remove(scope);
        if (stack.isEmpty()) ACTIVE_SCOPES.remove();
    }

    private static void finishStreamCall(MethodHookParam p, GCall call, Field parserField,
                                         Class<?> serializer, Class<?> parser) {
        byte[] captured;
        try {
            captured = call.capture.toByteArray();
        } catch (Throwable error) {
            if (!p.hasThrowable()) p.setThrowable(error);
            logCompletion(call, 0, p.hasThrowable() ? 0 : -1, outcome(p), false, false);
            return;
        }
        if (captured.length == 0) {
            logCompletion(call, 0, 0, outcome(p), false, false);
            return;
        }

        // Preserve any OEM partial write before returning its original exception.
        if (p.hasThrowable()) {
            boolean published = publish(p, call.originalOutput, captured);
            logCompletion(call, captured.length, captured.length, outcome(p), false, published);
            return;
        }

        byte[] completed = captured;
        boolean didRepair = false;
        boolean exactScope = currentScope(parserField, serializer, parser, p.thisObject,
                call.inputBytes) == call.scope;
        if (exactScope && Boolean.TRUE.equals(p.getResult())) {
            try {
                byte[] repaired = LegendPortraitContainer.repair(captured);
                if (repaired != null) {
                    completed = repaired;
                    didRepair = true;
                }
            } catch (IOException rejected) {
                logBounded("repairRejected error=" + rejected.getClass().getSimpleName());
            } catch (RuntimeException rejected) {
                logBounded("repairRejected error=" + rejected.getClass().getSimpleName());
            }
        }
        boolean published = publish(p, call.originalOutput, completed);
        logCompletion(call, captured.length, completed.length, outcome(p), didRepair, published);
    }

    private static boolean publish(MethodHookParam p, OutputStream output, byte[] bytes) {
        try {
            output.write(bytes);
            return true;
        } catch (Throwable error) {
            if (!p.hasThrowable()) p.setThrowable(error);
            logBounded("publishFailed error=" + error.getClass().getSimpleName());
            return false;
        }
    }

    private static String outcome(MethodHookParam p) {
        return p.hasThrowable() ? "throw=" + p.getThrowable().getClass().getSimpleName()
                : "return=" + String.valueOf(p.getResult());
    }

    private static void logCompletion(GCall call, int capturedBytes, int outputBytes,
                                      String outcome, boolean didRepair, boolean published) {
        logBounded("capture inputBytes=" + call.inputBytes + " capturedBytes=" + capturedBytes
                + " outputBytes=" + outputBytes + " " + outcome + " didRepair=" + didRepair
                + " published=" + published);
    }

    private static void logBounded(String message) {
        if (DIAGNOSTIC_LOGS.getAndIncrement() < MAX_DIAGNOSTIC_LOGS) Log.i(TAG, message);
    }

    private static final class Scope {
        final Object serializer;
        final Object parser;
        final OutputStream originalOutput;
        final StickyOutputStream stickyOutput;
        final Thread thread = Thread.currentThread();
        int inputBytes;
        Scope(Object serializer, Object parser, OutputStream originalOutput, StickyOutputStream stickyOutput) {
            this.serializer = serializer;
            this.parser = parser;
            this.originalOutput = originalOutput;
            this.stickyOutput = stickyOutput;
        }
    }

    private static final class GCall {
        final Scope scope;
        final BoundedCapture capture;
        final OutputStream originalOutput;
        final int inputBytes;
        GCall(Scope scope, BoundedCapture capture, OutputStream originalOutput, int inputBytes) {
            this.scope = scope;
            this.capture = capture;
            this.originalOutput = originalOutput;
            this.inputBytes = inputBytes;
        }
    }

    private static final class BoundedCapture extends OutputStream {
        private final ByteArrayOutputStream buffer = new ByteArrayOutputStream(32768);
        private final int maximum;
        BoundedCapture(int maximum) { this.maximum = maximum; }
        @Override public synchronized void write(int value) throws IOException {
            if (buffer.size() >= maximum) throw new CaptureLimitException(maximum);
            buffer.write(value);
        }
        @Override public synchronized void write(byte[] bytes, int offset, int length) throws IOException {
            if (bytes == null) throw new NullPointerException("bytes");
            if (offset < 0 || length < 0 || length > bytes.length - offset) throw new IndexOutOfBoundsException();
            if (length > maximum - buffer.size()) throw new CaptureLimitException(maximum);
            buffer.write(bytes, offset, length);
        }
        synchronized byte[] toByteArray() { return buffer.toByteArray(); }
        private static final class CaptureLimitException extends IOException {
            CaptureLimitException(int maximum) { super("portrait JPEG capture exceeded " + maximum + " bytes"); }
        }
    }

    private static final class StickyOutputStream extends OutputStream {
        private final OutputStream delegate;
        private IOException failure;
        StickyOutputStream(OutputStream delegate) { this.delegate = delegate; }
        private void checkFailure() throws IOException { if (failure != null) throw failure; }
        private void remember(IOException error) throws IOException {
            if (failure == null) failure = error;
            throw failure;
        }
        @Override public void write(int value) throws IOException {
            checkFailure();
            try { delegate.write(value); } catch (IOException error) { remember(error); }
        }
        @Override public void write(byte[] bytes) throws IOException {
            checkFailure();
            try { delegate.write(bytes); } catch (IOException error) { remember(error); }
        }
        @Override public void write(byte[] bytes, int offset, int length) throws IOException {
            checkFailure();
            try { delegate.write(bytes, offset, length); } catch (IOException error) { remember(error); }
        }
        @Override public void flush() throws IOException {
            checkFailure();
            try { delegate.flush(); } catch (IOException error) { remember(error); }
        }
        @Override public void close() throws IOException {
            checkFailure();
            try { delegate.close(); } catch (IOException error) { remember(error); }
        }
    }
}
