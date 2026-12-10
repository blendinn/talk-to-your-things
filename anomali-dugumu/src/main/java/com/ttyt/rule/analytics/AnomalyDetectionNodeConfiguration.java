package com.ttyt.rule.analytics;

import lombok.Data;
import org.thingsboard.rule.engine.api.NodeConfiguration;

/**
 * "anomaly detection" düğümünün yapılandırması. Varsayılanlar AnomalyDetector.Params ile aynıdır.
 * Arayüzde özel form olmadığı için düğüm yapılandırması JSON editöründe düzenlenir.
 */
@Data
public class AnomalyDetectionNodeConfiguration implements NodeConfiguration<AnomalyDetectionNodeConfiguration> {

    /** İzlenecek telemetri anahtarı (sayısal olmalı). */
    private String valueKey = "temperature";
    /** Çıktı anahtarlarının öneki: {prefix}zscore, {prefix}anomaly, {prefix}rule, {prefix}baseline, {prefix}sigma. */
    private String outputPrefix = "k1_";

    private double periodSeconds = 86400.0;
    /** Mevsimsel taban: "harmonic" (sinüs/kosinüs, düzgün mevsimsellik) ya da "hat" (parçalı doğrusal profil, plato/rampa biçimli yükler). */
    private String seasonalBasis = "harmonic";
    private int harmonics = 1;
    /** "hat" tabanında periyot başına düğüm sayısı. */
    private int hatKnots = 24;
    private double forgettingFactor = 0.999;
    private int warmupSamples = 360;
    private double residualAlpha = 0.02;
    private double pointThreshold = 4.0;
    private double runThreshold = 3.0;
    private int runLength = 3;
    private double cusumSlack = 0.5;
    private double cusumThreshold = 8.0;
    private double cusumCap = 12.0;
    private double calmThreshold = 1.0;
    private int calmLength = 3;
    private int flatWindow = 10;
    private double flatStd = 0.01;
    private double minSigma = 0.05;
    private int maxFlagRun = 360;
    private double rlsInit = 1000.0;

    @Override
    public AnomalyDetectionNodeConfiguration defaultConfiguration() {
        return new AnomalyDetectionNodeConfiguration();
    }

    /** Yapılandırmadan dedektör parametrelerini üretir (geçersizse IllegalArgumentException). */
    public AnomalyDetector.Params toParams() {
        AnomalyDetector.Params p = new AnomalyDetector.Params();
        p.periodSec = periodSeconds;
        p.basis = seasonalBasis;
        p.harmonics = harmonics;
        p.knots = hatKnots;
        p.lambda = forgettingFactor;
        p.warmup = warmupSamples;
        p.alpha = residualAlpha;
        p.kPoint = pointThreshold;
        p.kRun = runThreshold;
        p.nRun = runLength;
        p.cusumK = cusumSlack;
        p.cusumH = cusumThreshold;
        p.cusumCap = cusumCap;
        p.calmZ = calmThreshold;
        p.nCalm = calmLength;
        p.flatWindow = flatWindow;
        p.flatStd = flatStd;
        p.minSigma = minSigma;
        p.maxFlagRun = maxFlagRun;
        p.rlsInit = rlsInit;
        p.validate();
        return p;
    }
}
