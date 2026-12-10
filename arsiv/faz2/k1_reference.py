"""Faz 2 -- Kademe 1 anomali tespit algoritmasının Python referans gerçeklemesi.

Java düğümünün (AnomalyDetector.java) birebir karşılığıdır; ikisi aynı sayısal adımları aynı sırayla yapar,
böylece parite testi (Java ↔ Python) anlamlı olur. Algoritma:

  1) Mevsimsel taban çizgisi: günlük periyotlu harmonik regresyon
        y(t) = a + Σ_h [ b_h·sin(2π·h·t/P) + c_h·cos(2π·h·t/P) ],   h = 1..harmonics
     katsayılar özyinelemeli en küçük kareler (RLS, unutma çarpanı λ) ile çevrimiçi öğrenilir.
     Alternatif taban "hat": periyot `knots` düğümle bölünür, profil düğümler arasında doğrusal enterpolasyonla
     (periyodik, parçalı doğrusal) temsil edilir; plato/rampa biçimli program odaklı yükler için (Faz 3).
  2) Artık r = x − ŷ ve artığın üstel ağırlıklı ortalama/varyansı → z = (r − ort) / σ.
  3) Kurallar (ısınma süresinden sonra):
       nokta : |z| ≥ k_point                      (ani sıçrama)
       seri  : |z| ≥ k_run, art arda n_run örnek   (kalıcı kayma)
       cusum : CUSUM (k, h) üst/alt toplam         (yavaş sürüklenme)
       donma : son flat_window örneğin std'si < flat_std (sensör donması)
  4) İşaretlenen noktalarda model ve istatistik güncellenmez (taban çizgisi donar): kalıcı anomaliler
     süreleri boyunca işaretli kalır. max_flag_run'dan uzun süren işaretlemede öğrenme yeniden başlar.

Çıktı kodu (rule): bit maskesi  1=nokta, 2=seri, 4=cusum, 8=donma.
"""
import math

DEFAULTS = dict(
    period_sec=86400.0,   # mevsimsellik periyodu (saniye)
    basis="harmonic",     # mevsimsel taban: "harmonic" (sinüs/kosinüs) ya da "hat" (periyodik parçalı doğrusal profil)
    harmonics=1,          # "harmonic" tabanında harmonik sayısı
    knots=24,             # "hat" tabanında periyot başına düğüm sayısı
    lam=0.999,            # RLS unutma çarpanı
    warmup=360,           # bu kadar örnek boyunca istatistiksel kural yok (yalnızca donma kuralı)
    alpha=0.02,           # artık ortalama/varyans için üstel ağırlık
    k_point=4.0,
    k_run=3.0, n_run=3,
    cusum_k=0.5, cusum_h=8.0, cusum_cap=12.0,
    calm_z=1.0, n_calm=3,  # |z| < calm_z art arda n_calm örnek ise CUSUM sıfırlanır
    flat_window=10, flat_std=0.01,
    min_sigma=0.05,
    max_flag_run=360,
    rls_init=1000.0,
)


class K1Detector:
    def __init__(self, **overrides):
        p = dict(DEFAULTS)
        p.update(overrides)
        self.p = p
        self.hat = p["basis"] == "hat"
        self.dim = int(p["knots"]) if self.hat else 1 + 2 * int(p["harmonics"])
        self.n = 0
        self.theta = [0.0] * self.dim
        self.P = [[0.0] * self.dim for _ in range(self.dim)]
        self.res_mean = 0.0
        self.res_var = 0.0
        self.run = 0
        self.s_pos = 0.0
        self.s_neg = 0.0
        self.calm = 0
        self.flag_run = 0
        self.ring = []

    def _phi(self, ts_ms):
        t = ts_ms / 1000.0
        if self.hat:
            k = int(self.p["knots"])
            u = ((t % self.p["period_sec"]) / self.p["period_sec"]) * k
            fl = math.floor(u)
            frac = u - fl
            i0 = int(fl) % k
            phi = [0.0] * k
            phi[i0] = 1.0 - frac
            phi[(i0 + 1) % k] = frac
            return phi
        ph = 2.0 * math.pi * ((t % self.p["period_sec"]) / self.p["period_sec"])
        phi = [1.0]
        for h in range(1, int(self.p["harmonics"]) + 1):
            phi.append(math.sin(h * ph))
            phi.append(math.cos(h * ph))
        return phi

    def _rls_update(self, phi, x):
        lam = self.p["lam"]
        d = self.dim
        P, th = self.P, self.theta
        pphi = [0.0] * d
        for i in range(d):
            s = 0.0
            for j in range(d):
                s += P[i][j] * phi[j]
            pphi[i] = s
        denom = lam
        for i in range(d):
            denom += phi[i] * pphi[i]
        k = [pphi[i] / denom for i in range(d)]
        pred = 0.0
        for i in range(d):
            pred += phi[i] * th[i]
        err = x - pred
        for i in range(d):
            th[i] += k[i] * err
        newp = [[(P[i][j] - k[i] * pphi[j]) / lam for j in range(d)] for i in range(d)]
        for i in range(d):
            for j in range(d):
                P[i][j] = 0.5 * (newp[i][j] + newp[j][i])

    def process(self, ts_ms, x):
        p = self.p
        d = self.dim
        phi = self._phi(ts_ms)

        self.ring.append(x)
        if len(self.ring) > p["flat_window"]:
            self.ring.pop(0)
        flat = False
        if len(self.ring) >= p["flat_window"]:
            m = 0.0
            for v in self.ring:
                m += v
            m /= len(self.ring)
            ss = 0.0
            for v in self.ring:
                dv = v - m
                ss += dv * dv
            flat = math.sqrt(ss / len(self.ring)) < p["flat_std"]

        if self.n == 0:
            self.theta = [x] * d if self.hat else [x] + [0.0] * (d - 1)
            for i in range(d):
                self.P[i][i] = p["rls_init"]
            self.n = 1
            return dict(z=0.0, flag=1 if flat else 0, rule=8 if flat else 0, baseline=x, sigma=0.0)

        yhat = 0.0
        for i in range(d):
            yhat += phi[i] * self.theta[i]
        r = x - yhat
        sigma = max(math.sqrt(self.res_var), p["min_sigma"])

        z = 0.0
        point = runf = cus = False
        if self.n >= p["warmup"]:
            z = (r - self.res_mean) / sigma
            az = abs(z)
            point = az >= p["k_point"]
            self.run = self.run + 1 if az >= p["k_run"] else 0
            runf = self.run >= p["n_run"]
            self.s_pos = min(p["cusum_cap"], max(0.0, self.s_pos + z - p["cusum_k"]))
            self.s_neg = min(p["cusum_cap"], max(0.0, self.s_neg - z - p["cusum_k"]))
            cus = self.s_pos >= p["cusum_h"] or self.s_neg >= p["cusum_h"]
            self.calm = self.calm + 1 if az < p["calm_z"] else 0
            if self.calm >= p["n_calm"]:
                self.s_pos = 0.0
                self.s_neg = 0.0

        anomaly = point or runf or cus or flat
        rule = (1 if point else 0) | (2 if runf else 0) | (4 if cus else 0) | (8 if flat else 0)

        if anomaly:
            self.flag_run += 1
            learn = self.flag_run > p["max_flag_run"]
            if learn:
                self.s_pos = 0.0
                self.s_neg = 0.0
        else:
            self.flag_run = 0
            learn = True
        if learn:
            self._rls_update(phi, x)
            dr = r - self.res_mean
            self.res_mean += p["alpha"] * dr
            self.res_var = (1.0 - p["alpha"]) * (self.res_var + p["alpha"] * dr * dr)

        self.n += 1
        return dict(z=z, flag=1 if anomaly else 0, rule=rule, baseline=yhat, sigma=sigma)


def run(values, ts, **overrides):
    """Tüm seriyi sırayla işler; z, flag, rule, baseline, sigma listelerini döndürür."""
    det = K1Detector(**overrides)
    out = {"z": [], "flag": [], "rule": [], "baseline": [], "sigma": []}
    for t, x in zip(ts, values):
        r = det.process(t, x)
        for k in out:
            out[k].append(r[k])
    return out
