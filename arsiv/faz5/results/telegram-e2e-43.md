# Telegram düğümü: platformda uçtan uca (sahte Telegram sunucusuyla) (ThingsBoard CE 4.3.1.9)

| Sınama | Sonuç | Ayrıntı |
|---|:--:|---|
| A eşik altı ileti göndermez | ✓ | `mock'a gelen: 0` |
| B eşik üstü ileti doğru metinle gider | ✓ | `text='🔥 telegram-demo-01: sıcaklık 35 °C'` |
| C dakikalık sınır: 3 ileti gider, fazlası fallback'e düşer | ✓ | `ALERT=3 FALLBACK=2 örnek='⚠ Telegram gönderimi başarısız (dakikadaki ileti sınırı aşıldı (3)): telegram-demo-01 40 °C'` |
| D API hatası fallback'e düşer ve hata metnini taşır | ✓ | `FAIL istekleri=1 fallback='⚠ Telegram gönderimi başarısız (Bad Request: chat not found): telegram-demo-01 41 °C'` |
| E zaman aşımı fallback'e düşer | ✓ | `fallback='⚠ Telegram gönderimi başarısız (zaman aşımı (1000 ms)): telegram-demo-01 42 °C'` |

## 4.4 ↔ 4.3 yan yana

| Sınama | 4.4 | 4.3 |
|---|:--:|:--:|
| A eşik altı ileti göndermez | ✓ | ✓ |
| B eşik üstü ileti doğru metinle gider | ✓ | ✓ |
| C dakikalık sınır: 3 ileti gider, fazlası fallback'e düşer | ✓ | ✓ |
| D API hatası fallback'e düşer ve hata metnini taşır | ✓ | ✓ |
| E zaman aşımı fallback'e düşer | ✓ | ✓ |

4.4: 5/5; 4.3: 5/5
