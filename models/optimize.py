from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple, TypedDict

import numpy as np

from market_data.estimation import estimate_mu_sigma
from market_data.stooq import DEFAULT_STOOQ_ETF_DIR
from models.black_litterman import BlackLittermanView, black_litterman_posterior_mean
from models.explainability import build_explanation
from models.markowitz import Target, compute_efficient_frontier, optimize_markowitz
from models.regime import RegimeResult, compute_regime_simple_threshold


def equal_weight(symbols: List[str]) -> Dict[str, float]:
    if not symbols:
        return {}
    w = 1.0 / len(symbols)
    return {s: round(w, 4) for s in symbols}


class RegimeOutput(TypedDict):
    regime: str
    probability: float
    probability_bull: float
    signal_return: float
    lookback_days: int
    benchmark_symbol: str
    bull_threshold: float
    bear_threshold: float


class OptimizeOutput(TypedDict):
    weights: Dict[str, float]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    regime: RegimeOutput | None
    explanation: Dict[str, Any]


def optimize_portfolio(
    symbols: List[str],
    *,
    target: Target = "max_sharpe",
    allow_short: bool = False,
    risk_free_rate: float = 0.02,
    max_weight: float | None = None,
    use_black_litterman: bool = False,
    black_litterman_tau: float = 0.05,
    black_litterman_views: list[BlackLittermanView] | None = None,
    use_regime: bool = False,
    regime_benchmark_symbol: str = "VTI",
    regime_lookback_days: int = 63,
    regime_bull_threshold: float = 0.02,
    regime_bear_threshold: float = -0.02,
    regime_bear_risky_mu_shift: float = -0.03,
    regime_risky_symbols: list[str] | None = None,
    annualize: bool = True,
    trading_days: int = 252,
    data_base_dir: Path = DEFAULT_STOOQ_ETF_DIR,
    min_observations: int = 252,
) -> OptimizeOutput:
    if not symbols:
        raise ValueError("symbols must be non-empty")

    symbols_u = [s.strip().upper() for s in symbols]
    est = estimate_mu_sigma(
        symbols_u,
        base_dir=data_base_dir,
        annualize=annualize,
        trading_days=trading_days,
        min_observations=min_observations,
    )

    # Ensure ordering matches the request order.
    mu = est.mu.reindex(symbols_u).to_numpy(dtype=float)
    sigma = est.sigma.reindex(index=symbols_u, columns=symbols_u).to_numpy(dtype=float)

    if use_black_litterman and black_litterman_views:
        mu = black_litterman_posterior_mean(
            pi=mu,
            sigma=sigma,
            symbols=symbols_u,
            views=black_litterman_views,
            tau=float(black_litterman_tau),
        )

    regime_info: RegimeResult | None = None
    if use_regime:
        regime_info = compute_regime_simple_threshold(
            benchmark_symbol=regime_benchmark_symbol,
            lookback_days=regime_lookback_days,
            bull_threshold=regime_bull_threshold,
            bear_threshold=regime_bear_threshold,
            base_dir=data_base_dir,
        )

        risky_default = {"VTI", "IWM", "EFA", "VWO", "VNQ", "HYG", "LQD"}
        risky = {s.strip().upper() for s in (regime_risky_symbols or list(risky_default))}
        p_bear = 1.0 - float(regime_info.probability_bull)
        shift = float(regime_bear_risky_mu_shift) * p_bear
        if shift != 0.0:
            for i, sym in enumerate(symbols_u):
                if sym in risky:
                    mu[i] = float(mu[i] + shift)

    result = optimize_markowitz(
        mu,
        sigma,
        target=target,
        risk_free_rate=risk_free_rate,
        allow_short=allow_short,
        max_weight=max_weight,
    )

    w = np.asarray(result.weights, dtype=float).reshape(-1)
    if not allow_short:
        w = np.maximum(w, 0.0)
        s = float(w.sum())
        if s > 0:
            w = w / s

    weights = {sym: float(w[i]) for i, sym in enumerate(symbols_u)}

    # Build a deterministic explanation payload for UI/README.
    price_start = est.prices.index.min().date() if not est.prices.empty else None
    price_end = est.prices.index.max().date() if not est.prices.empty else None
    bl_ctx = None
    if use_black_litterman and black_litterman_views:
        bl_ctx = {
            "enabled": True,
            "tau": float(black_litterman_tau),
            "views": [
                {
                    "symbol": v.symbol.strip().upper(),
                    "expected_return": v.expected_return,
                    "excess_return": v.excess_return,
                    "confidence": float(v.confidence),
                }
                for v in black_litterman_views
            ],
        }
    reg_ctx = None
    if regime_info:
        reg_ctx = {
            "enabled": True,
            "model": "simple_threshold",
            "regime": regime_info.regime,
            "probability": float(regime_info.probability),
            "probability_bull": float(regime_info.probability_bull),
            "signal_return": float(regime_info.signal_return),
            "lookback_days": int(regime_info.lookback_days),
            "benchmark_symbol": str(regime_info.benchmark_symbol),
            "bull_threshold": float(regime_info.bull_threshold),
            "bear_threshold": float(regime_info.bear_threshold),
            "bear_risky_mu_shift": float(regime_bear_risky_mu_shift),
        }

    explanation = build_explanation(
        symbols=symbols_u,
        weights=weights,
        target=target,
        allow_short=allow_short,
        max_weight=max_weight,
        risk_free_rate=risk_free_rate,
        expected_return=float(result.expected_return),
        volatility=float(result.volatility),
        sharpe_ratio=float(result.sharpe_ratio),
        price_start=price_start,
        price_end=price_end,
        n_prices=int(est.prices.shape[0]),
        n_returns=int(est.returns.shape[0]),
        annualized=bool(est.annualized),
        trading_days=int(est.trading_days),
        black_litterman=bl_ctx,
        regime=reg_ctx,
        stress_test_available=True,
    )

    return {
        "weights": weights,
        "expected_return": float(result.expected_return),
        "volatility": float(result.volatility),
        "sharpe_ratio": float(result.sharpe_ratio),
        "regime": (
            {
                "regime": regime_info.regime,
                "probability": float(regime_info.probability),
                "probability_bull": float(regime_info.probability_bull),
                "signal_return": float(regime_info.signal_return),
                "lookback_days": int(regime_info.lookback_days),
                "benchmark_symbol": str(regime_info.benchmark_symbol),
                "bull_threshold": float(regime_info.bull_threshold),
                "bear_threshold": float(regime_info.bear_threshold),
            }
            if regime_info
            else None
        ),
        "explanation": explanation,
    }


def efficient_frontier(
    symbols: List[str],
    *,
    n_points: int = 25,
    allow_short: bool = False,
    risk_free_rate: float = 0.02,
    max_weight: float | None = None,
    use_black_litterman: bool = False,
    black_litterman_tau: float = 0.05,
    black_litterman_views: list[BlackLittermanView] | None = None,
    use_regime: bool = False,
    regime_benchmark_symbol: str = "VTI",
    regime_lookback_days: int = 63,
    regime_bull_threshold: float = 0.02,
    regime_bear_threshold: float = -0.02,
    regime_bear_risky_mu_shift: float = -0.03,
    regime_risky_symbols: list[str] | None = None,
    annualize: bool = True,
    trading_days: int = 252,
    data_base_dir: Path = DEFAULT_STOOQ_ETF_DIR,
    min_observations: int = 252,
) -> Tuple[List[OptimizeOutput], List[Dict[str, float]]]:
    if not symbols:
        raise ValueError("symbols must be non-empty")
    if n_points <= 0:
        raise ValueError("n_points must be > 0")

    symbols_u = [s.strip().upper() for s in symbols]
    est = estimate_mu_sigma(
        symbols_u,
        base_dir=data_base_dir,
        annualize=annualize,
        trading_days=trading_days,
        min_observations=min_observations,
    )

    mu = est.mu.reindex(symbols_u).to_numpy(dtype=float)
    sigma = est.sigma.reindex(index=symbols_u, columns=symbols_u).to_numpy(dtype=float)

    if use_black_litterman and black_litterman_views:
        mu = black_litterman_posterior_mean(
            pi=mu,
            sigma=sigma,
            symbols=symbols_u,
            views=black_litterman_views,
            tau=float(black_litterman_tau),
        )

    regime_info: RegimeResult | None = None
    if use_regime:
        regime_info = compute_regime_simple_threshold(
            benchmark_symbol=regime_benchmark_symbol,
            lookback_days=regime_lookback_days,
            bull_threshold=regime_bull_threshold,
            bear_threshold=regime_bear_threshold,
            base_dir=data_base_dir,
        )

        risky_default = {"VTI", "IWM", "EFA", "VWO", "VNQ", "HYG", "LQD"}
        risky = {s.strip().upper() for s in (regime_risky_symbols or list(risky_default))}
        p_bear = 1.0 - float(regime_info.probability_bull)
        shift = float(regime_bear_risky_mu_shift) * p_bear
        if shift != 0.0:
            for i, sym in enumerate(symbols_u):
                if sym in risky:
                    mu[i] = float(mu[i] + shift)

    points = compute_efficient_frontier(
        mu,
        sigma,
        n_points=n_points,
        risk_free_rate=risk_free_rate,
        allow_short=allow_short,
        max_weight=max_weight,
    )

    out: List[OptimizeOutput] = []
    for p in points:
        w = np.asarray(p.weights, dtype=float).reshape(-1)
        if not allow_short:
            w = np.maximum(w, 0.0)
            s = float(w.sum())
            if s > 0:
                w = w / s

        weights = {sym: float(w[i]) for i, sym in enumerate(symbols_u)}
        out.append(
            {
                "weights": weights,
                "expected_return": float(p.expected_return),
                "volatility": float(p.volatility),
                "sharpe_ratio": float(p.sharpe_ratio),
                "regime": None,
                "explanation": {},
            }
        )

    # Symbol-level points (for UI chart overlays).
    vols = np.sqrt(np.maximum(np.diag(sigma), 0.0))
    asset_metrics: List[Dict[str, float]] = []
    for i, sym in enumerate(symbols_u):
        asset_metrics.append(
            {
                "symbol": sym,
                "expected_return": float(mu[i]),
                "volatility": float(vols[i]),
            }
        )

    return out, asset_metrics


def placeholder_run(config: Dict[str, Any], symbols: List[str]) -> Dict[str, Any]:
    """
    Backwards-compatible placeholder entrypoint.
    """
    weights = equal_weight(symbols)
    return {"weights": weights, "config_used": config}
