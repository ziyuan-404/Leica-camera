package com.kobbin.leicaflavor;

final class MeasuredWarmFallbackTest {
    public static void main(String[] args) {
        M9NeutralCorrection.Model model = new M9NeutralCorrection.Model();
        for (int sensor : new int[]{0, 1, 2, 3}) {
            for (boolean currentV1 : new boolean[]{false, true}) {
                for (boolean warm : new boolean[]{false, true}) {
                    for (int bins = 0; bins <= 6; bins++) {
                        model.sensorType = sensor;
                        model.currentV1Raw = currentV1;
                        model.warmRestore = warm;
                        model.strongWarmBins = bins;
                        boolean expected = sensor == 1 && currentV1 && warm && bins >= 3;
                        if (model.measuredMainWarmRestore() != expected) {
                            throw new AssertionError(sensor + "/" + currentV1 + "/" + warm + "/" + bins);
                        }
                    }
                }
            }
        }
        System.out.println("PASS measured V1 main-camera warm fallback gate");
    }
}
