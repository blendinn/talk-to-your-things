"""G3 -- "Telegram AI alert chain": uyarıya yerel yapay zekâ açıklaması ekler; sahte Telegram ile uçtan uca sınar.

  Message Type Switch -(Post telemetry)-> "high temperature" -(True)-> REST "ai explain" (ttyt-api /internal/explain)
      -(Success)-> telegram "explained"   |   -(Failure)-> telegram "plain" (açıklamasız)
Profil: capstone-telegram-ai, cihaz: telegram-ai-demo-01. Var olan zincirlere dokunmaz.

Kullanım (WSL):  bash ../faz1/wsl-run.sh explain_chain.py                # sahte sunucuyla kur ve sına
                 bash ../faz1/wsl-run.sh explain_chain.py --real CHAT_ID # gerçek Telegram'a bağla (anahtar ortam değişkeninden)
"""
import argparse
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
from mock_telegram import MockTelegram  # noqa: E402
import telegram_e2e as t  # noqa: E402

CHAIN, PROFILE, DEVICE = "Telegram AI alert chain", "capstone-telegram-ai", "telegram-ai-demo-01"
EXPLAIN_URL = "http://127.0.0.1:8000/internal/explain"
REST_CLASS = "org.thingsboard.rule.engine.rest.TbRestApiCallNode"
PLAIN = "🔥 ${deviceName}: sıcaklık $[temperature] °C"


def apply_chain(tb, chain_id, chat="ALERT", api_base=t.MOCK_URL, token=t.TOKEN, explain_url=EXPLAIN_URL):
    flt, flt_ver = t.default_config(tb, t.FILTER_CLASS)
    flt = {**flt, "scriptLang": "TBEL", "tbelScript": "return msg.temperature > 30;"}
    rest = next(c for c in tb.req("GET", "/api/components/EXTERNAL?ruleChainType=CORE") if c["clazz"] == REST_CLASS)
    rest_cfg = copy.deepcopy(rest["configurationDescriptor"]["nodeDefinition"]["defaultConfiguration"])
    # Cihaz adı üst veridedir; modele ulaşsın diye gövde yerine mesaj verisi gönderilir, ad şablonda kalır.
    rest_cfg.update({"restEndpointUrlPattern": explain_url, "requestMethod": "POST", "readTimeoutMs": 90000,
                     "headers": {"Content-Type": "application/json"}})
    tg, tg_ver = t.default_config(tb, t.TELEGRAM_CLASS)
    base = {**tg, "botToken": token, "chatId": chat, "apiBaseUrl": api_base, "timeoutMs": 5000, "maxMessagesPerMinute": 10}
    nodes = [
        t.node(t.SWITCH_CLASS, "Message Type Switch", {"version": 0}, 300, 150),
        t.node(t.FILTER_CLASS, "high temperature", flt, 600, 150, flt_ver),
        t.node(REST_CLASS, "ai explain", rest_cfg, 900, 150, rest.get("configurationVersion", 0)),
        t.node(t.TELEGRAM_CLASS, "explained", {**base, "messageTemplate": PLAIN + "\nAI açıklaması: $[aciklama]"}, 1200, 100, tg_ver),
        t.node(t.TELEGRAM_CLASS, "plain", {**base, "messageTemplate": PLAIN}, 1200, 220, tg_ver),
    ]
    connections = [{"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"},
                   {"fromIndex": 1, "toIndex": 2, "type": "True"},
                   {"fromIndex": 2, "toIndex": 3, "type": "Success"},
                   {"fromIndex": 2, "toIndex": 4, "type": "Failure"}]
    tb.req("POST", "/api/ruleChain/metadata", {"ruleChainId": {"entityType": "RULE_CHAIN", "id": chain_id},
                                               "firstNodeIndex": 0, "nodes": nodes, "connections": connections,
                                               "ruleChainConnections": []})


def setup(tb):
    chains = tb.req("GET", "/api/ruleChains?pageSize=100&page=0&type=CORE")["data"]
    chain = next((c for c in chains if c["name"] == CHAIN), None) or tb.req(
        "POST", "/api/ruleChain", {"name": CHAIN, "type": "CORE", "debugMode": False, "root": False,
                                   "additionalInfo": {"description": "G3: AI açıklamalı Telegram uyarısı"}})
    chain_id = chain["id"]["id"]
    apply_chain(tb, chain_id)
    profile = tb.find_device_profile(PROFILE)
    if profile is None:
        body = tb.req("GET", f"/api/deviceProfile/{tb.find_device_profile('default')['id']['id']}")
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body.update({"name": PROFILE, "default": False, "description": "G3 sınama profili",
                     "defaultRuleChainId": {"entityType": "RULE_CHAIN", "id": chain_id}})
        profile = tb.req("POST", "/api/deviceProfile", body)
    device = tb.find_device(DEVICE) or tb.req("POST", "/api/device", {
        "name": DEVICE, "label": "G3 AI uyarı cihazı", "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": profile["id"]["id"]}})
    return chain_id, tb.device_token(device["id"]["id"])


def main():
    ap = argparse.ArgumentParser(description="AI açıklamalı Telegram zinciri")
    ap.add_argument("--real", metavar="CHAT_ID", help="gerçek Telegram sohbetine bağla (sınama yapmaz)")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    tb = TB(base, env["TB_USERNAME"], env["TB_PASSWORD"])
    chain_id, token = setup(tb)
    if args.real:
        apply_chain(tb, chain_id, chat=args.real, api_base="https://api.telegram.org", token="")
        print("zincir gerçek Telegram'a bağlandı (anahtar: TTYT_TELEGRAM_BOT_TOKEN)")
        return 0
    mock = MockTelegram(t.PORT).start()
    ok = True
    try:
        for name, url, want_ai in [("açıklamalı", EXPLAIN_URL, True), ("AI kapalıyken açıklamasız", "http://127.0.0.1:1/x", False)]:
            mock.log.clear()
            apply_chain(tb, chain_id, explain_url=url)
            t.time.sleep(3)
            t.post_temperature(base, token, 41)
            t.wait_for(lambda: mock.messages("ALERT"), timeout=120)
            text = mock.messages("ALERT")[0]["body"]["text"] if mock.messages("ALERT") else ""
            passed = "41" in text and (("AI açıklaması: " in text and "$[" not in text) if want_ai else "AI açıklaması" not in text)
            ok &= passed
            print(("GEÇTİ " if passed else "KALDI ") + name + " -> " + repr(text), flush=True)
    finally:
        mock.stop()
        apply_chain(tb, chain_id)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
