package com.kobbin.leicaflavor;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.ColorSpace;
import android.graphics.Paint;
import android.graphics.Rect;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;

// Ported from the supplied M9 neutral v0.1.6 DEX; keep its measured thresholds unchanged.
public final class M9NeutralCorrection {
    private static final int BINS = 6;
    private static final int MAX = 1024;
    private static final double[] TELE_RED = {-0.1023d, -0.0594d, -0.1007d, -0.0684d, -0.03d, -0.0582d};
    private static final double[] TELE_BLUE = {-0.1182d, -0.0529d, -0.0093d, -0.0139d, -0.0164d, 0.0d};
    // Warming restore: cloud V1 output can drop blue by ~0.4 log on neutral
    // references. The cooling-artifact thresholds cannot express that, so a
    // separate bounded branch restores the camera's own white balance.
    private static final double WARM_CAP = 0.5d;
    private static final double WARM_MIN_DRIFT = 0.02d;
    private static final double WARM_BLUE_MIN = 0.03d;
    private static final double MEASURED_MIN_DRIFT = 0.07d;
    private static final double MEASURED_MAX_CORRECTION = 0.25d;

    public static final class Model {
        public int activeBins;
        public long correctedPixels;
        public int fieldHeight;
        public int fieldWidth;
        public double[] localBlue;
        public double[] localRed;
        public int localTiles;
        public int referenceHeight;
        public float[] referenceProduct;
        public int referenceWidth;
        public int samples;
        public int sensorType;
        public boolean teleCapture;
        public boolean teleDaylight;
        public int tiles;
        boolean cooledM9Input;
        boolean teleM9Input;
        boolean m10rM9Input;
        boolean currentV1Raw;
        public boolean warmRestore;
        public int warmBins;
        int strongWarmBins;
        private boolean measured;
        private double[] teleHueRed, teleHueBlue;
        private byte[] teleReference;
        private int teleReferenceWidth, teleReferenceHeight;
        int teleHueBins;
        long teleCorrectedPixels;
        double teleAlignment;
        int teleShiftX, teleShiftY;
        boolean teleToneOnly;

        public final double[] red = new double[M9NeutralCorrection.BINS];
        public final double[] blue = new double[M9NeutralCorrection.BINS];

        boolean measuredMainWarmRestore() {
            return sensorType == 1 && currentV1Raw && warmRestore && strongWarmBins >= 3;
        }

        public String summary() {
            return "samples=" + this.samples + " tiles=" + this.tiles + " activeBins=" + this.activeBins + " warm=" + this.warmRestore + " warmBins=" + this.warmBins + " localTiles=" + this.localTiles + " red=" + Arrays.toString(this.red) + " blue=" + Arrays.toString(this.blue);
        }
    }

    private static Bitmap sample(Bitmap bitmap, int i, int i2, int i3, ColorSpace colorSpace) {
        Bitmap bitmapCreateBitmap = Bitmap.createBitmap(i2, i3, Bitmap.Config.ARGB_8888, false, colorSpace);
        new Canvas(bitmapCreateBitmap).drawBitmap(bitmap, new Rect(0, 0, bitmap.getWidth(), i), new Rect(0, 0, i2, i3), new Paint(2));
        return bitmapCreateBitmap;
    }

    private static byte[] pixels(Bitmap bitmap) {
        if (bitmap.getConfig() != Bitmap.Config.ARGB_8888 || bitmap.getRowBytes() != bitmap.getWidth() * 4) {
            throw new IllegalArgumentException("pixel layout");
        }
        byte[] bArr = new byte[bitmap.getByteCount()];
        bitmap.copyPixelsToBuffer(ByteBuffer.wrap(bArr));
        return bArr;
    }

    private static double median(ArrayList<Double> arrayList) {
        Collections.sort(arrayList);
        return arrayList.get(arrayList.size() / 2).doubleValue();
    }

    public static Model estimate(Bitmap bitmap, Bitmap bitmap2, int i, int i2) {
        return estimate(bitmap, bitmap2, i, i2, false);
    }

    static Model estimateMeasured(Bitmap source, Bitmap result, int sourceHeight, int resultHeight) {
        return estimate(source, result, sourceHeight, resultHeight, true);
    }

    private static Model estimate(Bitmap bitmap, Bitmap bitmap2, int i, int i2, boolean measured) {
        ColorSpace sourceColor = bitmap.getColorSpace();
        ColorSpace resultColor = bitmap2.getColorSpace();
        if (sourceColor == null || resultColor == null
                || (!measured && !sourceColor.equals(resultColor))
                || (measured && (sourceColor.getModel() != ColorSpace.Model.RGB
                        || resultColor.getModel() != ColorSpace.Model.RGB))) {
            throw new IllegalArgumentException("different color spaces");
        }
        double width = ((double) bitmap2.getWidth()) / ((double) i2);
        if (Math.abs((((double) bitmap.getWidth()) / ((double) i)) - width) > 0.01d) {
            throw new IllegalArgumentException("frame alignment");
        }
        int i3 = MAX;
        int iMin = Math.min(MAX, i2);
        double d = iMin;
        int iRound = (int) Math.round(width * d);
        if (iRound > MAX) {
            iMin = (int) Math.round((d * 1024.0d) / ((double) iRound));
        } else {
            i3 = iRound;
        }
        Bitmap bitmapSample = sample(bitmap, i, i3, iMin, resultColor);
        Bitmap bitmapSample2 = sample(bitmap2, i2, i3, iMin, resultColor);
        try {
            byte[] bArrPixels = pixels(bitmapSample);
            byte[] bArrPixels2 = pixels(bitmapSample2);
            bitmapSample.recycle();
            bitmapSample2.recycle();
            ArrayList[] arrayListArr = new ArrayList[BINS];
            ArrayList[] arrayListArr2 = new ArrayList[BINS];
            for (int i4 = 0; i4 < BINS; i4++) {
                arrayListArr[i4] = new ArrayList();
                arrayListArr2[i4] = new ArrayList();
            }
            boolean[] zArr = new boolean[64];
            ArrayList[] warmArr = new ArrayList[BINS];
            ArrayList[] warmArr2 = new ArrayList[BINS];
            for (int i4 = 0; i4 < BINS; i4++) {
                warmArr[i4] = new ArrayList();
                warmArr2[i4] = new ArrayList();
            }
            boolean[] warmTiles = new boolean[64];
            int warmSamples = 0;
            Model model = new Model();
            model.measured = measured;
            int i5 = 2;
            while (i5 < iMin - 2) {
                int i6 = 2;
                while (i6 < i3 - 2) {
                    int i7 = ((i5 * i3) + i6) * 4;
                    double d2 = bArrPixels[i7] & 255;
                    int i8 = i7 + 1;
                    ArrayList[] arrayListArr3 = arrayListArr;
                    double d3 = bArrPixels[i8] & 255;
                    int i9 = i7 + 2;
                    ArrayList[] arrayListArr4 = arrayListArr2;
                    double d4 = bArrPixels[i9] & 255;
                    boolean[] zArr2 = zArr;
                    double d5 = bArrPixels2[i7] & 255;
                    int i10 = i5;
                    double d6 = bArrPixels2[i8] & 255;
                    int i11 = i6;
                    byte[] bArr = bArrPixels2;
                    int i12 = i3;
                    double d7 = bArrPixels2[i9] & 255;
                    if (Math.min(d2, Math.min(d3, d4)) >= 30.0d && Math.max(d2, Math.max(d3, d4)) <= 236.0d) {
                        double d8 = d2 / d3;
                        if (Math.abs(d8 - 1.0d) <= 0.12d) {
                            double d9 = d4 / d3;
                            if (Math.abs(d9 - 1.0d) <= 0.12d && Math.min(d5, Math.min(d6, d7)) >= 18.0d && Math.max(d5, Math.max(d6, d7)) <= 240.0d) {
                                double dLog = Math.log(d8) - Math.log(d5 / d6);
                                double dLog2 = Math.log(d9) - Math.log(d7 / d6);
                                if (Math.abs(dLog) <= 0.32d && Math.abs(dLog2) <= 0.32d) {
                                    int iMin2 = Math.min(5, (int) (((((d5 * 0.229d) + (d6 * 0.692d)) + (d7 * 0.079d)) / 256.0d) * 6.0d));
                                    arrayListArr3[iMin2].add(Double.valueOf(dLog));
                                    arrayListArr4[iMin2].add(Double.valueOf(dLog2));
                                    model.samples++;
                                    zArr2[(((i10 * 8) / iMin) * 8) + ((i11 * 8) / i12)] = true;
                                } else if (dLog <= -0.01d && dLog2 >= 0.01d && dLog >= -0.6d && dLog2 <= 0.6d) {
                                    // Warming drift exceeds the cooling-artifact gate; keep it in a
                                    // separate ledger so the restore branch can still estimate it.
                                    int iMin3 = Math.min(5, (int) (((((d5 * 0.229d) + (d6 * 0.692d)) + (d7 * 0.079d)) / 256.0d) * 6.0d));
                                    warmArr[iMin3].add(Double.valueOf(dLog));
                                    warmArr2[iMin3].add(Double.valueOf(dLog2));
                                    warmSamples++;
                                    warmTiles[(((i10 * 8) / iMin) * 8) + ((i11 * 8) / i12)] = true;
                                }
                            }
                        }
                    }
                    i6 = i11 + 3;
                    zArr = zArr2;
                    arrayListArr = arrayListArr3;
                    arrayListArr2 = arrayListArr4;
                    i5 = i10;
                    i3 = i12;
                    bArrPixels2 = bArr;
                }
                i5 += 3;
            }
            ArrayList[] arrayListArr5 = arrayListArr;
            byte[] bArr2 = bArrPixels2;
            int i13 = i3;
            ArrayList[] arrayListArr6 = arrayListArr2;
            boolean[] zArr3 = zArr;
            for (int i14 = 0; i14 < 64; i14++) {
                if (zArr3[i14]) {
                    model.tiles++;
                }
            }
            if (measured) {
                if (model.samples < 600 || model.tiles < BINS)
                    throw new IllegalArgumentException("insufficient neutral reference");
                setMeasuredCorrection(model, arrayListArr5, arrayListArr6);
                return model;
            }
            int warmTileCount = 0;
            for (int i14 = 0; i14 < 64; i14++) {
                if (warmTiles[i14]) {
                    warmTileCount++;
                }
            }
            if ((model.samples < 600 || model.tiles < BINS) && warmSamples >= 600 && warmTileCount >= BINS) {
                arrayListArr5 = warmArr;
                arrayListArr6 = warmArr2;
                zArr3 = warmTiles;
                model.samples = warmSamples;
                model.tiles = warmTileCount;
            }
            if (model.samples >= 600) {
                int i15 = model.tiles;
                if (i15 >= BINS) {
                    boolean[] zArr4 = new boolean[BINS];
                    boolean[] warmBin = new boolean[BINS];
                    double[] warmRed = new double[BINS];
                    double[] warmBlue = new double[BINS];
                    int i16 = 0;
                    int i17 = 0;
                    for (int i18 = BINS; i16 < i18; i18 = BINS) {
                        if (arrayListArr5[i16].size() >= 48) {
                            double dMedian = median(arrayListArr5[i16]);
                            double dMedian2 = median(arrayListArr6[i16]);
                            if (dMedian + dMedian2 < -0.035d && dMedian < 0.08d && dMedian2 < 0.08d) {
                                model.red[i16] = Math.max(-0.3d, Math.min(0.08d, dMedian));
                                model.blue[i16] = Math.max(-0.3d, Math.min(0.08d, dMedian2));
                                model.activeBins++;
                            } else if ((dMedian <= -WARM_MIN_DRIFT || dMedian2 >= WARM_BLUE_MIN) && dMedian2 >= WARM_MIN_DRIFT && dMedian < 0.08d) {
                                warmBin[i16] = true;
                                warmRed[i16] = Math.max(-WARM_CAP, Math.min(0.08d, dMedian));
                                warmBlue[i16] = Math.max(-0.3d, Math.min(WARM_CAP, dMedian2));
                                if (dMedian2 >= 0.08d && Math.abs(dMedian) <= 0.10d) model.strongWarmBins++;
                            }
                            zArr4[i16] = true;
                            i17++;
                        }
                        i16++;
                    }
                    if (i17 < 2) {
                        throw new IllegalArgumentException("insufficient tone coverage");
                    }
                    int warmCount = 0;
                    for (int i18 = 0; i18 < BINS; i18++) {
                        if (warmBin[i18]) {
                            warmCount++;
                        }
                    }
                    if (model.activeBins == 0 && warmCount >= 2) {
                        for (int i18 = 0; i18 < BINS; i18++) {
                            if (warmBin[i18]) {
                                model.red[i18] = warmRed[i18];
                                model.blue[i18] = warmBlue[i18];
                                model.activeBins++;
                            }
                        }
                        model.warmRestore = true;
                        model.warmBins = warmCount;
                    }
                    for (int i19 = 0; i19 < BINS; i19++) {
                        if (!zArr4[i19]) {
                            int i20 = 0;
                            while (!zArr4[i20]) {
                                i20++;
                            }
                            for (int i21 = i20 + 1; i21 < BINS; i21++) {
                                if (zArr4[i21] && Math.abs(i21 - i19) < Math.abs(i20 - i19)) {
                                    i20 = i21;
                                }
                            }
                            model.red[i19] = model.red[i20];
                            model.blue[i19] = model.blue[i20];
                        }
                    }
                    if (model.activeBins > 0) {
                        estimateLocal(model, bArrPixels, bArr2, i13, iMin);
                        model.referenceWidth = i13;
                        model.referenceHeight = iMin;
                        int i22 = i13 * iMin;
                        model.referenceProduct = new float[i22];
                        for (int i23 = 0; i23 < i22; i23++) {
                            int i24 = i23 * 4;
                            int i25 = bArrPixels[i24] & 255;
                            int i26 = bArrPixels[i24 + 1] & 255;
                            int i27 = bArrPixels[i24 + 2] & 255;
                            if (Math.min(i25, Math.min(i26, i27)) >= 25) {
                                model.referenceProduct[i23] = (i25 * i27) / (i26 * i26);
                            }
                        }
                    }
                    return model;
                }
            }
            throw new IllegalArgumentException("insufficient neutral reference");
        } catch (Throwable th) {
            bitmapSample.recycle();
            bitmapSample2.recycle();
            throw th;
        }
    }

    static Model emptyMeasuredModel() {
        Model model = new Model();
        model.measured = true;
        return model;
    }

    // Estimate residual lens drift only after the existing profile has been applied to a small preview.
    static void estimateTeleResidual(Bitmap source, Bitmap result, int sourceHeight, Model model) {
        if (model.sensorType != 3 || source.getColorSpace() == null || result.getColorSpace() == null
                || source.getColorSpace().getModel() != ColorSpace.Model.RGB
                || result.getColorSpace().getModel() != ColorSpace.Model.RGB) return;
        int height = Math.min(512, result.getHeight());
        int width = Math.max(1, Math.round(height * (result.getWidth() / (float)result.getHeight())));
        if (width > 512) { height = Math.max(1, Math.round(height * 512.0f / width)); width = 512; }
        if (width < 16 || height < 16) return;
        Bitmap a = sample(source, sourceHeight, width, height, result.getColorSpace());
        Bitmap b = null;
        try {
            b = sample(result, result.getHeight(), width, height, result.getColorSpace());
            // Existing legacy and neutral correction must precede residual measurement, not be duplicated.
            if (model.activeBins > 0 || !model.measured) apply(b, height, model, 1.0d);
            byte[] input = pixels(a), output = pixels(b);
            if (toneOnly(input, output, width, height)) { model.teleToneOnly = true; return; }
            if (!aligned(input, output, width, height, model)) return;
            @SuppressWarnings("unchecked") ArrayList<Double>[] reds = new ArrayList[12];
            @SuppressWarnings("unchecked") ArrayList<Double>[] blues = new ArrayList[12];
            long[] tiles = new long[12];
            for (int i = 0; i < 12; i++) { reds[i] = new ArrayList<>(); blues[i] = new ArrayList<>(); }
            for (int y = 2; y < height - 2; y += 3) for (int x = 2; x < width - 2; x += 3) {
                int offset = (y * width + x) * 4;
                int ar = input[offset] & 255, ag = input[offset+1] & 255, ab = input[offset+2] & 255;
                int r = output[offset] & 255, g = output[offset+1] & 255, blue = output[offset+2] & 255;
                int lo = Math.min(r, Math.min(g, blue)), hi = Math.max(r, Math.max(g, blue));
                if (Math.min(ar, Math.min(ag, ab)) < 30 || Math.max(ar, Math.max(ag, ab)) > 230
                        || lo < 30 || hi > 230 || hi - lo < hi * 0.12 || hi - lo > hi * 0.60) continue;
                double rd = Math.log((ar + 1.0d) / (ag + 1.0d)) - Math.log((r + 1.0d) / (g + 1.0d));
                double bd = Math.log((ab + 1.0d) / (ag + 1.0d)) - Math.log((blue + 1.0d) / (g + 1.0d));
                if (Math.abs(rd) >= 0.4d || Math.abs(bd) >= 0.4d) continue;
                int sector = hueDegrees(r, g, blue) / 30;
                reds[sector].add(rd); blues[sector].add(bd);
                tiles[sector] |= 1L << ((y * 8 / height) * 8 + x * 8 / width);
            }
            double[] red = new double[12], blue = new double[12];
            int active = 0;
            for (int i = 0; i < 12; i++) {
                if (reds[i].size() < 45 || Long.bitCount(tiles[i]) < 4) continue;
                double rm = median(reds[i]), bm = median(blues[i]);
                ArrayList<Double> spread = new ArrayList<>(reds[i].size());
                // median() sorts both arrays independently, so use per-channel MAD rather than paired samples.
                for (double v : reds[i]) spread.add(Math.abs(v-rm));
                double rmad = median(spread); spread.clear();
                for (double v : blues[i]) spread.add(Math.abs(v-bm));
                if (rmad > 0.085d || median(spread) > 0.085d) continue;
                if (Math.abs(rm) > 0.035d) red[i] = Math.max(-0.06d, Math.min(0.06d, rm * 0.5d));
                if (Math.abs(bm) > 0.035d) blue[i] = Math.max(-0.06d, Math.min(0.06d, bm * 0.5d));
                if (red[i] != 0 || blue[i] != 0) active++;
            }
            if (active == 0) return;
            model.teleHueRed = new double[360]; model.teleHueBlue = new double[360];
            for (int hue = 0; hue < 360; hue++) {
                double coordinate = hue / 30.0d - 0.5d;
                int lower = (int)Math.floor(coordinate); double fraction = coordinate - lower;
                int left = (lower + 12) % 12, right = (left + 1) % 12;
                model.teleHueRed[hue] = Math.exp(red[left] * (1-fraction) + red[right] * fraction);
                model.teleHueBlue[hue] = Math.exp(blue[left] * (1-fraction) + blue[right] * fraction);
            }
            model.teleReference = input; model.teleReferenceWidth = width; model.teleReferenceHeight = height;
            model.teleHueBins = active;
        } finally { a.recycle(); if (b != null) b.recycle(); }
    }

    private static boolean toneOnly(byte[] a, byte[] b, int width, int height) {
        double sx=0, sy=0, sxx=0, sxy=0; int count=0;
        for (int y=2; y<height-2; y+=3) for (int x=2; x<width-2; x+=3) {
            int i=(y*width+x)*4;
            for (int c=0; c<3; c++) {
                int u=a[i+c]&255, v=b[i+c]&255;
                if (u<25 || u>230 || v<20 || v>240) continue;
                double xu=Math.log((u+1.0d)/256), yv=Math.log((v+1.0d)/256);
                sx+=xu; sy+=yv; sxx+=xu*xu; sxy+=xu*yv; count++;
            }
        }
        double denominator=count*sxx-sx*sx;
        if (count<1000 || denominator<1) return false;
        double gamma=(count*sxy-sx*sy)/denominator, offset=(sy-gamma*sx)/count;
        if (gamma<0.5d || gamma>1.8d || Math.abs(offset)>1) return false;
        int good=0, total=0;
        for (int y=2; y<height-2; y+=3) for (int x=2; x<width-2; x+=3) {
            int i=(y*width+x)*4;
            for (int c=0; c<3; c++) {
                int u=a[i+c]&255, v=b[i+c]&255;
                if (u<25 || u>230 || v<20 || v>240) continue;
                double predicted=256*Math.exp(offset+gamma*Math.log((u+1.0d)/256))-1;
                if (Math.abs(predicted-v)<=2.5d) good++;
                total++;
            }
        }
        return total>=1000 && good>=total*0.96d;
    }

    private static double luminance(byte[] image, int pixel) {
        int p=pixel*4;
        return .229d*(image[p]&255)+.692d*(image[p+1]&255)+.079d*(image[p+2]&255);
    }

    private static boolean aligned(byte[] source, byte[] result, int width, int height, Model model) {
        double best=-2, origin=-2; int bestX=0, bestY=0;
        for (int dy=-6; dy<=6; dy+=2) for (int dx=-6; dx<=6; dx+=2) {
            double dot=0, ss=0, tt=0;
            for (int y=8; y<height-8; y+=6) for (int x=8; x<width-8; x+=6) {
                int p=y*width+x, q=(y+dy)*width+x+dx;
                double rx=luminance(result,p+1)-luminance(result,p-1);
                double ry=luminance(result,p+width)-luminance(result,p-width);
                double sx=luminance(source,q+1)-luminance(source,q-1);
                double sy=luminance(source,q+width)-luminance(source,q-width);
                dot+=rx*sx+ry*sy; ss+=sx*sx+sy*sy; tt+=rx*rx+ry*ry;
            }
            double score=ss>1 && tt>1 ? dot/Math.sqrt(ss*tt) : -2;
            if (dx==0 && dy==0) origin=score;
            if (score>best) { best=score; bestX=dx; bestY=dy; }
        }
        model.teleAlignment=origin; model.teleShiftX=bestX; model.teleShiftY=bestY;
        return origin>=0.45d && !((bestX!=0 || bestY!=0) && best-origin>0.025d && best>origin*1.05d);
    }

    private static int hueDegrees(double r, double g, double b) {
        double hi = Math.max(r, Math.max(g, b)), lo = Math.min(r, Math.min(g, b)), delta = hi-lo;
        if (delta < 0.0001d) return 0;
        double h = hi == r ? (g-b)/delta : hi == g ? (b-r)/delta+2 : (r-g)/delta+4;
        if (h < 0) h += 6;
        return Math.min(359, (int)(h * 60));
    }

    private static void setMeasuredCorrection(Model model, ArrayList<Double>[] red, ArrayList<Double>[] blue) {
        boolean[] sampled = new boolean[BINS];
        double[] redMedian = new double[BINS];
        double[] blueMedian = new double[BINS];
        for (int bin = 0; bin < BINS; bin++) {
            if (red[bin].size() < 48) continue;
            sampled[bin] = true;
            redMedian[bin] = median(red[bin]);
            blueMedian[bin] = median(blue[bin]);
        }
        boolean redDrift = consistentDrift(redMedian);
        boolean blueDrift = consistentDrift(blueMedian);
        for (int bin = 0; bin < BINS; bin++) {
            if (!sampled[bin]) continue;
            if (redDrift) model.red[bin] = measuredCorrection(redMedian[bin]);
            if (blueDrift) model.blue[bin] = measuredCorrection(blueMedian[bin]);
            if (model.red[bin] != 0.0d || model.blue[bin] != 0.0d) model.activeBins++;
        }
        if (model.activeBins == 0) return;
        for (int bin = 0; bin < BINS; bin++) {
            if (sampled[bin]) continue;
            int nearest = -1;
            for (int other = 0; other < BINS; other++) {
                if (sampled[other] && (nearest < 0 || Math.abs(other - bin) < Math.abs(nearest - bin)))
                    nearest = other;
            }
            model.red[bin] = model.red[nearest];
            model.blue[bin] = model.blue[nearest];
        }
    }

    private static boolean consistentDrift(double[] medians) {
        int positive = 0;
        int negative = 0;
        for (double median : medians) {
            if (median >= MEASURED_MIN_DRIFT) positive++;
            if (median <= -MEASURED_MIN_DRIFT) negative++;
        }
        return (positive >= 3 && negative == 0) || (negative >= 3 && positive == 0);
    }

    private static double measuredCorrection(double median) {
        return Math.max(-MEASURED_MAX_CORRECTION, Math.min(MEASURED_MAX_CORRECTION, median));
    }

    private static double fade(double d) {
        return Math.max(0.0d, Math.min(1.0d, (d - 8.0d) / 20.0d)) * Math.max(0.0d, Math.min(1.0d, (252.0d - d) / 25.0d));
    }

    private static void estimateLocal(Model model, byte[] bArr, byte[] bArr2, int i, int i2) {
        int i3;
        int i4 = 4;
        model.fieldWidth = Math.max(4, (i + 31) / 32);
        model.fieldHeight = Math.max(4, (i2 + 31) / 32);
        int i5 = model.fieldWidth * model.fieldHeight;
        model.localRed = new double[i5];
        model.localBlue = new double[i5];
        ArrayList[] arrayListArr = new ArrayList[i5];
        for (int i6 = 0; i6 < i5; i6++) {
            arrayListArr[i6] = new ArrayList();
        }
        int i7 = 2;
        while (i7 < i2 - 2) {
            int i8 = 2;
            while (i8 < i - 2) {
                int i9 = ((i7 * i) + i8) * i4;
                double d = bArr[i9] & 255;
                int i10 = i9 + 1;
                ArrayList[] arrayListArr2 = arrayListArr;
                double d2 = bArr[i10] & 255;
                int i11 = i9 + 2;
                int i12 = i7;
                double d3 = bArr[i11] & 255;
                double d4 = bArr2[i9] & 255;
                double d5 = bArr2[i10] & 255;
                double d6 = bArr2[i11] & 255;
                if (Math.min(d, Math.min(d2, d3)) >= 25.0d) {
                    i3 = i8;
                    if (Math.max(d, Math.max(d2, d3)) <= 240.0d && Math.min(d4, Math.min(d5, d6)) >= 18.0d && Math.max(d4, Math.max(d5, d6)) <= 240.0d) {
                        int iMin = Math.min(255, (int) ((0.229d * d4) + (0.692d * d5) + (0.079d * d6)));
                        double dLog = Math.log(d / d2) - Math.log(d4 / d5);
                        double d7 = iMin;
                        double dAt = dLog - (at(model.red, d7) * fade(d7));
                        double dLog2 = (Math.log(d3 / d2) - Math.log(d6 / d5)) - (at(model.blue, d7) * fade(d7));
                        if (Math.abs(dAt) <= 0.7d && Math.abs(dLog2) <= 0.7d) {
                            arrayListArr2[(((model.fieldHeight * i12) / i2) * model.fieldWidth) + ((model.fieldWidth * i3) / i)].add(Double.valueOf(dAt + dLog2));
                        }
                    }
                } else {
                    i3 = i8;
                }
                i8 = i3 + 3;
                arrayListArr = arrayListArr2;
                i7 = i12;
                i4 = 4;
            }
            i7 += 3;
            i4 = 4;
        }
        ArrayList[] arrayListArr3 = arrayListArr;
        for (int i13 = 0; i13 < i5; i13++) {
            if (arrayListArr3[i13].size() >= 24) {
                double dMedian = median(arrayListArr3[i13]);
                if (dMedian < -0.012d) {
                    double dMax = Math.max(-0.3d, (dMedian - 0.025d) * 0.7d);
                    model.localRed[i13] = dMax;
                    model.localBlue[i13] = dMax;
                    model.localTiles++;
                }
            }
        }
    }

    private static double at(double[] dArr, double d) {
        double dMax = Math.max(0.0d, Math.min(5.0d, ((d / 256.0d) * 6.0d) - 0.5d));
        int i = (int) dMax;
        double d2 = i;
        return (dArr[i] * ((1.0d - dMax) + d2)) + (dArr[Math.min(5, i + 1)] * (dMax - d2));
    }

    private static int clamp(double d) {
        return Math.max(0, Math.min(255, (int) Math.round(d)));
    }

    public static void apply(Bitmap bitmap, int i, Model model, double d) {
        double[] dArr;
        double[] dArr2;
        double[] dArr3;
        double[] dArr4;
        int iMin;
        int i2;
        int i3;
        double dMax;
        double dMax2;
        double d2;
        boolean sideLens = !model.measured && (model.sensorType == 2 || model.sensorType == 3);
        boolean teleDaylight = !model.measured && model.teleDaylight;
        double chromaGain = sideLens ? 1.25d : 1.0d;
        // Mildly align side-camera M9 hue with the 17 Pro main-camera result.
        // The log offsets affect only enhanced side-lens output and fade at
        // shadows/highlights; the luma rescale leaves measured brightness unchanged.
        double hueMatchRedLog = sideLens ? (model.sensorType == 2 ? -0.006d : -0.040d) : 0.0d;
        double hueMatchBlueLog = sideLens ? (model.sensorType == 2 ? -0.082d : -0.092d) : 0.0d;
        if (!bitmap.isMutable() || bitmap.getConfig() != Bitmap.Config.ARGB_8888 || bitmap.getRowBytes() != bitmap.getWidth() * 4) {
            throw new IllegalArgumentException("unsupported bitmap");
        }
        ByteBuffer byteBufferAllocateDirect = ByteBuffer.allocateDirect(bitmap.getByteCount());
        bitmap.copyPixelsToBuffer(byteBufferAllocateDirect);
        double[] dArr5 = new double[256];
        double[] dArr6 = new double[256];
        double[] dArr7 = new double[256];
        double[] dArr8 = new double[256];
        double[] dArr9 = new double[256];
        int i4 = 0;
        for (int i5 = 256; i4 < i5; i5 = 256) {
            double d3 = i4;
            dArr7[i4] = fade(d3);
            dArr5[i4] = Math.exp(at(model.red, d3) * dArr7[i4] * d);
            dArr6[i4] = Math.exp(at(model.blue, d3) * dArr7[i4] * d);
            dArr8[i4] = teleDaylight ? Math.exp(at(TELE_RED, d3) * dArr7[i4] * d) : 1.0d;
            dArr9[i4] = teleDaylight ? Math.exp(at(TELE_BLUE, d3) * dArr7[i4] * d) : 1.0d;
            i4++;
        }
        int width = bitmap.getWidth();
        boolean z = !model.measured && model.localTiles > 0;
        int[] iArr = new int[width];
        double[] dArr10 = new double[width];
        int[] iArr2 = new int[width];
        int[] iArr3 = new int[width];
        boolean z2 = !model.measured && model.referenceProduct != null;
        if (z2) {
            int i6 = 0;
            while (i6 < width) {
                int i7 = i6;
                iArr2[i7] = (int) Math.max(0.0d, Math.min(model.referenceWidth - 1, ((((double) model.referenceWidth) * (((double) i6) + 0.5d)) / ((double) width)) - 0.5d));
                iArr3[i7] = Math.min(model.referenceWidth - 1, iArr2[i7] + 1);
                i6 = i7 + 1;
                dArr7 = dArr7;
                dArr8 = dArr8;
                dArr9 = dArr9;
            }
        }
        double[] dArr11 = dArr7;
        double[] dArr12 = dArr8;
        double[] dArr13 = dArr9;
        if (!z) {
            dArr = null;
            dArr2 = null;
            dArr3 = null;
            dArr4 = null;
        } else {
            int length = model.localRed.length;
            dArr = new double[length];
            dArr3 = new double[length];
            for (int i8 = 0; i8 < length; i8++) {
                dArr[i8] = Math.exp(model.localRed[i8] * d);
                dArr3[i8] = Math.exp(model.localBlue[i8] * d);
            }
            dArr2 = new double[model.fieldWidth];
            dArr4 = new double[model.fieldWidth];
            int i9 = 0;
            while (i9 < width) {
                double[] dArr14 = dArr2;
                double dMax3 = Math.max(0.0d, Math.min(model.fieldWidth - 1, ((((double) model.fieldWidth) * (((double) i9) + 0.5d)) / ((double) width)) - 0.5d));
                iArr[i9] = (int) dMax3;
                dArr10[i9] = dMax3 - ((double) iArr[i9]);
                i9++;
                dArr4 = dArr4;
                dArr2 = dArr14;
                dArr = dArr;
                dArr3 = dArr3;
            }
        }
        double[] dArr15 = dArr2;
        double[] dArr16 = dArr;
        double dExp = Math.exp(-0.45d);
        double[] dArr17 = dArr3;
        double[] dArr18 = dArr4;
        double dExp2 = Math.exp(0.12d);
        int i10 = 0;
        while (i10 < i) {
            if (z2) {
                int iMax = (int) Math.max(0.0d, Math.min(model.referenceHeight - 1, ((((double) model.referenceHeight) * (((double) i10) + 0.5d)) / ((double) i)) - 0.5d));
                i2 = model.referenceWidth * iMax;
                iMin = Math.min(model.referenceHeight - 1, iMax + 1) * model.referenceWidth;
            } else {
                iMin = 0;
                i2 = 0;
            }
            if (z) {
                double dMax4 = Math.max(0.0d, Math.min(model.fieldHeight - 1, (((((double) i10) + 0.5d) * ((double) model.fieldHeight)) / ((double) i)) - 0.5d));
                int i11 = (int) dMax4;
                int iMin2 = Math.min(model.fieldHeight - 1, i11 + 1);
                double d4 = dMax4 - ((double) i11);
                for (int i12 = 0; i12 < model.fieldWidth; i12++) {
                    double d5 = 1.0d - d4;
                    dArr15[i12] = (dArr16[(model.fieldWidth * i11) + i12] * d5) + (dArr16[(model.fieldWidth * iMin2) + i12] * d4);
                    dArr18[i12] = (dArr17[(model.fieldWidth * i11) + i12] * d5) + (dArr17[(model.fieldWidth * iMin2) + i12] * d4);
                }
            }
            int i13 = 0;
            while (i13 < width) {
                int i14 = ((i10 * width) + i13) * 4;
                int i15 = byteBufferAllocateDirect.get(i14) & 255;
                int i16 = i14 + 1;
                int i17 = byteBufferAllocateDirect.get(i16) & 255;
                int i18 = i13;
                int i19 = i14 + 2;
                int i20 = width;
                int i21 = byteBufferAllocateDirect.get(i19) & 255;
                if (model.measured && model.activeBins == 0 && model.teleReference != null) {
                    int high = Math.max(i15, Math.max(i17, i21)), low = Math.min(i15, Math.min(i17, i21));
                    if (low < 30 || high > 230 || high-low < high*0.12d || high-low > high*0.60d) {
                        i13++;
                        continue;
                    }
                }
                double d6 = i15;
                double d7 = d6 * 0.229d;
                double d8 = i17;
                double d9 = 0.692d * d8;
                double d10 = i21;
                double d11 = d7 + d9 + (d10 * 0.079d);
                boolean z3 = z2;
                int iMin3 = Math.min(255, (int) d11);
                double dMax5 = dArr5[iMin3];
                double dMax6 = dArr6[iMin3];
                if (!z) {
                    i3 = iMin3;
                    dMax = dMax5;
                    dMax2 = dMax6;
                } else {
                    int i22 = iArr[i18];
                    i3 = iMin3;
                    int iMin4 = Math.min(model.fieldWidth - 1, i22 + 1);
                    double d12 = dArr10[i18];
                    double d13 = 1.0d - d12;
                    double d14 = dMax5 * (((((dArr15[i22] * d13) + (dArr15[iMin4] * d12)) - 1.0d) * dArr11[i3]) + 1.0d);
                    double d15 = dMax6 * (((((dArr18[i22] * d13) + (dArr18[iMin4] * d12)) - 1.0d) * dArr11[i3]) + 1.0d);
                    dMax = Math.max(dExp, Math.min(dExp2, d14));
                    dMax2 = Math.max(dExp, Math.min(dExp2, d15));
                }
                if (z3 && !model.warmRestore) {
                    double d16 = dMax;
                    if (i15 >= 18 && i17 >= 18 && i21 >= 18) {
                        double dMax7 = Math.max(Math.max(model.referenceProduct[i2 + iArr2[i18]], model.referenceProduct[i2 + iArr3[i18]]), Math.max(model.referenceProduct[iMin + iArr2[i18]], model.referenceProduct[iMin + iArr3[i18]]));
                        if (dMax7 > 0.0d) {
                            double d17 = dMax7 / ((d6 * d10) / ((double) (i17 * i17)));
                            if (d17 >= 1.0d) {
                                d2 = 1.0d;
                                dMax2 = 1.0d;
                            } else if (d16 * dMax2 >= d17) {
                                d2 = d16;
                            } else {
                                double dMax8 = Math.max(dExp, Math.min(dExp2, Math.sqrt((d16 / dMax2) * d17)));
                                dMax2 = d17 / dMax8;
                                if (dMax2 < dExp) {
                                    dMax8 = d17 / dExp;
                                    dMax2 = dExp;
                                }
                                if (dMax2 > dExp2) {
                                    d2 = d17 / dExp2;
                                    dMax2 = dExp2;
                                } else {
                                    d2 = dMax8;
                                }
                            }
                            dMax5 = d2;
                            dMax6 = dMax2;
                        }
                    }
                }
                if (teleDaylight) {
                    dMax5 = Math.max(dExp, Math.min(dExp2, dArr12[i3] * dMax5));
                    dMax6 = Math.max(dExp, Math.min(dExp2, dArr13[i3] * dMax6));
                }
                double d18 = d6 * dMax5;
                double d19 = d10 * dMax6;
                double d20 = (0.229d * d18) + d9 + (0.079d * d19);
                double d21 = d20 > 0.0d ? d11 / d20 : 1.0d;
                double outRed = d18 * d21;
                double outGreen = d8 * d21;
                double outBlue = d19 * d21;
                if (chromaGain > 1.0d) {
                    double gain = 1.0d + ((chromaGain - 1.0d) * fade(d11));
                    double maxGain = Double.POSITIVE_INFINITY;
                    double redDelta = outRed - d11;
                    double greenDelta = outGreen - d11;
                    double blueDelta = outBlue - d11;
                    if (redDelta > 1.0E-6d) maxGain = Math.min(maxGain, (255.0d - d11) / redDelta);
                    else if (redDelta < -1.0E-6d) maxGain = Math.min(maxGain, d11 / -redDelta);
                    if (greenDelta > 1.0E-6d) maxGain = Math.min(maxGain, (255.0d - d11) / greenDelta);
                    else if (greenDelta < -1.0E-6d) maxGain = Math.min(maxGain, d11 / -greenDelta);
                    if (blueDelta > 1.0E-6d) maxGain = Math.min(maxGain, (255.0d - d11) / blueDelta);
                    else if (blueDelta < -1.0E-6d) maxGain = Math.min(maxGain, d11 / -blueDelta);
                    gain = Math.max(1.0d, Math.min(gain, maxGain));
                    outRed = d11 + (redDelta * gain);
                    outGreen = d11 + (greenDelta * gain);
                    outBlue = d11 + (blueDelta * gain);
                }
                if (hueMatchRedLog != 0.0d || hueMatchBlueLog != 0.0d) {
                    double hueFade = fade(d11);
                    double tintedRed = outRed * Math.exp(hueMatchRedLog * hueFade);
                    double tintedGreen = outGreen;
                    double tintedBlue = outBlue * Math.exp(hueMatchBlueLog * hueFade);
                    double tintedLuma = (0.229d * tintedRed) + (0.692d * tintedGreen) + (0.079d * tintedBlue);
                    if (tintedLuma > 0.0d) {
                        double lumaScale = d11 / tintedLuma;
                        outRed = tintedRed * lumaScale;
                        outGreen = tintedGreen * lumaScale;
                        outBlue = tintedBlue * lumaScale;
                    }
                }
                if (model.teleReference != null) {
                    double max = Math.max(outRed, Math.max(outGreen, outBlue));
                    double min = Math.min(outRed, Math.min(outGreen, outBlue));
                    if (min >= 30 && max <= 230 && max-min >= max*0.12d && max-min <= max*0.60d) {
                        int rx = Math.min(model.teleReferenceWidth-2, (int)(((long)i13 * model.teleReferenceWidth) / width));
                        int ry = Math.min(model.teleReferenceHeight-2, (int)(((long)i10 * model.teleReferenceHeight) / i));
                        int ro = (ry * model.teleReferenceWidth + rx) * 4;
                        byte[] ref = model.teleReference;
                        double rr = ref[ro] & 255, rg = ref[ro+1] & 255, rb = ref[ro+2] & 255;
                        // Do not use a downsampled reference at strong edges or clipped/very dark pixels.
                        int dx = ro+4, dy = ro+model.teleReferenceWidth*4, diagonal = dy+4;
                        boolean smooth = rr >= 30 && rg >= 30 && rb >= 30 && rr <= 230 && rg <= 230 && rb <= 230;
                        for (int channel = 0; smooth && channel < 3; channel++) {
                            int v = ref[ro+channel] & 255;
                            if (Math.abs(v-(ref[dx+channel]&255)) > 18 || Math.abs(v-(ref[dy+channel]&255)) > 18
                                    || Math.abs(v-(ref[diagonal+channel]&255)) > 18) smooth = false;
                        }
                        if (smooth && outGreen > 1) {
                            int hue = hueDegrees(outRed, outGreen, outBlue);
                            double nr = outRed * model.teleHueRed[hue], nb = outBlue * model.teleHueBlue[hue];
                            double oldRed = outRed/outGreen-rr/rg, oldBlue = outBlue/outGreen-rb/rg;
                            double newRed = nr/outGreen-rr/rg, newBlue = nb/outGreen-rb/rg;
                            if (newRed*newRed+newBlue*newBlue < oldRed*oldRed+oldBlue*oldBlue) {
                                double yn = .229d*nr + .692d*outGreen + .079d*nb;
                                if (yn > 0) { double scale = d11/yn; outRed=nr*scale; outGreen*=scale; outBlue=nb*scale; model.teleCorrectedPixels++; }
                            }
                        }
                    }
                }
                byteBufferAllocateDirect.put(i14, (byte) clamp(outRed));
                byteBufferAllocateDirect.put(i16, (byte) clamp(outGreen));
                byteBufferAllocateDirect.put(i19, (byte) clamp(outBlue));
                if (Math.abs(dMax5 - 1.0d) > 1.0E-4d || Math.abs(dMax6 - 1.0d) > 1.0E-4d) {
                    model.correctedPixels++;
                }
                i13 = i18 + 1;
                width = i20;
                z2 = z3;
                iArr = iArr;
            }
            i10++;
            dArr10 = dArr10;
            z = z;
            iArr2 = iArr2;
            iArr3 = iArr3;
        }
        byteBufferAllocateDirect.rewind();
        bitmap.copyPixelsFromBuffer(byteBufferAllocateDirect);
    }
}
