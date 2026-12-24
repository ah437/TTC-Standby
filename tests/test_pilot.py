import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from pilot_design import power  # noqa: E402


def make_days():
    rng = np.random.default_rng(3)
    delays = rng.poisson(1.5, 500).astype(float)
    return np.array([rng.gamma(2, 4, int(n)).sum() for n in delays]), delays


def test_no_effect_is_rarely_declared():
    minutes, delays = make_days()
    assert 0.03 < power(minutes, delays, days=130, effect=0.0) < 0.08


def test_power_grows_with_effect_and_time():
    minutes, delays = make_days()
    assert power(minutes, delays, 130, 0.4) > power(minutes, delays, 130, 0.2)
    assert power(minutes, delays, 520, 0.2) > power(minutes, delays, 130, 0.2)
