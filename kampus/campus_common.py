"""Faz 3 -- Akıllı Kampüs modeli: ortak tanımlar (varlıklar, cihazlar, izlenen anahtarlar, K1 düğüm ayarları).

Kampüs: 3 bina (A Blok, B Blok, Yurt); her binada 2 ortam sensörü, 1 enerji sayacı, 1 su sayacı = 12 cihaz.
K1 düğümü (Faz 2) üç ayrı anahtarda çalışır: temperature, power_kw, flow_lpm.
"""
import copy

STEP_MIN = 10                 # örnekleme aralığı (dakika)
DAYS = 4
N = DAYS * 24 * 60 // STEP_MIN  # 576 örnek / cihaz
LOCAL_UTC_OFFSET_H = 3.0      # yerel saat = UTC+3 (profil saatleri yerel saate göre)

BUILDINGS = [
    {"name": "A Blok", "slug": "a", "profile": "lecture", "p0": 30.0, "p1": 90.0, "f0": 1.5, "f1": 30.0, "room_cap": (60, 40)},
    {"name": "B Blok", "slug": "b", "profile": "lab", "p0": 45.0, "p1": 70.0, "f0": 1.5, "f1": 18.0, "room_cap": (40, 30)},
    {"name": "Yurt", "slug": "yurt", "profile": "dorm", "p0": 35.0, "p1": 60.0, "f0": 2.0, "f1": 45.0, "room_cap": (4, 4)},
]

DEVICE_PROFILES = {  # profil adı -> (tür, telemetri anahtarları)
    "campus-env-sensor": ("env", ["temperature", "humidity", "co2", "occupancy"]),
    "campus-energy-meter": ("energy", ["power_kw", "energy_kwh"]),
    "campus-water-meter": ("water", ["flow_lpm", "volume_m3"]),
}


DEVICES_PER_BUILDING = 4      # enerji + su + (M-2) ortam sensörü
_BASE_BUILDINGS = tuple(BUILDINGS)


def configure(buildings=3, devices_per_building=4):
    """Kampüs şablonunu büyütür/küçültür (BUILDINGS yerinde değişir). Varsayılanlar bugünkü 3 bina, 12 cihaz."""
    global DEVICES_PER_BUILDING
    if not 1 <= buildings <= 26 or not 3 <= devices_per_building <= 20:
        raise ValueError("bina sayısı 1-26, bina başına cihaz sayısı 3-20 olmalı")
    DEVICES_PER_BUILDING = devices_per_building
    rooms = devices_per_building - 2
    out = []
    for i in range(buildings):
        b = dict(_BASE_BUILDINGS[i % len(_BASE_BUILDINGS)])
        if i >= len(_BASE_BUILDINGS):
            letter = "CDEFGHIJKLMNOPQRSTUVWXYZ"[i - len(_BASE_BUILDINGS)]
            b.update(name=f"{letter} Blok", slug=letter.lower())
        b["room_cap"] = tuple(b["room_cap"][r % 2] for r in range(max(rooms, 2)))
        out.append(b)
    BUILDINGS[:] = out


def devices():
    """Cihaz listesi: ad, bina, tür, profil, oda indeksi (varsayılan 12 cihaz)."""
    out = []
    for b in BUILDINGS:
        for r in range(DEVICES_PER_BUILDING - 2):
            out.append({"name": f"campus-{b['slug']}-{r + 1}01-env", "building": b["name"], "slug": b["slug"],
                        "kind": "env", "profile": "campus-env-sensor", "room": r})
        out.append({"name": f"campus-{b['slug']}-energy", "building": b["name"], "slug": b["slug"],
                    "kind": "energy", "profile": "campus-energy-meter", "room": 0})
        out.append({"name": f"campus-{b['slug']}-water", "building": b["name"], "slug": b["slug"],
                    "kind": "water", "profile": "campus-water-meter", "room": 0})
    return out


# K1 ile izlenen anahtarlar: anahtar -> tür, çıktı öneki, donma eşiği
MONITORED = {
    "temperature": {"kind": "env", "prefix": "k1_temp_", "flatStd": 0.01},
    "power_kw": {"kind": "energy", "prefix": "k1_pwr_", "flatStd": 0.01},
    "flow_lpm": {"kind": "water", "prefix": "k1_flow_", "flatStd": 0.0},   # 0 = donma kuralı kapalı
}

# Düğüm varsayılanları (AnomalyDetectionNodeConfiguration ile aynı)
NODE_DEFAULTS = {
    "valueKey": "temperature", "outputPrefix": "k1_", "periodSeconds": 86400.0, "seasonalBasis": "harmonic",
    "harmonics": 1, "hatKnots": 24, "forgettingFactor": 0.999, "warmupSamples": 360, "residualAlpha": 0.02, "pointThreshold": 4.0,
    "runThreshold": 3.0, "runLength": 3, "cusumSlack": 0.5, "cusumThreshold": 8.0, "cusumCap": 12.0,
    "calmThreshold": 1.0, "calmLength": 3, "flatWindow": 10, "flatStd": 0.01, "minSigma": 0.05,
    "maxFlagRun": 360, "rlsInit": 1000.0,
}
# Kampüs ayarları. İlk (önceden seçilen) deneme: harmonik taban, 3 harmonik, ısınma 36 örnek -> geliştirme verisinde F1 0.20.
# Geliştirme verisinde (S1) 9 varyant denendikten sonra seçilen son ayar: "hat" tabanı (24 düğüm), ısınma 144 örnek (24 saat);
# en uzun işaret süresi 144 örnek (24 saat), donma penceresi 6 örnek (1 saat). Held-out veri (S2) bu seçimden sonra üretildi.
CAMPUS_OVERRIDES = {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144, "maxFlagRun": 144, "flatWindow": 6}
CAMPUS_FIRST_GUESS = {"seasonalBasis": "harmonic", "harmonics": 3, "warmupSamples": 36, "maxFlagRun": 144, "flatWindow": 6}


def node_config(key, **extra):
    cfg = copy.deepcopy(NODE_DEFAULTS)
    cfg.update(CAMPUS_OVERRIDES)
    cfg.update({"valueKey": key, "outputPrefix": MONITORED[key]["prefix"], "flatStd": MONITORED[key]["flatStd"]})
    cfg.update(extra)
    return cfg


_PY_NAMES = {
    "periodSeconds": "period_sec", "seasonalBasis": "basis", "harmonics": "harmonics", "hatKnots": "knots",
    "forgettingFactor": "lam", "warmupSamples": "warmup",
    "residualAlpha": "alpha", "pointThreshold": "k_point", "runThreshold": "k_run", "runLength": "n_run",
    "cusumSlack": "cusum_k", "cusumThreshold": "cusum_h", "cusumCap": "cusum_cap", "calmThreshold": "calm_z",
    "calmLength": "n_calm", "flatWindow": "flat_window", "flatStd": "flat_std", "minSigma": "min_sigma",
    "maxFlagRun": "max_flag_run", "rlsInit": "rls_init",
}


def py_params(key, **extra):
    """node_config(key) -> k1_reference.K1Detector parametreleri."""
    cfg = node_config(key, **extra)
    return {py: cfg[js] for js, py in _PY_NAMES.items()}
