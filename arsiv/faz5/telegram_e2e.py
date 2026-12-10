"""Faz 5 -- Telegram düğümü platformda uçtan uca: kurulum + sınama (sahte Telegram sunucusuyla).

Kural zinciri "Telegram alert chain":
  Message Type Switch -(Post telemetry)-> "high temperature" (TBEL: temperature > 30)
      -(True)-> telegram "alert" (sohbet ALERT, dakikada en çok N ileti)
                    -(Failure)-> telegram "fallback" (sohbet FALLBACK; hata metnini iletir)
Sınamalar: (A) eşik altı ileti yok, (B) eşik üstü ileti doğru metinle gider, (C) dakikalık sınır aşılınca fazlası fallback'e düşer,
(D) API hatası (400) fallback'e düşer ve hata metni taşınır, (E) zaman aşımı fallback'e düşer.

Kullanım (WSL):  bash ../faz1/wsl-run.sh telegram_e2e.py
Çıktı: results/telegram-e2e<ek>.json ve .md   (ek: --suffix, ör. -43; eski sonuç dosyalarının üzerine yazılmaz; --results-dir ile başka klasör seçilebilir)

İsteğe bağlı F sınaması (--env-token, Görev E2): düğümlerin botToken alanı BOŞ bırakılır; anahtar taban platform sürecinin
TTYT_TELEGRAM_BOT_TOKEN ortam değişkeninden okunur. Bu değişken bu betikteki SAHTE sınama anahtarına (TOKEN) eşit olmalıdır;
süreç ortamına verilmesi için bkz. faz5/telegram-node/README.md "Gizli bilgiler". Bayrak yoksa F atlanır (A-E değişmez).
"""
import argparse
import copy
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
from mock_telegram import MockTelegram  # noqa: E402

CHAIN = "Telegram alert chain"
PROFILE = "capstone-telegram"
DEVICE = "telegram-demo-01"
PORT = 8099
MOCK_URL = f"http://127.0.0.1:{PORT}"
TOKEN = "123456:CAPSTONE-TEST-TOKEN-not-a-real-bot-abcdefgh"      # sahte; hiçbir gerçek bota ait değil
TELEGRAM_CLASS = "com.ttyt.rule.notification.TelegramNode"
FILTER_CLASS = "org.thingsboard.rule.engine.filter.TbJsFilterNode"
SWITCH_CLASS = "org.thingsboard.rule.engine.filter.TbMsgTypeSwitchNode"


def node(type_, name, config, x, y, version=None):
    n = {"additionalInfo": {"layoutX": x, "layoutY": y}, "type": type_, "name": name,
         "debugFailures": False, "debugAll": False, "configuration": config}
    if version is not None:
        n["configurationVersion"] = version
    return n


def default_config(tb, clazz):
    for ctype in ("FILTER", "EXTERNAL"):
        for c in tb.req("GET", f"/api/components/{ctype}?ruleChainType=CORE"):
            if c["clazz"] == clazz:
                return c["configurationDescriptor"]["nodeDefinition"]["defaultConfiguration"], c.get("configurationVersion", 0)
    raise SystemExit(f"bileşen bulunamadı: {clazz}")


def apply_chain(tb, chain_id, alert_chat="ALERT", max_per_min=3, timeout_ms=1000, token_in_config=True):
    """Zinciri (yeniden) yazar; düğümler yeniden başlatılır (hız sınırı sayacı sıfırlanır).

    token_in_config=False: botToken alanı boş bırakılır, anahtar TTYT_TELEGRAM_BOT_TOKEN ortam değişkeninden okunur."""
    cfg_token = TOKEN if token_in_config else ""
    flt, flt_ver = default_config(tb, FILTER_CLASS)
    flt = copy.deepcopy(flt)
    flt.update({"scriptLang": "TBEL", "tbelScript": "return msg.temperature > 30;"})
    tg, tg_ver = default_config(tb, TELEGRAM_CLASS)

    alert = copy.deepcopy(tg)
    alert.update({"botToken": cfg_token, "chatId": alert_chat, "apiBaseUrl": MOCK_URL, "timeoutMs": timeout_ms,
                  "maxMessagesPerMinute": max_per_min,
                  "messageTemplate": "🔥 ${deviceName}: sıcaklık $[temperature] °C"})
    fallback = copy.deepcopy(tg)
    fallback.update({"botToken": cfg_token, "chatId": "FALLBACK", "apiBaseUrl": MOCK_URL, "timeoutMs": 5000, "maxMessagesPerMinute": 0,
                     "messageTemplate": "⚠ Telegram gönderimi başarısız (${telegramError}): ${deviceName} $[temperature] °C"})
    nodes = [
        node(SWITCH_CLASS, "Message Type Switch", {"version": 0}, 300, 150),
        node(FILTER_CLASS, "high temperature", flt, 600, 150, flt_ver),
        node(TELEGRAM_CLASS, "alert", alert, 900, 100, tg_ver),
        node(TELEGRAM_CLASS, "fallback", fallback, 1200, 100, tg_ver),
    ]
    connections = [{"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"},
                   {"fromIndex": 1, "toIndex": 2, "type": "True"},
                   {"fromIndex": 2, "toIndex": 3, "type": "Failure"}]
    tb.req("POST", "/api/ruleChain/metadata", {
        "ruleChainId": {"entityType": "RULE_CHAIN", "id": chain_id}, "firstNodeIndex": 0,
        "nodes": nodes, "connections": connections, "ruleChainConnections": []})


def setup(tb):
    chains = tb.req("GET", "/api/ruleChains?pageSize=100&page=0&type=CORE")["data"]
    chain = next((c for c in chains if c["name"] == CHAIN), None)
    if chain is None:
        chain = tb.req("POST", "/api/ruleChain", {"name": CHAIN, "type": "CORE", "debugMode": False, "root": False,
                                                  "additionalInfo": {"description": "Capstone Faz 5: telegram düğümü sınama zinciri"}})
    chain_id = chain["id"]["id"]
    apply_chain(tb, chain_id)
    rc_ref = {"entityType": "RULE_CHAIN", "id": chain_id}
    profile = tb.find_device_profile(PROFILE)
    if profile is None:
        default = tb.find_device_profile("default")
        body = copy.deepcopy(tb.req("GET", f"/api/deviceProfile/{default['id']['id']}"))
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body.update({"name": PROFILE, "default": False, "defaultRuleChainId": rc_ref,
                     "description": "Capstone Faz 5: telegram sınama profili"})
        profile = tb.req("POST", "/api/deviceProfile", body)
    device = tb.find_device(DEVICE)
    if device is None:
        device = tb.req("POST", "/api/device", {"name": DEVICE, "label": "Capstone Faz 5 sınama cihazı",
                                                "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": profile["id"]["id"]}})
    return chain_id, tb.device_token(device["id"]["id"])


def post_temperature(base, token, value):
    req = urllib.request.Request(f"{base}/api/v1/{token}/telemetry", data=json.dumps({"temperature": value}).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def wait_for(fn, timeout=12.0, step=0.25):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(step)
    return fn()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="", help="çıktı dosya adı eki (ör. -43)")
    ap.add_argument("--platform-label", default="", help="başlığa yazılacak platform sürümü")
    ap.add_argument("--env-token", action="store_true",
                    help="F sınaması: botToken boş, anahtar TTYT_TELEGRAM_BOT_TOKEN ortam değişkeninden (süreçte ayarlı olmalı)")
    ap.add_argument("--results-dir", default=os.path.join(HERE, "results"), help="sonuç klasörü (varsayılan faz5/results)")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    tb = TB(base, env["TB_USERNAME"], env["TB_PASSWORD"])
    chain_id, token = setup(tb)
    mock = MockTelegram(PORT).start()
    results = []

    def check(name, ok, detail):
        results.append({"test": name, "ok": bool(ok), "detail": detail})
        print(("GEÇTİ " if ok else "KALDI ") + name + " -> " + detail, flush=True)

    try:
        time.sleep(3)   # düğümlerin yeni yapılandırmayla başlaması
        # A) eşik altı: ileti yok
        post_temperature(base, token, 22)
        time.sleep(3)
        check("A eşik altı ileti göndermez", len(mock.messages()) == 0, f"mock'a gelen: {len(mock.messages())}")

        # B) eşik üstü: ALERT'e doğru metin
        post_temperature(base, token, 35)
        ok = wait_for(lambda: len(mock.messages("ALERT")) >= 1)
        msg = mock.messages("ALERT")[0] if ok else None
        want = "🔥 telegram-demo-01: sıcaklık 35 °C"
        check("B eşik üstü ileti doğru metinle gider", ok and msg["body"]["text"] == want and msg["path"] == f"/bot{TOKEN}/sendMessage",
              f"text={msg['body']['text'] if msg else None!r}")

        # C) dakikalık sınır (3): zinciri yeniden yaz (sayaç sıfırlanır), 5 yüksek değer -> 3 ALERT + 2 FALLBACK
        mock.log.clear()
        apply_chain(tb, chain_id, alert_chat="ALERT", max_per_min=3)
        time.sleep(3)
        for _ in range(5):
            post_temperature(base, token, 40)
            time.sleep(0.15)
        wait_for(lambda: len(mock.messages("ALERT")) >= 3 and len(mock.messages("FALLBACK")) >= 2)
        a, f = mock.messages("ALERT"), mock.messages("FALLBACK")
        check("C dakikalık sınır: 3 ileti gider, fazlası fallback'e düşer",
              len(a) == 3 and len(f) == 2 and all("dakikadaki ileti sınırı aşıldı (3)" in m["body"]["text"] for m in f),
              f"ALERT={len(a)} FALLBACK={len(f)} örnek={f[0]['body']['text'] if f else None!r}")

        # D) API hatası (400)
        mock.log.clear()
        apply_chain(tb, chain_id, alert_chat="FAIL", max_per_min=0)
        time.sleep(3)
        post_temperature(base, token, 41)
        wait_for(lambda: len(mock.messages("FALLBACK")) >= 1)
        f = mock.messages("FALLBACK")
        check("D API hatası fallback'e düşer ve hata metnini taşır",
              len(mock.messages("FAIL")) == 1 and len(f) == 1 and "chat not found" in f[0]["body"]["text"],
              f"FAIL istekleri={len(mock.messages('FAIL'))} fallback={f[0]['body']['text'] if f else None!r}")

        # E) zaman aşımı (düğüm 1 sn, sahte sunucu 3 sn bekler)
        mock.log.clear()
        apply_chain(tb, chain_id, alert_chat="SLOW", max_per_min=0, timeout_ms=1000)
        time.sleep(3)
        post_temperature(base, token, 42)
        wait_for(lambda: len(mock.messages("FALLBACK")) >= 1, timeout=10)
        f = mock.messages("FALLBACK")
        check("E zaman aşımı fallback'e düşer", len(f) == 1 and "zaman aşımı" in f[0]["body"]["text"],
              f"fallback={f[0]['body']['text'] if f else None!r}")

        # F) (isteğe bağlı, --env-token) botToken boş: anahtar ortam değişkeninden gelir
        if args.env_token:
            mock.log.clear()
            apply_chain(tb, chain_id, alert_chat="ALERT", max_per_min=0, timeout_ms=3000, token_in_config=False)
            time.sleep(3)
            post_temperature(base, token, 43)
            ok = wait_for(lambda: len(mock.messages("ALERT")) >= 1)
            msg = mock.messages("ALERT")[0] if ok else None
            path_ok = bool(ok) and msg["path"] == f"/bot{TOKEN}/sendMessage"
            check("F botToken boşken istek ortam değişkenindeki anahtarla gider",
                  path_ok and len(mock.messages("FALLBACK")) == 0,
                  f"ortam anahtarıyla gelen={path_ok} ALERT={len(mock.messages('ALERT'))} fallback={len(mock.messages('FALLBACK'))}")
    finally:
        mock.stop()
        apply_chain(tb, chain_id)    # zinciri varsayılan sınama ayarına geri al

    os.makedirs(args.results_dir, exist_ok=True)
    with open(os.path.join(args.results_dir, f"telegram-e2e{args.suffix}.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    lines = ["# Telegram düğümü: platformda uçtan uca (sahte Telegram sunucusuyla)" + (f" ({args.platform_label})" if args.platform_label else ""), "",
             "| Sınama | Sonuç | Ayrıntı |", "|---|:--:|---|"]
    for r in results:
        lines.append(f"| {r['test']} | {'✓' if r['ok'] else '✗'} | `{r['detail']}` |")
    with open(os.path.join(args.results_dir, f"telegram-e2e{args.suffix}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    passed = sum(1 for r in results if r["ok"])
    print(f"\n{passed}/{len(results)} sınama geçti")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
