"""Prometheus ve süreç CPU ölçüm yardımcıları (platform izleyici)."""
import os
import time
import urllib.request

CLK = os.sysconf("SC_CLK_TCK")


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def find_pids():
    tb_pid, pg = None, []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            comm = _read(f"/proc/{entry}/comm").decode().strip()
            if comm == "postgres":
                pg.append(int(entry))
            elif comm == "java":
                cmd = _read(f"/proc/{entry}/cmdline").replace(b"\0", b" ").decode(errors="ignore")
                if "thingsboard" in cmd:
                    tb_pid = int(entry)
        except OSError:
            continue
    return tb_pid, pg


def proc_jiffies(pid):
    try:
        rest = _read(f"/proc/{pid}/stat").decode()
        rest = rest[rest.rfind(")") + 2:].split()
        return int(rest[11]) + int(rest[12])
    except (OSError, IndexError, ValueError):
        return 0


def cpu_snapshot(gen_pids=None):
    tb_pid, pg = find_pids()
    fields = [int(x) for x in _read("/proc/stat").decode().splitlines()[0].split()[1:]]
    busy = sum(fields[0:3]) + sum(fields[5:8])   # user nice system irq softirq steal (idle ve iowait hariç)
    gen = sum(proc_jiffies(p) for p in (gen_pids or [os.getpid()])) / CLK
    return {"t": time.monotonic(), "tb": proc_jiffies(tb_pid) if tb_pid else 0, "pg": sum(proc_jiffies(p) for p in pg),
            "sys": busy, "gen": gen, "tb_pid": tb_pid}


def prom_snapshot(base):
    try:
        text = urllib.request.urlopen(base + "/actuator/prometheus", timeout=10).read().decode()
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for line in text.splitlines():
        if not line or line[0] == "#":
            continue
        name, _, value = line.rpartition(" ")
        try:
            out[name] = float(value)
        except ValueError:
            pass
    return out


def prom_sum(snap, prefix, must=""):
    return sum(v for k, v in snap.items() if k.startswith(prefix) and must in k)
