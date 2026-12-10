import time, sys
dur = float(sys.argv[1]) if len(sys.argv) > 1 else 240
t_end = time.monotonic() + dur
off = time.time() - time.monotonic()
print("start offset", round(off, 3), flush=True)
steps = 0
while time.monotonic() < t_end:
    time.sleep(0.05)
    now_off = time.time() - time.monotonic()
    if abs(now_off - off) > 0.1:
        steps += 1
        print(time.strftime("%H:%M:%S"), "duvar saati atladı:", round(now_off - off, 3), "sn", flush=True)
    off = now_off
print("bitti, atlama sayısı:", steps, flush=True)
