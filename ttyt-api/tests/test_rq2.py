"""RQ2 puanlama kuralı: veri bulamayan yanıt doğru sayılmaz."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.rq2 import correct  # noqa: E402

Q = {"kind": "name", "expected": "A Blok", "value": 67.8}


def test_comparison_needs_winner_value():
    assert correct(Q, "A Blok daha yüksekti: 67,8 kW.", 2)
    assert not correct(Q, "A Blok ve B Blok için güç verisi bulunmamaktadır.", 2)
