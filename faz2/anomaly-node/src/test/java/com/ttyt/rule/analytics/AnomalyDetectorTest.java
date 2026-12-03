package com.ttyt.rule.analytics;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** AnomalyDetector birim testleri: yalnızca saf algoritma (ThingsBoard bağımlılığı yok). */
class AnomalyDetectorTest {

    private static final long START_TS = 1_700_000_000_000L;
    private static final long STEP_MS = 60_000L;

    /** Günlük sinüs (22 ± 4 °C) + Gauss gürültüsü (σ = 0.3), 1 dk aralık; tohum sabit. */
    private static double[] baseSeries(int n, long seed) {
        Random rnd = new Random(seed);
        double[] x = new double[n];
        for (int i = 0; i < n; i++) {
            double t = i * 60.0;
            x[i] = 22.0 + 4.0 * Math.sin(2 * Math.PI * (t - 8 * 3600.0) / 86400.0) + rnd.nextGaussian() * 0.3;
        }
        return x;
    }

    private static List<AnomalyDetector.Result> run(double[] x, AnomalyDetector.Params params) {
        AnomalyDetector d = new AnomalyDetector(params);
        List<AnomalyDetector.Result> out = new ArrayList<>();
        for (int i = 0; i < x.length; i++) {
            out.add(d.process(START_TS + i * STEP_MS, x[i]));
        }
        return out;
    }

    private static int flagged(List<AnomalyDetector.Result> r, int from, int toExclusive) {
        int c = 0;
        for (int i = from; i < toExclusive; i++) {
            if (r.get(i).flag()) {
                c++;
            }
        }
        return c;
    }

    @Test
    void noStatisticalFlagsDuringWarmup() {
        double[] x = baseSeries(500, 1);
        x[200] += 10.0; // ısınma sırasında dev sıçrama
        List<AnomalyDetector.Result> r = run(x, new AnomalyDetector.Params());
        assertEquals(0, flagged(r, 0, 359), "ısınma sırasında (donma dışında) işaret olmamalı");
    }

    @Test
    void cleanSeasonalSeriesHasVeryFewFalseAlarms() {
        List<AnomalyDetector.Result> r = run(baseSeries(4320, 2), new AnomalyDetector.Params());
        int fp = flagged(r, 360, 4320);
        assertTrue(fp <= 10, "temiz seride yanlış alarm sayısı çok yüksek: " + fp);
    }

    @Test
    void spikeIsFlaggedByPointRule() {
        double[] x = baseSeries(2000, 3);
        x[1000] += 3.0;
        List<AnomalyDetector.Result> r = run(x, new AnomalyDetector.Params());
        assertTrue(r.get(1000).flag());
        assertTrue((r.get(1000).rule() & AnomalyDetector.RULE_POINT) != 0);
    }

    @Test
    void levelShiftStaysFlaggedForItsDurationAndClearsAfterwards() {
        double[] x = baseSeries(2000, 4);
        for (int i = 1000; i < 1060; i++) {
            x[i] += 2.0;
        }
        List<AnomalyDetector.Result> r = run(x, new AnomalyDetector.Params());
        assertTrue(flagged(r, 1000, 1060) >= 58, "kayma süresi boyunca işaretli kalmalı");
        assertTrue(flagged(r, 1066, 1200) <= 2, "kayma bittikten sonra işaret temizlenmeli");
    }

    @Test
    void slowDriftIsCaughtByCusum() {
        double[] x = baseSeries(2000, 5);
        for (int i = 0; i < 100; i++) {
            x[1000 + i] += 3.0 * (i + 1) / 100.0;
        }
        List<AnomalyDetector.Result> r = run(x, new AnomalyDetector.Params());
        int first = -1;
        for (int i = 1000; i < 1100; i++) {
            if (r.get(i).flag()) {
                first = i;
                break;
            }
        }
        assertTrue(first >= 0 && first - 1000 <= 45, "sürüklenme ilk 45 örnekte yakalanmalı, ilk işaret: " + first);
        boolean cusumUsed = false;
        for (int i = 1000; i < 1100; i++) {
            cusumUsed |= (r.get(i).rule() & AnomalyDetector.RULE_CUSUM) != 0;
        }
        assertTrue(cusumUsed, "CUSUM kuralı devreye girmeli");
    }

    @Test
    void frozenSensorIsFlaggedByFlatRule() {
        double[] x = baseSeries(2000, 6);
        double frozen = x[999];
        for (int i = 1000; i < 1030; i++) {
            x[i] = frozen;
        }
        List<AnomalyDetector.Result> r = run(x, new AnomalyDetector.Params());
        assertFalse(r.get(1004).flag(), "donma erken işaretlenmemeli");
        assertTrue(r.get(1010).flag() && (r.get(1010).rule() & AnomalyDetector.RULE_FLAT) != 0);
        assertTrue(flagged(r, 1008, 1030) >= 21, "donma süresi boyunca işaretli kalmalı");
    }

    @Test
    void learningResumesWhenFlaggingLastsLongerThanMaxFlagRun() {
        double[] x = baseSeries(2500, 7);
        for (int i = 1000; i < 2500; i++) {
            x[i] += 2.0; // kalıcı rejim değişikliği
        }
        AnomalyDetector.Params p = new AnomalyDetector.Params();
        p.maxFlagRun = 30;
        List<AnomalyDetector.Result> r = run(x, p);
        assertTrue(flagged(r, 1000, 1030) >= 28, "başlangıçta işaretli olmalı");
        assertTrue(flagged(r, 2000, 2400) <= 40, "yeni rejim öğrenilmeli, işaretler azalmalı");
    }

    @Test
    void sameInputGivesIdenticalOutput() {
        double[] x = baseSeries(1500, 8);
        List<AnomalyDetector.Result> a = run(x, new AnomalyDetector.Params());
        List<AnomalyDetector.Result> b = run(x, new AnomalyDetector.Params());
        assertEquals(a, b);
    }

    /** 10 dk aralıklı, plato biçimli günlük profil (gece düşük, 09-17 yüksek, rampalar) + gürültü. */
    private static double[] plateauSeries(int n, long seed) {
        Random rnd = new Random(seed);
        double[] x = new double[n];
        for (int i = 0; i < n; i++) {
            double h = (i * 10 / 60.0) % 24;
            double occ;
            if (h < 7) {
                occ = 0.05;
            } else if (h < 9) {
                occ = 0.05 + 0.80 * (h - 7) / 2;
            } else if (h < 17) {
                occ = 0.85;
            } else if (h < 19.5) {
                occ = 0.85 - 0.80 * (h - 17) / 2.5;
            } else {
                occ = 0.05;
            }
            x[i] = 30 + 90 * occ + rnd.nextGaussian() * 1.5;
        }
        return x;
    }

    private static List<AnomalyDetector.Result> runTenMinute(double[] x, AnomalyDetector.Params params) {
        AnomalyDetector d = new AnomalyDetector(params);
        List<AnomalyDetector.Result> out = new ArrayList<>();
        for (int i = 0; i < x.length; i++) {
            out.add(d.process(START_TS + i * 600_000L, x[i]));
        }
        return out;
    }

    @Test
    void hatBasisFollowsPlateauProfileBetterThanOneHarmonic() {
        double[] x = plateauSeries(144 * 5, 9);
        AnomalyDetector.Params hat = new AnomalyDetector.Params();
        hat.basis = "hat";
        hat.knots = 24;
        hat.warmup = 144;
        AnomalyDetector.Params harmonic = new AnomalyDetector.Params();
        harmonic.warmup = 144;
        int hatFlags = flagged(runTenMinute(x, hat), 288, x.length);
        int harmonicFlags = flagged(runTenMinute(x, harmonic), 288, x.length);
        assertTrue(hatFlags <= 20, "hat tabanı plato profilinde çok yanlış alarm verdi: " + hatFlags);
        assertTrue(hatFlags < harmonicFlags, "hat (" + hatFlags + ") tek harmonikten (" + harmonicFlags + ") iyi olmalı");
    }

    @Test
    void hatBasisStillDetectsLevelShift() {
        double[] x = plateauSeries(144 * 5, 10);
        for (int i = 500; i < 530; i++) {
            x[i] += 25.0;
        }
        AnomalyDetector.Params hat = new AnomalyDetector.Params();
        hat.basis = "hat";
        hat.knots = 24;
        hat.warmup = 144;
        List<AnomalyDetector.Result> r = runTenMinute(x, hat);
        assertTrue(flagged(r, 500, 530) >= 28, "hat tabanında seviye kayması süresi boyunca işaretli kalmalı");
    }

    @Test
    void invalidParametersAreRejected() {
        AnomalyDetector.Params p = new AnomalyDetector.Params();
        p.harmonics = 0;
        assertThrows(IllegalArgumentException.class, () -> new AnomalyDetector(p));
        AnomalyDetector.Params q = new AnomalyDetector.Params();
        q.lambda = 1.5;
        assertThrows(IllegalArgumentException.class, () -> new AnomalyDetector(q));
        AnomalyDetector.Params s = new AnomalyDetector.Params();
        s.cusumCap = 1.0; // cusumH'dan küçük
        assertThrows(IllegalArgumentException.class, () -> new AnomalyDetector(s));
        AnomalyDetector.Params b = new AnomalyDetector.Params();
        b.basis = "spline"; // desteklenmeyen taban
        assertThrows(IllegalArgumentException.class, () -> new AnomalyDetector(b));
    }
}
