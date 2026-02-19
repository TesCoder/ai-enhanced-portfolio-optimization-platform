from __future__ import annotations

from pathlib import Path

import pytest

from models.regime import compute_regime_simple_threshold


def test_regime_simple_threshold_bull_on_uptrend_fixture() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    r = compute_regime_simple_threshold(
        benchmark_symbol="VTI",
        lookback_days=10,
        bull_threshold=0.01,
        bear_threshold=-0.01,
        base_dir=base_dir,
    )
    assert r.regime == "bull"
    assert r.probability == 1.0


def test_regime_simple_threshold_bear_when_below_bear_threshold() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    r = compute_regime_simple_threshold(
        benchmark_symbol="VTI",
        lookback_days=10,
        bull_threshold=0.2,
        bear_threshold=0.1,
        base_dir=base_dir,
    )
    assert r.regime == "bear"
    assert r.probability == 1.0


def test_regime_probability_interpolates_between_thresholds() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    r = compute_regime_simple_threshold(
        benchmark_symbol="VTI",
        lookback_days=10,
        bull_threshold=0.10,
        bear_threshold=-0.10,
        base_dir=base_dir,
    )
    assert 0.0 < r.probability_bull < 1.0
    assert r.regime in ("bull", "bear")
    assert 0.5 <= r.probability <= 1.0


def test_regime_invalid_thresholds_error() -> None:
    with pytest.raises(ValueError):
        compute_regime_simple_threshold(bull_threshold=0.0, bear_threshold=0.0)

