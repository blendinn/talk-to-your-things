package com.ttyt.rule.analytics;

/**
 * Kademe 1 anomali dedektörü (ThingsBoard'dan bağımsız, yalnızca java.base).
 * Python referansı {@code arsiv/faz2/k1_reference.py} ile aynı sayısal adımları aynı sırayla yapar (parite testi için).
 *
 * <ol>
 *   <li>Mevsimsel taban çizgisi: günlük periyotlu harmonik regresyon, özyinelemeli en küçük kareler (RLS) ile
 *       çevrimiçi öğrenilir.</li>
 *   <li>Artık r = x - ŷ; artığın üstel ağırlıklı ortalama/varyansı ile z = (r - ort) / σ.</li>
 *   <li>Kurallar (ısınmadan sonra): nokta, seri, CUSUM; her zaman: donma.</li>
 *   <li>İşaretlenen noktalarda model ve istatistik güncellenmez (taban çizgisi donar), böylece kalıcı anomaliler
 *       süreleri boyunca işaretli kalır. maxFlagRun'dan uzun işaretlemede öğrenme yeniden başlar.</li>
 * </ol>
 *
 * Bu sınıf iş parçacığı güvenli değildir; her varlık (cihaz) için ayrı bir örnek kullanılır.
 */
public final class AnomalyDetector {

    public static final int RULE_POINT = 1;
    public static final int RULE_RUN = 2;
    public static final int RULE_CUSUM = 4;
    public static final int RULE_FLAT = 8;

    /** Algoritma parametreleri; varsayılanlar k1_reference.py ile aynıdır. */
    public static final class Params {
        public double periodSec = 86400.0;
        /** Mevsimsel taban: "harmonic" (sinüs/kosinüs) ya da "hat" (periyodik parçalı doğrusal profil). */
        public String basis = "harmonic";
        public int harmonics = 1;
        /** "hat" tabanında periyot başına düğüm sayısı. */
        public int knots = 24;
        public double lambda = 0.999;
        public int warmup = 360;
        public double alpha = 0.02;
        public double kPoint = 4.0;
        public double kRun = 3.0;
        public int nRun = 3;
        public double cusumK = 0.5;
        public double cusumH = 8.0;
        public double cusumCap = 12.0;
        public double calmZ = 1.0;
        public int nCalm = 3;
        public int flatWindow = 10;
        public double flatStd = 0.01;
        public double minSigma = 0.05;
        public int maxFlagRun = 360;
        public double rlsInit = 1000.0;

        public Params copy() {
            Params c = new Params();
            c.periodSec = periodSec;
            c.basis = basis;
            c.harmonics = harmonics;
            c.knots = knots;
            c.lambda = lambda;
            c.warmup = warmup;
            c.alpha = alpha;
            c.kPoint = kPoint;
            c.kRun = kRun;
            c.nRun = nRun;
            c.cusumK = cusumK;
            c.cusumH = cusumH;
            c.cusumCap = cusumCap;
            c.calmZ = calmZ;
            c.nCalm = nCalm;
            c.flatWindow = flatWindow;
            c.flatStd = flatStd;
            c.minSigma = minSigma;
            c.maxFlagRun = maxFlagRun;
            c.rlsInit = rlsInit;
            return c;
        }

        /** Geçersiz değerde IllegalArgumentException fırlatır. */
        public void validate() {
            require(periodSec > 0, "periodSec > 0 olmalı");
            require("harmonic".equals(basis) || "hat".equals(basis), "basis 'harmonic' ya da 'hat' olmalı");
            require(harmonics >= 1 && harmonics <= 6, "harmonics 1..6 olmalı");
            require(knots >= 4 && knots <= 1440, "knots 4..1440 olmalı");
            require(lambda > 0.9 && lambda <= 1.0, "lambda (0.9, 1.0] aralığında olmalı");
            require(warmup >= 1, "warmup >= 1 olmalı");
            require(alpha > 0 && alpha < 1, "alpha (0, 1) aralığında olmalı");
            require(kPoint > 0 && kRun > 0, "kPoint ve kRun > 0 olmalı");
            require(nRun >= 1 && nCalm >= 1, "nRun ve nCalm >= 1 olmalı");
            require(cusumK >= 0 && cusumH > 0 && cusumCap >= cusumH, "cusumK >= 0, cusumH > 0, cusumCap >= cusumH olmalı");
            require(calmZ > 0, "calmZ > 0 olmalı");
            require(flatWindow >= 2, "flatWindow >= 2 olmalı");
            require(flatStd >= 0, "flatStd >= 0 olmalı");
            require(minSigma > 0, "minSigma > 0 olmalı");
            require(maxFlagRun >= 1, "maxFlagRun >= 1 olmalı");
            require(rlsInit > 0, "rlsInit > 0 olmalı");
        }

        private static void require(boolean ok, String message) {
            if (!ok) {
                throw new IllegalArgumentException(message);
            }
        }
    }

    /** Bir örneğin sonucu. rule: bit maskesi (1 nokta, 2 seri, 4 cusum, 8 donma). */
    public record Result(double z, boolean flag, int rule, double baseline, double sigma) {
    }

    private final Params p;
    private final boolean hat;
    private final int dim;
    private final double[] phi;
    private final double[] theta;
    private final double[][] covariance;
    private final double[] ring;
    private int ringStart;
    private int ringSize;
    private long n;
    private double resMean;
    private double resVar;
    private int run;
    private double sPos;
    private double sNeg;
    private int calm;
    private long flagRun;

    public AnomalyDetector(Params params) {
        params.validate();
        this.p = params.copy();
        this.hat = "hat".equals(p.basis);
        this.dim = hat ? p.knots : 1 + 2 * p.harmonics;
        this.phi = new double[dim];
        this.theta = new double[dim];
        this.covariance = new double[dim][dim];
        this.ring = new double[p.flatWindow];
    }

    public long processedSamples() {
        return n;
    }

    /** Bir örneği işler; tsMs epoch milisaniye, x ölçüm değeri. */
    public Result process(long tsMs, double x) {
        computePhi(tsMs);

        // donma kuralı için kayan pencere (en eski -> en yeni sırasıyla toplanır, Python ile aynı sıra)
        if (ringSize < ring.length) {
            ring[(ringStart + ringSize) % ring.length] = x;
            ringSize++;
        } else {
            ring[ringStart] = x;
            ringStart = (ringStart + 1) % ring.length;
        }
        boolean flat = false;
        if (ringSize >= p.flatWindow) {
            double m = 0.0;
            for (int i = 0; i < ringSize; i++) {
                m += ring[(ringStart + i) % ring.length];
            }
            m /= ringSize;
            double ss = 0.0;
            for (int i = 0; i < ringSize; i++) {
                double dv = ring[(ringStart + i) % ring.length] - m;
                ss += dv * dv;
            }
            flat = Math.sqrt(ss / ringSize) < p.flatStd;
        }

        if (n == 0) {
            theta[0] = x;
            for (int i = 1; i < dim; i++) {
                theta[i] = hat ? x : 0.0;
            }
            for (int i = 0; i < dim; i++) {
                covariance[i][i] = p.rlsInit;
            }
            n = 1;
            return new Result(0.0, flat, flat ? RULE_FLAT : 0, x, 0.0);
        }

        double yhat = 0.0;
        for (int i = 0; i < dim; i++) {
            yhat += phi[i] * theta[i];
        }
        double r = x - yhat;
        double sigma = Math.max(Math.sqrt(resVar), p.minSigma);

        double z = 0.0;
        boolean point = false;
        boolean runFlag = false;
        boolean cusum = false;
        if (n >= p.warmup) {
            z = (r - resMean) / sigma;
            double az = Math.abs(z);
            point = az >= p.kPoint;
            run = az >= p.kRun ? run + 1 : 0;
            runFlag = run >= p.nRun;
            sPos = Math.min(p.cusumCap, Math.max(0.0, sPos + z - p.cusumK));
            sNeg = Math.min(p.cusumCap, Math.max(0.0, sNeg - z - p.cusumK));
            cusum = sPos >= p.cusumH || sNeg >= p.cusumH;
            calm = az < p.calmZ ? calm + 1 : 0;
            if (calm >= p.nCalm) {
                sPos = 0.0;
                sNeg = 0.0;
            }
        }

        boolean anomaly = point || runFlag || cusum || flat;
        int rule = (point ? RULE_POINT : 0) | (runFlag ? RULE_RUN : 0) | (cusum ? RULE_CUSUM : 0) | (flat ? RULE_FLAT : 0);

        boolean learn;
        if (anomaly) {
            flagRun++;
            learn = flagRun > p.maxFlagRun;
            if (learn) {
                sPos = 0.0;
                sNeg = 0.0;
            }
        } else {
            flagRun = 0;
            learn = true;
        }
        if (learn) {
            rlsUpdate(x);
            double dr = r - resMean;
            resMean += p.alpha * dr;
            resVar = (1.0 - p.alpha) * (resVar + p.alpha * dr * dr);
        }

        n++;
        return new Result(z, anomaly, rule, yhat, sigma);
    }

    private void computePhi(long tsMs) {
        double t = tsMs / 1000.0;
        if (hat) {
            double u = ((t % p.periodSec) / p.periodSec) * p.knots;
            double fl = Math.floor(u);
            double frac = u - fl;
            int i0 = ((int) fl) % p.knots;
            java.util.Arrays.fill(phi, 0.0);
            phi[i0] = 1.0 - frac;
            phi[(i0 + 1) % p.knots] = frac;
            return;
        }
        double ph = 2.0 * Math.PI * ((t % p.periodSec) / p.periodSec);
        phi[0] = 1.0;
        for (int h = 1; h <= p.harmonics; h++) {
            phi[2 * h - 1] = Math.sin(h * ph);
            phi[2 * h] = Math.cos(h * ph);
        }
    }

    private void rlsUpdate(double x) {
        double[] pphi = new double[dim];
        for (int i = 0; i < dim; i++) {
            double s = 0.0;
            for (int j = 0; j < dim; j++) {
                s += covariance[i][j] * phi[j];
            }
            pphi[i] = s;
        }
        double denom = p.lambda;
        for (int i = 0; i < dim; i++) {
            denom += phi[i] * pphi[i];
        }
        double[] k = new double[dim];
        for (int i = 0; i < dim; i++) {
            k[i] = pphi[i] / denom;
        }
        double pred = 0.0;
        for (int i = 0; i < dim; i++) {
            pred += phi[i] * theta[i];
        }
        double err = x - pred;
        for (int i = 0; i < dim; i++) {
            theta[i] += k[i] * err;
        }
        double[][] newp = new double[dim][dim];
        for (int i = 0; i < dim; i++) {
            for (int j = 0; j < dim; j++) {
                newp[i][j] = (covariance[i][j] - k[i] * pphi[j]) / p.lambda;
            }
        }
        for (int i = 0; i < dim; i++) {
            for (int j = 0; j < dim; j++) {
                covariance[i][j] = 0.5 * (newp[i][j] + newp[j][i]);
            }
        }
    }
}
