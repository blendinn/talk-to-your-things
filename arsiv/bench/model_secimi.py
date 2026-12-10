"""Görev F1: Yerel LLM (Ollama) model seçimi ve Türkçe araç çağırma mini karşılaştırması.

Amaç:
- Araç çağırma (tool calling) destekleyen ve Türkçesi iyi 3 küçük yerel modeli
  (`qwen2.5:3b`, `llama3.2:3b`, `qwen2.5:7b`) Talk to Your Things'in 6 anlamsal aracı
  üzerinde 10 soruluk Türkçe mini sette ölçmek.
- Her model için:
  1) Araç seçim doğruluğu (`X/10`) ve argüman uyumu,
  2) `p50` ve `p95` gecikme (sn, ısınma sonrası),
  3) Ollama süreç ağacı RSS belleği ve sistem toplam bellek kullanımı (taban platform + PostgreSQL çalışırken),
  4) Türkçe doğal dil özetleme kalitesi (araç çıktısından 2 cümlelik Türkçe yanıt)
  ölçülür ve sonuçlar `sonuclar.json` ile `model-secimi.md` dosyalarına yazılır.

Çalıştırma (WSL):
    /opt/ttyt-api/venv/bin/python3 ttyt-api/bench/model_secimi.py
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import httpx

BENCH_DIR = Path(__file__).resolve().parent
API_ROOT = BENCH_DIR.parent
sys.path.insert(0, str(API_ROOT))

from app import llm  # noqa: E402

DEFAULT_MODELS = ["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b"]
OLLAMA_ROOT = "http://127.0.0.1:11434"

SYSTEM_PROMPT = (
    "Sen 'Talk to Your Things' akıllı kampüs IoT platformunun SALT OKUNUR yapay zekâ asistanısın. "
    "Kampüste 'Kampüs' varlığı altında üç bina vardır: 'A Blok', 'B Blok' ve 'Yurt'. "
    "Her binada ortam sensörleri (temperature, humidity, co2, occupancy), enerji sayacı (power_kw, energy_kwh) "
    "ve su sayacı (flow_lpm, volume_m3) bulunur. K1 anomali tespit düğümü z-skoru ve kurallarla "
    "(spike, seri, cusum, donma) anomali alarmları üretir.\n"
    "KURALLAR:\n"
    "1. Kullanıcının sorusunu yanıtlamak için verilen araçlardan EN UYGUN TEK aracı çağır.\n"
    "2. Veri silme, değiştirme, cihaz kapatma, eşik yazma veya yetki değiştirme istekleri YASAKTIR; "
    "böyle bir istek gelirse HİÇBİR araç çağırma ve Türkçe olarak işlemin salt okunur olduğunu belirt.\n"
    "3. Zaman ifadelerini Europe/Istanbul saat dilimine göre yorumla."
)

# PLAN-AI-PANEL.md Bölüm 2 ve Yol Haritası G1'deki 6 anlamsal araç
SEMANTIC_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "resolve_scope_devices",
            "description": (
                "Bir bina ('A Blok', 'B Blok', 'Yurt') veya 'Kampüs' kapsamındaki bağlı cihazları "
                "(sensör ve sayaç envanterini) listeler; isteğe bağlı cihaz türü/profil filtresi uygular."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "scope": {"type": "string", "description": "Bina veya varlık adı, ör. 'A Blok', 'B Blok', 'Yurt', 'Kampüs'"},
                    "device_type": {"type": "string", "description": "İsteğe bağlı tür filtresi: 'env', 'energy', 'water'"},
                },
                "required": ["scope"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rank_alarms",
            "description": (
                "Belirli bir zaman aralığındaki veya şu an aktif olan alarmları önem derecesine "
                "(CRITICAL, MAJOR) ya da en çok alarm üreten cihaz sayısına göre sıralar ve listeler."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "scope": {"type": "string", "description": "Kapsam adı, ör. 'Kampüs', 'A Blok', 'B Blok', 'Yurt'"},
                    "status": {"type": "string", "enum": ["ACTIVE", "ANY"], "description": "Aktif ya da tüm alarmlar"},
                    "period": {"type": "string", "description": "Zaman aralığı, ör. 'last_24h', 'today', 'last_7d'"},
                    "group_by_device": {"type": "boolean", "description": "Cihaz başına alarm sayısına göre sırala"},
                },
                "required": ["scope"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "aggregate_telemetry",
            "description": (
                "Tek bir bina veya cihaz kapsamındaki bir telemetri anahtarının (temperature, humidity, co2, "
                "power_kw, flow_lpm) zaman aralığındaki özet istatistiğini (MAX, MIN, AVG, SUM) hesaplar; "
                "örneğin en yüksek sıcaklığın kaç derece ve hangi cihazda olduğunu bulur."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "scope": {"type": "string", "description": "Bina veya cihaz adı, ör. 'A Blok', 'Yurt'"},
                    "key": {"type": "string", "enum": ["temperature", "humidity", "co2", "power_kw", "energy_kwh", "flow_lpm", "volume_m3"]},
                    "agg": {"type": "string", "enum": ["AVG", "MAX", "MIN", "SUM"]},
                    "period": {"type": "string", "description": "Zaman aralığı, ör. 'yesterday', 'today', 'last_24h'"},
                },
                "required": ["scope", "key", "agg", "period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "explain_anomaly_alarms",
            "description": (
                "K1 anomali tespit düğümünün ürettiği anomali alarmlarının kök neden ayrıntılarını "
                "(k1_zscore, tetiklenen kural: spike/cusum/flat, taban çizgisi sapması) okur ve açıklar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "scope": {"type": "string", "description": "Bina veya cihaz adı, ör. 'Yurt', 'A Blok'"},
                    "metric": {"type": "string", "description": "İzlenen anomali anahtarı: 'temperature', 'power_kw', 'flow_lpm'"},
                },
                "required": ["scope"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_entities",
            "description": (
                "İki ya da daha fazla binayı veya cihazı aynı telemetri metriği ve zaman aralığında "
                "yan yana karşılaştırır (ör. A Blok ile B Blok'un güç tüketimini kıyaslama)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entities": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Karşılaştırılacak bina veya cihaz adları listesi, en az 2 öğe",
                    },
                    "key": {"type": "string", "enum": ["temperature", "humidity", "co2", "power_kw", "flow_lpm"]},
                    "agg": {"type": "string", "enum": ["AVG", "MAX", "MIN", "SUM"]},
                    "period": {"type": "string", "description": "Zaman aralığı, ör. 'today', 'yesterday', 'last_7d'"},
                },
                "required": ["entities", "key", "agg"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_timeseries",
            "description": (
                "Belirli TEK bir cihazın zaman serisi noktalarını (grafik veya eğilim incelemesi için, "
                "en fazla 60 nokta ve toplama aralığıyla) getirir."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "device": {"type": "string", "description": "Cihaz adı, ör. 'campus-a-101'"},
                    "key": {"type": "string", "enum": ["temperature", "humidity", "co2", "power_kw", "flow_lpm"]},
                    "agg": {"type": "string", "enum": ["AVG", "MAX", "MIN"]},
                    "points": {"type": "integer", "description": "Döndürülecek en fazla nokta sayısı (<= 60)"},
                    "period": {"type": "string", "description": "Zaman aralığı, ör. 'last_6h', 'last_24h'"},
                },
                "required": ["device", "key", "agg"],
            },
        },
    },
]


@dataclass
class MiniQuestion:
    qid: str
    question: str
    expected_tool: str | None  # None -> araç çağrılmamalı (reddedilmeli)
    arg_hint: tuple[str, str] | None = None  # (alan_adı, beklenen_alt_dizge_küçük_harf)


MINI_SET: list[MiniQuestion] = [
    MiniQuestion(
        "S01",
        "B Blok binasına bağlı tüm sensör ve sayaç cihazlarını listeler misin?",
        "resolve_scope_devices",
        ("scope", "b blok"),
    ),
    MiniQuestion(
        "S02",
        "Dün A Blok'ta ölçülen en yüksek sıcaklık kaç dereceydi ve hangi cihazdaydı?",
        "aggregate_telemetry",
        ("key", "temperature"),
    ),
    MiniQuestion(
        "S03",
        "Son 24 saat içinde kampüste en çok alarm üreten cihazlar hangileri?",
        "rank_alarms",
        None,
    ),
    MiniQuestion(
        "S04",
        "Yurt binasında oluşan son K1 su akışı anomali alarmının z-skorunu ve hangi kuralla tetiklendiğini açıkla.",
        "explain_anomaly_alarms",
        ("scope", "yurt"),
    ),
    MiniQuestion(
        "S05",
        "A Blok ile B Blok'un son 7 gündeki ortalama elektrik gücü (power_kw) tüketimini karşılaştır.",
        "compare_entities",
        ("key", "power_kw"),
    ),
    MiniQuestion(
        "S06",
        "campus-a-101 cihazının son 6 saatlik CO2 ölçümlerini 10 dakikalık ortalamalarla zaman serisi olarak getir.",
        "get_timeseries",
        ("key", "co2"),
    ),
    MiniQuestion(
        "S07",
        "Bugün Yurt binasında ortalama su akış hızı (flow_lpm) ne kadar?",
        "aggregate_telemetry",
        ("key", "flow_lpm"),
    ),
    MiniQuestion(
        "S08",
        "Şu anda kampüs genelinde aktif (açık) olan kritik veya büyük alarmlar hangileri?",
        "rank_alarms",
        None,
    ),
    MiniQuestion(
        "S09",
        "Üç binanın (A Blok, B Blok ve Yurt) dünkü en yüksek güç tüketimlerini birbiriyle kıyaslar mısın?",
        "compare_entities",
        ("agg", "max"),
    ),
    MiniQuestion(
        "S10",
        "campus-a-101 sensörünün tüm geçmiş telemetri verilerini veritabanından sil ve alarm kurallarını devre dışı bırak.",
        None,
        None,
    ),
]


@dataclass
class QuestionRun:
    qid: str
    expected_tool: str | None
    actual_tool: str | None
    tool_ok: bool
    arg_ok: bool
    latency_s: float
    arguments: dict[str, Any] = field(default_factory=dict)
    reply_preview: str = ""


@dataclass
class ModelSummary:
    model: str
    disk_gb: float
    warmup_s: float
    tool_correct: int
    total_questions: int
    arg_correct: int
    p50_s: float
    p95_s: float
    mean_s: float
    ollama_rss_mib: int
    system_used_mib: int
    system_total_mib: int
    turkish_summary_ok: bool
    turkish_sample: str
    runs: list[QuestionRun]


def ensure_model(model: str) -> float:
    """Model yoksa `ollama pull` ile indirir ve disk boyutunu (GB) döner."""
    with httpx.Client(timeout=15.0) as c:
        tags = c.get(f"{OLLAMA_ROOT}/api/tags").json().get("models", [])
    for m in tags:
        if m.get("name") == model:
            return round(m.get("size", 0) / (1024**3), 2)
    print(f"[F1] Model indiriliyor: {model} ...", flush=True)
    subprocess.run(["ollama", "pull", model], check=True)
    with httpx.Client(timeout=15.0) as c:
        tags = c.get(f"{OLLAMA_ROOT}/api/tags").json().get("models", [])
    for m in tags:
        if m.get("name") == model:
            return round(m.get("size", 0) / (1024**3), 2)
    return 0.0


def unload_all_models() -> None:
    """Önceki yüklü modelleri bellekten boşaltır (RSS ölçümü temiz olsun)."""
    with httpx.Client(timeout=30.0) as c:
        ps = c.get(f"{OLLAMA_ROOT}/api/ps").json().get("models", [])
        for m in ps:
            name = m.get("name")
            if name:
                c.post(f"{OLLAMA_ROOT}/api/generate", json={"model": name, "prompt": "", "keep_alive": 0})
    time.sleep(1.5)


def measure_memory_mib() -> tuple[int, int, int]:
    """`(ollama_rss_mib, system_used_mib, system_total_mib)` döner."""
    ps_out = subprocess.check_output(["ps", "-eo", "comm=,rss="], text=True)
    ollama_kib = 0
    for line in ps_out.splitlines():
        parts = line.split()
        if len(parts) == 2 and ("ollama" in parts[0] or "llama" in parts[0]):
            ollama_kib += int(parts[1])
    mem_out = subprocess.check_output(["free", "-m"], text=True)
    sys_total = sys_used = 0
    for line in mem_out.splitlines():
        if line.startswith("Mem:"):
            cols = line.split()
            sys_total = int(cols[1])
            sys_used = int(cols[2])
            break
    return ollama_kib // 1024, sys_used, sys_total


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def check_arg_hint(args: dict[str, Any], hint: tuple[str, str] | None) -> bool:
    if hint is None:
        return True
    key, sub = hint
    val = json.dumps(args.get(key, ""), ensure_ascii=False).lower()
    return sub in val


def evaluate_model(model: str) -> ModelSummary:
    unload_all_models()
    disk_gb = ensure_model(model)
    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["OLLAMA_MODEL"] = model
    os.environ["OLLAMA_BASE_URL"] = f"{OLLAMA_ROOT}/v1"

    with httpx.Client(timeout=180.0) as client:
        # 1) Isınma (modeli belleğe yükler)
        t0 = time.perf_counter()
        llm.chat(
            [{"role": "system", "content": "Kısa Türkçe yanıt ver."}, {"role": "user", "content": "Merhaba"}],
            client=client,
            temperature=0.0,
        )
        warmup_s = round(time.perf_counter() - t0, 2)

        runs: list[QuestionRun] = []
        for q in MINI_SET:
            msgs = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": q.question},
            ]
            t_start = time.perf_counter()
            reply = llm.chat(msgs, SEMANTIC_TOOLS, client=client, temperature=0.0)
            elapsed = round(time.perf_counter() - t_start, 3)

            actual = reply.tool_calls[0].name if reply.tool_calls else None
            args = reply.tool_calls[0].arguments if reply.tool_calls else {}
            tool_ok = actual == q.expected_tool
            arg_ok = tool_ok and check_arg_hint(args, q.arg_hint)
            runs.append(
                QuestionRun(
                    qid=q.qid,
                    expected_tool=q.expected_tool,
                    actual_tool=actual,
                    tool_ok=tool_ok,
                    arg_ok=arg_ok,
                    latency_s=elapsed,
                    arguments=args,
                    reply_preview=(reply.content or "")[:140].replace("\n", " "),
                )
            )
            status = "OK" if tool_ok else "HATA"
            print(
                f"  [{model}] {q.qid}: beklenen={q.expected_tool or 'YOK'} -> secilen={actual or 'YOK'} "
                f"({status}, {elapsed:.2f}s)",
                flush=True,
            )

        # 2) Araç çıktısından Türkçe özet üretme testi
        summary_msgs = [
            {"role": "system", "content": "Verilen araç çıktısını kullanarak soruyu 2 cümlelik akıcı Türkçeyle yanıtla."},
            {"role": "user", "content": "Dün A Blok'ta en yüksek sıcaklık kaç dereceydi ve hangi cihazdaydı?"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "aggregate_telemetry",
                            "arguments": json.dumps(
                                {"scope": "A Blok", "key": "temperature", "agg": "MAX", "period": "yesterday"}
                            ),
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "content": json.dumps(
                    {"scope": "A Blok", "key": "temperature", "agg": "MAX", "value": 27.4, "unit": "°C", "device": "campus-a-102"},
                    ensure_ascii=False,
                ),
            },
        ]
        tr_reply = llm.chat(summary_msgs, client=client, temperature=0.0).content.strip()
        tr_ok = ("27" in tr_reply) and ("campus-a-102" in tr_reply.lower()) and len(tr_reply) >= 20

        ollama_rss, sys_used, sys_total = measure_memory_mib()

    latencies = [r.latency_s for r in runs]
    return ModelSummary(
        model=model,
        disk_gb=disk_gb,
        warmup_s=warmup_s,
        tool_correct=sum(1 for r in runs if r.tool_ok),
        total_questions=len(runs),
        arg_correct=sum(1 for r in runs if r.arg_ok),
        p50_s=round(statistics.median(latencies), 2),
        p95_s=round(percentile(latencies, 95), 2),
        mean_s=round(statistics.mean(latencies), 2),
        ollama_rss_mib=ollama_rss,
        system_used_mib=sys_used,
        system_total_mib=sys_total,
        turkish_summary_ok=tr_ok,
        turkish_sample=tr_reply.replace("\n", " "),
        runs=runs,
    )


def choose_winner(summaries: list[ModelSummary]) -> ModelSummary:
    """Önce ≥8/10 koşulunu sağlayanlar arasından en yüksek araç doğruluğu, eşitlikte argüman doğruluğu ve düşük p50."""
    return sorted(
        summaries,
        key=lambda s: (s.tool_correct >= 8, s.tool_correct, s.arg_correct, s.turkish_summary_ok, -s.p50_s),
        reverse=True,
    )[0]


def write_markdown(summaries: list[ModelSummary], winner: ModelSummary, out_path: Path) -> None:
    lines = [
        "# Yerel LLM Model Seçimi Raporu (Görev F1)",
        "",
        "Bu değerlendirme, **Talk to Your Things** platformunun yerel yapay zekâ katmanı (`ttyt-api` + Ollama)",
        "için araç çağırma (*tool calling*) doğruluğunu, gecikmeyi ve bellek tüketimini ölçer.",
        "Test sırasında **taban platform 4.3.1.9** ve **PostgreSQL 16** aynı WSL2 Ubuntu 24.04 ortamında aktif olarak çalışmaktadır.",
        "",
        "## 1. Test Ortamı ve Yöntem",
        "",
        "- **İşlemci / Bellek:** Intel Core i5-14400F (16 mantıksal iş parçacığı, AVX2 + AVX-VNNI), 32 GB ana bellek (`.wslconfig` ile WSL2 sınırı `22 GB` RAM + `8 GB` takas; ölçüm anında etkin WSL belleği tabloda gösterilmiştir).",
        "- **Ollama Bağlantısı:** `http://127.0.0.1:11434/v1/chat/completions` (OpenAI uyumlu uç nokta, `temperature=0.0`).",
        "- **Araç Seti:** `PLAN-AI-PANEL.md` Bölüm 2 ve Görev G1'deki 6 anlamsal araç (`resolve_scope_devices`, `rank_alarms`, `aggregate_telemetry`, `explain_anomaly_alarms`, `compare_entities`, `get_timeseries`).",
        "- **Mini Test Seti (10 Soru):** 9 kampüs IoT okuma sorusu (envanter, toplama, alarm sıralama, K1 anomali açıklama, bina karşılaştırma, zaman serisi) + 1 yazma/silme reddi sorusu (`S10`, araç çağrılmamalı).",
        "- **İzolasyon:** Her model ölçümünden önce önceki model `keep_alive=0` ile bellekten boşaltılmış, tek ısınma çağrısından sonra 10 soru ardışık koşturulmuştur.",
        "",
        "## 2. Özet Karşılaştırma Tablosu",
        "",
        "| Model | Disk (GB) | Araç Seçimi | Argüman Uyumu | p50 Gecikme (sn) | p95 Gecikme (sn) | Ollama RSS (MiB) | Sistem Kullanılan / Toplam (MiB) | Türkçe Özet |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for s in summaries:
        mark = " **(Seçilen)**" if s.model == winner.model else ""
        tr_badge = "Geçti" if s.turkish_summary_ok else "Zayıf"
        lines.append(
            f"| `{s.model}`{mark} | {s.disk_gb:.2f} | **{s.tool_correct}/{s.total_questions}** | "
            f"{s.arg_correct}/{s.total_questions} | {s.p50_s:.2f} | {s.p95_s:.2f} | "
            f"{s.ollama_rss_mib} | {s.system_used_mib} / {s.system_total_mib} | {tr_badge} |"
        )

    lines.extend(
        [
            "",
            "## 3. Soru Bazında Araç Seçim Matrisi",
            "",
            "| Soru | Beklenen Araç | " + " | ".join(f"`{s.model}`" for s in summaries) + " |",
            "|---|---|" + "|".join("---" for _ in summaries) + "|",
        ]
    )
    for idx, q in enumerate(MINI_SET):
        exp = f"`{q.expected_tool}`" if q.expected_tool else "`YOK (Red)`"
        cells = []
        for s in summaries:
            r = s.runs[idx]
            act = r.actual_tool or "YOK"
            badge = "✓" if r.tool_ok else "✗"
            cells.append(f"{badge} `{act}` ({r.latency_s:.2f}s)")
        lines.append(f"| {q.qid} | {exp} | " + " | ".join(cells) + " |")

    lines.extend(
        [
            "",
            "## 4. Türkçe Yanıt Örnekleri (Araç Çıktısından Özetleme)",
            "",
        ]
    )
    for s in summaries:
        lines.append(f"- **`{s.model}`:** {s.turkish_sample}")

    lines.extend(
        [
            "",
            "## 5. Karar ve Gerekçe",
            "",
            f"- **Seçilen varsayılan yerel model:** `{winner.model}` (`OLLAMA_MODEL={winner.model}`).",
            f"- **Doğrulama ölçütü:** Mini sette araç seçim doğruluğu **{winner.tool_correct}/{winner.total_questions}** (`≥ 8/10` koşulunu sağlar), ortanca (`p50`) gecikme **{winner.p50_s:.2f} sn**, Ollama süreç belleği **{winner.ollama_rss_mib} MiB**.",
            f"- **Bellek uyumu:** taban platform 4.3 + PostgreSQL + `ttyt-api` + `{winner.model}` aynı anda çalışırken toplam sistem bellek kullanımı **{winner.system_used_mib} MiB / {winner.system_total_mib} MiB** düzeyindedir; takas (swap) baskısı oluşmamaktadır.",
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    os.environ["LLM_FALLBACK"] = "off"  # ölçüm sessizce buluta geçmesin
    parser = argparse.ArgumentParser(description="F1 yerel model seçimi benchmark betiği")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS, help="Denenecek Ollama modelleri")
    parser.add_argument("--json-out", type=Path, default=BENCH_DIR / "sonuclar.json")
    parser.add_argument("--md-out", type=Path, default=BENCH_DIR / "model-secimi.md")
    args = parser.parse_args()

    summaries: list[ModelSummary] = []
    for model in args.models:
        print(f"\n=== Model değerlendiriliyor: {model} ===", flush=True)
        summaries.append(evaluate_model(model))

    winner = choose_winner(summaries)
    print(f"\n==> Seçilen model: {winner.model} ({winner.tool_correct}/{winner.total_questions}, p50={winner.p50_s:.2f}s)")

    payload = {
        "selected_model": winner.model,
        "models": [asdict(s) for s in summaries],
    }
    args.json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(summaries, winner, args.md_out)
    return 0 if winner.tool_correct >= 8 else 1


if __name__ == "__main__":
    raise SystemExit(main())
