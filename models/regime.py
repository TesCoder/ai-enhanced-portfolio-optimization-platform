from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from market_data.estimation import load_close_prices
from market_data.stooq import DEFAULT_STOOQ_ETF_DIR


Regime = Literal["bull", "bear"]


@dataclass(frozen=True)
class RegimeResult:
    regime: Regime
    probability: float  # confidence in the chosen regime
    probability_bull: float
    signal_return: float
    lookback_days: int
    benchmark_symbol: str
    bull_threshold: float
    bear_threshold: float


def compute_regime_simple_threshold(
    *,
    benchmark_symbol: str = "VTI",
    lookback_days: int = 63,
    bull_threshold: float = 0.02,
    bear_threshold: float = -0.02,
    base_dir=DEFAULT_STOOQ_ETF_DIR,
) -> RegimeResult:
    """
    Simple regime classifier based on a benchmark's lookback return:

    - if lookback_return >= bull_threshold -> bull (p_bull=1)
    - if lookback_return <= bear_threshold -> bear (p_bull=0)
    - else p_bull interpolates linearly between thresholds

    This is an MVP "regime-aware" signal intended for deterministic behavior.
    """
    if lookback_days <= 0:
        raise ValueError("lookback_days must be > 0")
    if not (bull_threshold > bear_threshold):
        raise ValueError("bull_threshold must be > bear_threshold")

    sym = benchmark_symbol.strip().upper()
    if not sym:
        raise ValueError("benchmark_symbol must be non-empty")

    prices = load_close_prices([sym], base_dir=base_dir)[sym]
    if len(prices) < lookback_days + 1:
        raise ValueError(
            f"Not enough price history for {sym}: need {lookback_days + 1} prices, have {len(prices)}"
        )

    end = float(prices.iloc[-1])
    start = float(prices.iloc[-(lookback_days + 1)])
    if not (np.isfinite(end) and np.isfinite(start)) or start <= 0:
        raise ValueError("Invalid price data for regime computation")

    signal_return = end / start - 1.0

    if signal_return >= bull_threshold:
        p_bull = 1.0
    elif signal_return <= bear_threshold:
        p_bull = 0.0
    else:
        p_bull = (signal_return - bear_threshold) / (bull_threshold - bear_threshold)

    p_bull = float(np.clip(p_bull, 0.0, 1.0))
    regime: Regime = "bull" if p_bull >= 0.5 else "bear"
    probability = p_bull if regime == "bull" else 1.0 - p_bull

    return RegimeResult(
        regime=regime,
        probability=float(probability),
        probability_bull=float(p_bull),
        signal_return=float(signal_return),
        lookback_days=int(lookback_days),
        benchmark_symbol=sym,
        bull_threshold=float(bull_threshold),
        bear_threshold=float(bear_threshold),
    )

