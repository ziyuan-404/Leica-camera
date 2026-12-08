package com.kobbin.leicaflavor;

public final class BokehStreamDiagnosticsTest {
    public static void main(String[] args) {
        byte[] valid={0x5a,0x5a,0,0,42};
        assert BokehStreamDiagnostics.summary(null).equals("absent");
        assert BokehStreamDiagnostics.summary("wrong").equals("non-byte-array");
        assert BokehStreamDiagnostics.summary(new byte[3]).equals("bytes=3 header=short");
        assert BokehStreamDiagnostics.summary(valid).equals("bytes=5 header=0x5a5a");
        byte[] snap=BokehStreamDiagnostics.snapshot(valid);
        valid[4]=41;
        assert BokehStreamDiagnostics.comparison(snap,valid).equals("different");
        assert BokehStreamDiagnostics.comparison(snap,snap.clone()).equals("equal");
        assert BokehStreamDiagnostics.snapshot(new byte[4097])==null;
        assert BokehStreamDiagnostics.comparison(new byte[4097],new byte[0]).equals("oversize");
        assert BokehStreamDiagnostics.comparison(null,valid).equals("unavailable");
        System.out.println("BokehStreamDiagnostics: PASS");
    }
}
