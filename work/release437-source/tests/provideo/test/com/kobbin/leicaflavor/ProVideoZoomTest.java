package com.kobbin.leicaflavor;
import java.util.Arrays;
public final class ProVideoZoomTest {
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    public static void main(String[] args) {
        float[] source={.6f,1f,3.2f,4.3f};
        float[] adjusted=LeicaFlavor.proVideoRearStops("pudding",180,0,source);
        check(adjusted!=source && Arrays.equals(adjusted,new float[]{.6f,1f,2.6f,4.3f}));
        check(Arrays.equals(source,new float[]{.6f,1f,3.2f,4.3f}));
        check(source[2]==3.2f && adjusted[2]==2.6f);
        check(LeicaFlavor.proVideoRearStops("pudding",180,1,source)==source);
        check(LeicaFlavor.proVideoRearStops("pudding",180,2,source)==source);
        check(LeicaFlavor.proVideoRearStops("pudding",167,0,source)==source);
        check(LeicaFlavor.proVideoRearStops("pandora",180,0,source)==source);
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,null)==null);
        float[] missing={.6f,1f,2.6f,4.3f};
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,missing)==missing);
        float[] invalid={.6f,1f,2.8f,3.2f};
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,invalid)==invalid);
        float[] otherSorted={.7f,1f,3.2f,4.3f};
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,otherSorted)==otherSorted);
        float[] special={.7f,1f,3.2f};
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,special)==special);
        float[] boundaries={1f,3.2f};
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,boundaries)==boundaries);
        check(LeicaFlavor.proVideoRearStops("pudding",180,1,source)==source);
        check(LeicaFlavor.proVideoRearStops("pudding",180,0,source)!=source);
        System.out.println("PASS actual shared U result policy: rear/front/rear, exact source, order and other scope");
    }
}
