"""Platforma REST ile giriş yapılabiliyor mu, hangi varlıklar var? (Faz 1 hazırlık kontrolü)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

here = os.path.dirname(os.path.abspath(__file__))
env = load_env(os.path.join(here, "config.local.env"))
tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
print("login: OK")

me = tb.req("GET", "/api/auth/user")
print("authority:", me["authority"])
profiles = tb.req("GET", "/api/deviceProfiles?pageSize=100&page=0")["data"]
print("device profiles:", [(p["name"], p["id"]["id"]) for p in profiles])
devices = tb.req("GET", "/api/tenant/devices?pageSize=100&page=0")["data"]
print("devices:", len(devices), [d["name"] for d in devices][:12])
cfs = tb.req("GET", "/api/calculatedFields?pageSize=100&page=0")
print("calculated fields (tenant):", cfs.get("totalElements", len(cfs.get("data", []))))
