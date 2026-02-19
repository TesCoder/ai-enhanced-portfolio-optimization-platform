"""
market_data/estimation.py
Uses stooq.py to load close prices for a list of symbols into one aligned price matrix (same date index)
Computes daily returns from prices (simple pct returns or log returns)
Estimates:
μ expected returns (mean or EMA)
Σ covariance matrix (sample covariance)
Optionally annualizes μ and Σ (default uses 252 trading days)
Wraps the results in ReturnEstimates (a dataclass holding prices, returns, mu, sigma, and metadata)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal, Sequence

import numpy as np
import pandas as pd

from .stooq import DEFAULT_STOOQ_ETF_DIR, read_stooq_ascii_ohlcv, stooq_symbol_to_filename


ReturnsMethod = Literal["simple", "log"]
MuMethod = Literal["mean", "ema"]


@dataclass(frozen=True)
class ReturnEstimates:
    symbols: list[str]
    prices: pd.DataFrame
    returns: pd.DataFrame
    mu: pd.Series
    sigma: pd.DataFrame
    annualized: bool
    trading_days: int
    returns_method: ReturnsMethod
    mu_method: MuMethod


def load_close_prices(
    symbols: Sequence[str],
    *,
    base_dir: Path = DEFAULT_STOOQ_ETF_DIR,
) -> pd.DataFrame:
    """
    Load close prices for each symbol and align on the intersection of dates.
    """
    if not symbols:
        raise ValueError("symbols must be non-empty")

    series_list: list[pd.Series] = []
    for s in symbols:
        sym = s.strip().upper()
        if not sym:
            raise ValueError("symbols must be non-empty strings")

        path = base_dir / stooq_symbol_to_filename(sym)
        df = read_stooq_ascii_ohlcv(path)
        close = df["close"].rename(sym).dropna()
        series_list.append(close)

    prices = pd.concat(series_list, axis=1, join="inner").sort_index()
    if prices.empty:
        raise ValueError("No overlapping dates across symbols; cannot build price matrix")
    return prices


def compute_returns(prices: pd.DataFrame, *, method: ReturnsMethod = "simple") -> pd.DataFrame:
    if prices.empty:
        raise ValueError("prices is empty")

    if method == "simple":
        rets = prices.pct_change()
    elif method == "log":
        rets = np.log(prices).diff()
    else:
        raise ValueError(f"Unknown returns method: {method}")

    rets = rets.dropna(how="any")
    if rets.empty:
        raise ValueError("returns matrix is empty after dropna")
    return rets


def _estimate_mu(returns: pd.DataFrame, *, method: MuMethod, ema_halflife: int) -> pd.Series:
    if method == "mean":
        return returns.mean()
    if method == "ema":
        if ema_halflife <= 0:
            raise ValueError("ema_halflife must be > 0")
        return returns.ewm(halflife=ema_halflife, adjust=False).mean().iloc[-1]
    raise ValueError(f"Unknown mu method: {method}")


def estimate_mu_sigma(
    symbols: Sequence[str],
    *,
    base_dir: Path = DEFAULT_STOOQ_ETF_DIR,
    returns_method: ReturnsMethod = "simple",
    mu_method: MuMethod = "mean",
    ema_halflife: int = 63,
    annualize: bool = True,
    trading_days: int = 252,
    min_observations: int = 252,
) -> ReturnEstimates:
    """
    Build aligned returns and estimate (mu, Sigma).

    - `mu` is the expected return estimate per asset (daily, unless annualize=True).
    - `sigma` is the covariance matrix (daily, unless annualize=True).
    """
    prices = load_close_prices(symbols, base_dir=base_dir)
    returns = compute_returns(prices, method=returns_method)

    if len(returns) < min_observations:
        raise ValueError(
            f"Not enough return observations: {len(returns)} < {min_observations}. "
            "Choose a longer history window or reduce min_observations."
        )

    mu = _estimate_mu(returns, method=mu_method, ema_halflife=ema_halflife)
    sigma = returns.cov()

    if annualize:
        if trading_days <= 0:
            raise ValueError("trading_days must be > 0")
        mu = mu * trading_days
        sigma = sigma * trading_days

    syms = [s.strip().upper() for s in symbols]
    return ReturnEstimates(
        symbols=syms,
        prices=prices,
        returns=returns,
        mu=mu,
        sigma=sigma,
        annualized=annualize,
        trading_days=trading_days,
        returns_method=returns_method,
        mu_method=mu_method,
    )

