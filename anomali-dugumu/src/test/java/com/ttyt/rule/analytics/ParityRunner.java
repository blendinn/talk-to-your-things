package com.ttyt.rule.analytics;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Parite testi yardımcısı: dataset.csv'yi Java dedektöründen geçirir, sonucu CSV'ye yazar.
 * Python referansıyla karşılaştırma: arsiv/faz2/parity_check.py
 *
 * Kullanım:  java -cp ... ParityRunner <dataset.csv> <çıktı.csv> [harmonics] [seçenek=değer ...]
 * CSV'nin ikinci sütunu zaman damgası (ms), üçüncüsü değer olmalıdır.
 * Seçenekler: basis, knots, warmup, maxFlagRun, flatWindow, flatStd
 */
public final class ParityRunner {

    private ParityRunner() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("Kullanım: ParityRunner <dataset.csv> <çıktı.csv> [harmonics]");
            System.exit(2);
        }
        AnomalyDetector.Params params = new AnomalyDetector.Params();
        if (args.length > 2) {
            params.harmonics = Integer.parseInt(args[2]);
        }
        for (int i = 3; i < args.length; i++) {
            String[] kv = args[i].split("=", 2);
            switch (kv[0]) {
                case "basis" -> params.basis = kv[1];
                case "knots" -> params.knots = Integer.parseInt(kv[1]);
                case "warmup" -> params.warmup = Integer.parseInt(kv[1]);
                case "maxFlagRun" -> params.maxFlagRun = Integer.parseInt(kv[1]);
                case "flatWindow" -> params.flatWindow = Integer.parseInt(kv[1]);
                case "flatStd" -> params.flatStd = Double.parseDouble(kv[1]);
                default -> throw new IllegalArgumentException("bilinmeyen seçenek: " + kv[0]);
            }
        }
        AnomalyDetector detector = new AnomalyDetector(params);
        try (BufferedReader in = Files.newBufferedReader(Path.of(args[0]));
             BufferedWriter out = Files.newBufferedWriter(Path.of(args[1]))) {
            in.readLine(); // başlık: seq,ts_ms,temperature,label,type
            out.write("seq,z,flag,rule,baseline,sigma\n");
            String line;
            while ((line = in.readLine()) != null) {
                String[] f = line.split(",", -1);
                AnomalyDetector.Result r = detector.process(Long.parseLong(f[1]), Double.parseDouble(f[2]));
                out.write(f[0] + "," + r.z() + "," + (r.flag() ? 1 : 0) + "," + r.rule() + "," + r.baseline() + "," + r.sigma() + "\n");
            }
        }
    }
}
