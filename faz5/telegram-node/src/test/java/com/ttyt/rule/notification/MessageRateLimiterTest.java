package com.ttyt.rule.notification;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MessageRateLimiterTest {

    @Test
    void allowsUpToLimitThenBlocks() {
        MessageRateLimiter l = new MessageRateLimiter(3);
        assertTrue(l.tryAcquire(1_000));
        assertTrue(l.tryAcquire(1_100));
        assertTrue(l.tryAcquire(1_200));
        assertFalse(l.tryAcquire(1_300));
        assertFalse(l.tryAcquire(30_000));
    }

    @Test
    void windowSlidesAfterSixtySeconds() {
        MessageRateLimiter l = new MessageRateLimiter(2);
        assertTrue(l.tryAcquire(0));
        assertTrue(l.tryAcquire(10_000));
        assertFalse(l.tryAcquire(59_999));
        assertTrue(l.tryAcquire(60_000));      // ilk damga pencereden çıktı
        assertFalse(l.tryAcquire(60_001));     // 10_000 ve 60_000 pencerede
        assertTrue(l.tryAcquire(70_000));      // 10_000 çıktı
    }

    @Test
    void zeroOrNegativeMeansUnlimited() {
        MessageRateLimiter zero = new MessageRateLimiter(0);
        MessageRateLimiter negative = new MessageRateLimiter(-5);
        for (int i = 0; i < 1000; i++) {
            assertTrue(zero.tryAcquire(i));
            assertTrue(negative.tryAcquire(i));
        }
    }
}
