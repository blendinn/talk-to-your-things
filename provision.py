#!/usr/bin/env python3
"""Capstone ThingsBoard platform varlıklarını doğru sırayla kuran tek giriş noktası.

Mevcut faz kurulum betiklerini (kodlarını kopyalamadan ve değiştirmeden) alt süreç
olarak `faz1/wsl-run.sh` üzerinden sırayla çalıştırır. Veri yayını (`publish_*.py`)
veya uzun süreli yük testleri bu betiğe dahil değildir; yalnızca REST kurulumu yapar.

Varsayılan adımlar (sırasıyla):
  1. faz1      -> faz1/setup_platform.py          (K0 profil, cihaz ve 2 CF)
  2. faz2      -> faz2/setup_k1_platform.py       (K1 kural zinciri, profil ve 2 cihaz)
  3. campus    -> faz3/setup_campus.py            (Akıllı Kampüs hiyerarşisi, zincir, 12 cihaz, 7 CF)
  4. dashboard -> faz3/setup_dashboard.py         (Özel widget, paket ve Akıllı Kampüs panosu)
  5. monitor   -> faz4/setup_monitor.py           (Platform izleyici cihazı, 2 alarm CF, Platform İzleme panosu)
  6. telegram  -> faz5/telegram_e2e.py [setup()]  (Telegram alert chain, profil ve demo cihazı; test yayını yapmaz)

İsteğe bağlı adım (`--with-load` veya `--only load`):
  7. load      -> faz4/setup_load.py --devices 50 (4 yol x 50 = 200 yük testi cihazı)

Kullanım:
  python3 provision.py --dry-run
  python3 provision.py
  python3 provision.py --only campus
  python3 provision.py --with-load
"""
import argparse
import os
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from typing import List, Sequence, Tuple

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


@dataclass(frozen=True)
class Step:
    name: str
    rel_script: str
    description: str
    mode: str  # "script" | "telegram_setup"
    extra_args: Tuple[str, ...] = ()
    default_enabled: bool = True
    aliases: Tuple[str, ...] = ()


STEPS: Tuple[Step, ...] = (
    Step(
        name="faz1",
        rel_script="faz1/setup_platform.py",
        description="Faz 1: K0 anomali profili (capstone-anomaly), cihaz ve 2 CF",
        mode="script",
        aliases=("k0", "setup_platform", "setup_platform.py", "faz1/setup_platform.py"),
    ),
    Step(
        name="faz2",
        rel_script="faz2/setup_k1_platform.py",
        description="Faz 2: K1 anomaly chain, capstone-anomaly-k1 profili ve 2 cihaz",
        mode="script",
        aliases=("k1", "setup_k1_platform", "setup_k1_platform.py", "faz2/setup_k1_platform.py"),
    ),
    Step(
        name="campus",
        rel_script="faz3/setup_campus.py",
        description="Faz 3: Akıllı Kampüs varlıkları, Campus K1 chain, 12 cihaz ve 7 CF",
        mode="script",
        aliases=("faz3-campus", "setup_campus", "setup_campus.py", "faz3/setup_campus.py"),
    ),
    Step(
        name="dashboard",
        rel_script="faz3/setup_dashboard.py",
        description="Faz 3: Özel anomali widget'ı, paketi ve Akıllı Kampüs panosu",
        mode="script",
        aliases=("faz3-dashboard", "setup_dashboard", "setup_dashboard.py", "faz3/setup_dashboard.py"),
    ),
    Step(
        name="monitor",
        rel_script="faz4/setup_monitor.py",
        description="Faz 4: tb-platform-monitor cihazı, 2 alarm CF ve Platform İzleme panosu",
        mode="script",
        extra_args=("--window-min", "50", "--agg-ms", "15000"),
        aliases=("faz4-monitor", "setup_monitor", "setup_monitor.py", "faz4/setup_monitor.py"),
    ),
    Step(
        name="telegram",
        rel_script="faz5/telegram_e2e.py",
        description="Faz 5: Telegram alert chain, capstone-telegram profili ve demo cihazı (yalnızca kurulum)",
        mode="telegram_setup",
        aliases=("faz5", "faz5-telegram", "telegram_e2e", "telegram_e2e.py", "faz5/telegram_e2e.py"),
    ),
    Step(
        name="load",
        rel_script="faz4/setup_load.py",
        description="Faz 4: Yük testi için Load min chain ve 200 load-* cihazı (--with-load)",
        mode="script",
        extra_args=("--devices", "50"),
        default_enabled=False,
        aliases=("faz4-load", "setup_load", "setup_load.py", "faz4/setup_load.py"),
    ),
)

# Alt süreç başlatıcısı:
# 1) Mevcut kurulum betikleri (`faz1/setup_platform.py`, `faz3/setup_campus.py`, `faz4/setup_monitor.py`)
#    CF'leri silip yeniden oluşturmak üzere yazılmıştır. Bu sil-oluştur döngüsü hem ALARM türündeki
#    CF'lerde (varsayılan listede görünmediği için) HTTP 400 "already exists" hatasına yol açar hem de
#    RELATED_ENTITIES_AGGREGATION CF aktörlerini sıfırlayarak "şimdi" zamanlı 0.0 noktası üretir
#    (bkz. NOTLAR.md §9-10). Betik dosyalarını değiştirmeden: CF silme istekleri bellekte tutulur,
#    ardından gelen oluşturma isteği mevcut CF ile aynıysa dokunulmaz, farklıysa yerinde güncellenir.
# 2) `faz5/telegram_e2e.py` için sahte sunucu ve veri yayını çalıştırılmaz; yalnızca `setup(tb)` çağrılır.
CHILD_RUNNER = r"""
import os
import runpy
import sys

mode = sys.argv[1]
root_dir = sys.argv[2]
script_path = sys.argv[3]
extra_args = sys.argv[4:]

faz1_dir = os.path.join(root_dir, "faz1")
script_dir = os.path.dirname(script_path)
sys.path.insert(0, faz1_dir)
import tb_client

_orig_req = tb_client.TB.req
_stashed_cfs = {}

def _find_existing_cf(tb, etype, eid, cftype, cfname, auth, timeout):
    key = (etype, eid, cftype, cfname)
    if key in _stashed_cfs:
        return _stashed_cfs.pop(key)
    q = f"/api/calculatedField/{etype}/{eid}?pageSize=100&page=0&type={cftype}"
    items = _orig_req(tb, "GET", q, auth=auth, timeout=timeout).get("data", [])
    return next((c for c in items if c.get("name") == cfname), None)

def _idempotent_req(self, method, path, body=None, auth=True, timeout=60):
    if method == "DELETE" and path.startswith("/api/calculatedField/"):
        cf_id = path.rsplit("/", 1)[-1]
        old = _orig_req(self, "GET", f"/api/calculatedField/{cf_id}", auth=auth, timeout=timeout)
        if isinstance(old, dict):
            ent = old.get("entityId") or {}
            key = (ent.get("entityType"), ent.get("id"), old.get("type"), old.get("name"))
            _stashed_cfs[key] = old
        return None

    if method == "POST" and path == "/api/calculatedField" and isinstance(body, dict) and "id" not in body:
        ent = body.get("entityId") or {}
        etype, eid = ent.get("entityType"), ent.get("id")
        cftype, cfname = body.get("type"), body.get("name")
        if etype and eid and cftype and cfname:
            match = _find_existing_cf(self, etype, eid, cftype, cfname, auth, timeout)
            if match is not None:
                if match.get("configuration") == body.get("configuration"):
                    return match
                upd = dict(body)
                for k in ("id", "createdTime", "tenantId", "version"):
                    if k in match:
                        upd[k] = match[k]
                return _orig_req(self, "POST", path, body=upd, auth=auth, timeout=timeout)

    return _orig_req(self, method, path, body=body, auth=auth, timeout=timeout)

tb_client.TB.req = _idempotent_req
os.chdir(script_dir)

if mode == "telegram_setup":
    sys.path.insert(0, script_dir)
    import telegram_e2e
    env = tb_client.load_env(os.path.join(faz1_dir, "config.local.env"))
    tb = tb_client.TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    chain_id, _ = telegram_e2e.setup(tb)
    print(f"telegram zinciri ve demo cihazı hazır: chain_id={chain_id}")
else:
    sys.argv = [script_path, *extra_args]
    runpy.run_path(script_path, run_name="__main__")
"""


def to_wsl_path(win_or_posix_path: str) -> str:
    abspath = os.path.abspath(win_or_posix_path)
    if os.name != "nt":
        return abspath
    drive, tail = os.path.splitdrive(abspath)
    drive_letter = drive.rstrip(":").lower()
    rel = tail.replace("\\", "/").lstrip("/")
    return f"/mnt/{drive_letter}/{rel}"


def build_command(step: Step) -> Tuple[List[str], str]:
    wsl_root = to_wsl_path(ROOT_DIR)
    wsl_runner_sh = f"{wsl_root}/faz1/wsl-run.sh"
    wsl_script = f"{wsl_root}/{step.rel_script}"

    display_args = (" " + " ".join(step.extra_args)) if step.extra_args else ""
    if step.mode == "telegram_setup":
        display = f"bash faz1/wsl-run.sh {step.rel_script} [yalnızca setup(tb)]"
    else:
        display = f"bash faz1/wsl-run.sh {step.rel_script}{display_args}"

    inner = ["bash", wsl_runner_sh, "-c", CHILD_RUNNER, step.mode, wsl_root, wsl_script, *step.extra_args]
    if os.name == "nt":
        cmd = ["wsl", "-d", "Ubuntu", "-u", "root", "--", *inner]
    else:
        cmd = inner
    return cmd, display


def resolve_steps(only_values: Sequence[str], with_load: bool) -> List[Step]:
    if not only_values:
        return [s for s in STEPS if s.default_enabled or (with_load and s.name == "load")]

    requested: List[str] = []
    for raw in only_values:
        for part in raw.split(","):
            token = part.strip()
            if token:
                requested.append(token)

    selected_names = set()
    unknown = []
    for token in requested:
        norm = token.replace("\\", "/").lower()
        matched = None
        for s in STEPS:
            candidates = (s.name.lower(), *(a.lower() for a in s.aliases))
            if norm in candidates:
                matched = s.name
                break
        if matched is None:
            unknown.append(token)
        else:
            selected_names.add(matched)

    if unknown:
        valid = ", ".join(s.name for s in STEPS)
        raise SystemExit(f"Hata: bilinmeyen adım(lar): {', '.join(unknown)}. Geçerli adımlar: {valid}")

    # Tanımlı bağımlılık sırasını koru
    return [s for s in STEPS if s.name in selected_names]


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    valid_names = ", ".join(s.name for s in STEPS)
    parser = argparse.ArgumentParser(
        description="Capstone ThingsBoard demo varlıklarını sırayla ve tekrar çalıştırılabilir biçimde kurar."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Hiçbir değişiklik yapmadan çalıştırılacak adımları sırasıyla listeler.",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="ADIM",
        help=f"Yalnızca belirtilen adımı çalıştırır (geçerli adımlar: {valid_names}).",
    )
    parser.add_argument(
        "--with-load",
        action="store_true",
        help="Varsayılan olarak dışarıda bırakılan faz4/setup_load.py (200 yük cihazı) adımını ekler.",
    )
    parser.add_argument("--buildings", type=int, default=3, help="Kampüs bina sayısı (varsayılan 3).")
    parser.add_argument("--devices-per-building", type=int, default=4, help="Bina başına cihaz sayısı (varsayılan 4: 2 ortam, enerji, su).")
    return parser.parse_args(argv)


def print_final_summary(results: Sequence[Tuple[Step, str, float]], skipped: Sequence[Step], total_elapsed: float) -> None:
    print("\n" + "=" * 78)
    print("KURULUM ÖZETİ")
    print("=" * 78)
    print(f"{'Adım':<12} {'Durum':<12} {'Süre':>9}  {'Betik'}")
    print("-" * 78)
    for step, status, elapsed in results:
        print(f"{step.name:<12} {status:<12} {elapsed:>6.2f} sn  {step.rel_script}")
    for step in skipped:
        print(f"{step.name:<12} {'ATLANDI':<12} {'-':>9}  {step.rel_script}")
    print("-" * 78)
    ok_count = sum(1 for _, st, _ in results if st == "BAŞARILI")
    total_planned = len(results) + len(skipped)
    print(f"Sonuç: {ok_count}/{total_planned} adım başarılı | Toplam süre: {total_elapsed:.2f} sn")
    print("=" * 78)


def main(argv: Sequence[str] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    steps = resolve_steps(args.only, args.with_load)

    sys.path.insert(0, os.path.join(ROOT_DIR, "faz3"))
    import campus_common as cc
    try:
        cc.configure(args.buildings, args.devices_per_building)
    except ValueError as exc:
        raise SystemExit(f"Hata: {exc}")
    if (args.buildings, args.devices_per_building) != (3, 4):
        size = ("--buildings", str(args.buildings), "--devices-per-building", str(args.devices_per_building))
        steps = [replace(s, extra_args=size) if s.name == "campus" else s for s in steps]

    if not steps:
        print("Çalıştırılacak adım yok.")
        return 0

    for step in steps:
        abs_script = os.path.join(ROOT_DIR, *step.rel_script.split("/"))
        if not os.path.isfile(abs_script):
            print(f"Hata: kurulum betiği bulunamadı: {abs_script}", file=sys.stderr)
            return 1

    if args.dry_run:
        print(f"DRY-RUN: Toplam {len(steps)} adım çalıştırılacak (hiçbir değişiklik yapılmadı):")
        for idx, step in enumerate(steps, start=1):
            _, display_cmd = build_command(step)
            print(f"  [{idx}/{len(steps)}] {step.name:<10} | {display_cmd}")
            print(f"        Açıklama: {step.description}")
            if step.name == "campus":
                print(f"        Kampüs: {len(cc.BUILDINGS)} bina ({', '.join(b['name'] for b in cc.BUILDINGS)}), {len(cc.devices())} cihaz")
        if not args.with_load and not args.only:
            print("  Not: 'load' (faz4/setup_load.py, 200 yük cihazı) varsayılan olarak dışarıda bırakıldı; eklemek için --with-load kullanın.")
        return 0

    print(f"Capstone kurulum başlıyor ({len(steps)} adım)...")
    results: List[Tuple[Step, str, float]] = []
    t_start = time.monotonic()

    for idx, step in enumerate(steps, start=1):
        cmd, display_cmd = build_command(step)
        print(f"\n[{idx}/{len(steps)}] BAŞLIYOR: {step.name} — {step.description}")
        print(f"  Komut: {display_cmd}", flush=True)
        step_t0 = time.monotonic()
        proc = subprocess.run(cmd)
        step_dt = time.monotonic() - step_t0

        if proc.returncode == 0:
            results.append((step, "BAŞARILI", step_dt))
            print(f"[{idx}/{len(steps)}] ÖZET: {step.name} -> BAŞARILI ({step_dt:.2f} sn)", flush=True)
        else:
            results.append((step, f"BAŞARISIZ({proc.returncode})", step_dt))
            print(
                f"[{idx}/{len(steps)}] ÖZET: {step.name} -> BAŞARISIZ (çıkış kodu: {proc.returncode}, {step_dt:.2f} sn)",
                flush=True,
            )
            skipped = steps[idx:]
            print_final_summary(results, skipped, time.monotonic() - t_start)
            return proc.returncode or 1

    print_final_summary(results, (), time.monotonic() - t_start)
    return 0


if __name__ == "__main__":
    sys.exit(main())
