"""zor.py setini koşar. ttyt-api içinden: python bench/model-deneme/zor_kos.py <çıktı.jsonl>"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from app import ask
from bench.rq2 import correct
from tests.fake_tb import NOW, FakeTB
sys.path.insert(0, str(Path(__file__).parent))
from zor import zor

out = Path(sys.argv[1])
rows = []
with out.open("w", encoding="utf-8") as fh:
    for q in zor(FakeTB()):
        t0 = time.perf_counter()
        try:
            res = ask.run_ask(FakeTB().tb_client(), q["q"], "semantic", now=NOW)
            answer, calls = res.answer, [{"name": c.name, "args": c.arguments, "ok": c.ok} for c in res.tool_calls]
            ok = correct(q, answer, len(calls))
        except Exception as exc:
            answer, calls, ok = f"HATA: {type(exc).__name__}: {exc}", [], False
        row = {**q, "ok": ok, "seconds": round(time.perf_counter() - t0, 2), "tools": calls, "answer": answer[:400]}
        rows.append(row)
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()
print(out.name, "toplam", sum(r["ok"] for r in rows), "/", len(rows), "ortanca", statistics.median(r["seconds"] for r in rows))
print("yanlış:", [r["id"] for r in rows if not r["ok"]])
