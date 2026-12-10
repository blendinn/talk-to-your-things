import time
t0m, t0w = time.monotonic(), time.time()
prev = None
for i in range(24):
    time.sleep(5)
    m, w = time.monotonic() - t0m, time.time() - t0w
    off = w - m
    print(time.strftime("%H:%M:%S"), "monoton=%.2f duvar=%.2f  fark(duvar-monoton)=%+.3f" % (m, w, off), flush=True)
