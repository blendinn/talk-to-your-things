package com.ttyt.rule.notification;

import java.util.ArrayDeque;
import java.util.Deque;

/**
 * Kayan pencereli (60 sn) ileti sınırlayıcı. Telegram, aynı sohbete dakikada yaklaşık 20 iletiden fazlasında 429 döndürür;
 * düğüm bunu beklemeden kendi tarafında keser ve fazlasını "Failure" ilişkisine yollar.
 * {@code maxPerMinute <= 0}: sınırsız.
 */
public final class MessageRateLimiter {

    private static final long WINDOW_MS = 60_000L;

    private final int maxPerMinute;
    private final Deque<Long> stamps = new ArrayDeque<>();

    public MessageRateLimiter(int maxPerMinute) {
        this.maxPerMinute = maxPerMinute;
    }

    public synchronized boolean tryAcquire(long nowMs) {
        if (maxPerMinute <= 0) {
            return true;
        }
        while (!stamps.isEmpty() && nowMs - stamps.peekFirst() >= WINDOW_MS) {
            stamps.pollFirst();
        }
        if (stamps.size() >= maxPerMinute) {
            return false;
        }
        stamps.addLast(nowMs);
        return true;
    }

    public int getMaxPerMinute() {
        return maxPerMinute;
    }
}
