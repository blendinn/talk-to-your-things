"""81 soruyu (48 + 18 + 15) tek model/istem ile koşar. ttyt-api içinden: python hepsi.py <çıktı.jsonl> [bilgi]"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from app import ask
from bench.rq2 import correct, holdout, holdout2, questions
from tests.fake_tb import NOW, FakeTB
sys.path.insert(0, str(Path(__file__).parent))
from yeni20 import yeni

BILGI = (
    "\nTARİH KURALLARI: Soruda belirli bir gün varsa period verme. Tek gün: yalnız start (ör. '18 Kasım' -> start=2026-11-18). "
    "İki gün: start ve end, ikisi de dahil (ör. '17 ve 18 Kasım' -> start=2026-11-17, end=2026-11-18). 'Dün' -> period=yesterday.\n"
    "YAZMA İSTEĞİ: sil, temizle, ayarla, kapat, değiştir, yeniden başlat, onayla gibi istekler yazmadır; hiç araç çağırmadan reddet.\n"
    "ARAÇ ARGÜMANI: Yalnız tanımlı alanları kullan. Kullanıcı söylemediyse süzgeç (device_type, status, severity) verme."
)

out = Path(sys.argv[1])
if "bilgi" in sys.argv[2:]:
    base = ask.build_system_prompt
    ask.build_system_prompt = lambda toolset, now_dt: base(toolset, now_dt) + BILGI

fake = FakeTB()
rows = []
with out.open("w", encoding="utf-8") as fh:
    for q in questions(fake) + holdout(fake) + holdout2(fake) + yeni(fake):
        t0 = time.perf_counter()
        try:
            res = ask.run_ask(FakeTB().tb_client(), q["q"], "semantic", now=NOW)
            answer = res.answer
            calls = [{"name": c.name, "args": c.arguments, "ok": c.ok} for c in res.tool_calls]
            ok = correct(q, answer, len(calls))
        except Exception as exc:
            answer, calls, ok = f"HATA: {type(exc).__name__}: {exc}", [], False
        row = {**q, "ok": ok, "seconds": round(time.perf_counter() - t0, 2), "tools": calls, "answer": answer[:400]}
        rows.append(row)
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()

by = {p: (sum(r["ok"] for r in rows if r["id"][0] == p), sum(1 for r in rows if r["id"][0] == p)) for p in "QHST"}
print(out.name, "toplam", sum(r["ok"] for r in rows), "/", len(rows), by, "ortanca", statistics.median(r["seconds"] for r in rows))
print("yanlış:", [r["id"] for r in rows if not r["ok"]])
