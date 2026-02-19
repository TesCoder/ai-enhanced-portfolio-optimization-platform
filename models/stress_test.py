from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from market_data.estimation import estimate_mu_sigma
from market_data.stooq import DEFAULT_STOOQ_ETF_DIR


@dataclass(frozen=True)
class StressScenario:
    name: str
    shock_bps: float | None = None
    shocks: dict[str, float] | None = None  # per-symbol shock returns (e.g., -0.30)


@dataclass(frozen=True)
class StressScenarioResult:
    name: str
    portfolio_return: float
    portfolio_drawdown: float
    recovery_years_estimate: float | None
    asset_shocks: dict[str, float]


DEFAULT_BOND_DURATIONS: dict[str, float] = {
    # Stylized duration approximations (order-of-magnitude) for rate-shock scenarios.
    "BIL": 0.2,
    "AGG": 6.0,
    "GOVT": 6.0,
    "TIP": 6.0,
    "LQD": 9.0,
    "HYG": 4.0,
}


def _normalize_weights(symbols: list[str], weights: dict[str, float] | None) -> dict[str, float]:
    if weights is None:
        w = 1.0 / len(symbols)
        return {s: float(w) for s in symbols}

    w_out: dict[str, float] = {}
    for s in symbols:
        key = s.strip().upper()
        if key not in weights:
            raise ValueError(f"Missing weight for symbol: {key}")
        w_out[key] = float(weights[key])

    ssum = float(sum(w_out.values()))
    if ssum <= 0 or not np.isfinite(ssum):
        raise ValueError("weights must sum to a positive finite number")
    return {k: v / ssum for k, v in w_out.items()}


def _rate_shock_returns(symbols: list[str], *, shock_bps: float) -> dict[str, float]:
    dy = float(shock_bps) / 10_000.0
    shocks: dict[str, float] = {s: 0.0 for s in symbols}
    for s in symbols:
        dur = DEFAULT_BOND_DURATIONS.get(s)
        if dur is None:
            continue
        shocks[s] = float(np.clip(-dur * dy, -0.9, 0.9))
    return shocks


def run_stress_test(
    symbols: list[str],
    *,
    weights: dict[str, float] | None = None,
    scenarios: list[StressScenario] | None = None,
    base_dir=DEFAULT_STOOQ_ETF_DIR,
    annualize: bool = True,
    trading_days: int = 252,
    min_observations: int = 252,
) -> dict[str, Any]:
    """
    Run a stylized stress test using shock scenarios.

    - This is *not* a historical replay engine; it applies scenario shocks to a single-step portfolio return.
    - For rate scenarios, bond ETFs are shocked using a duration approximation.
    """
    if not symbols:
        raise ValueError("symbols must be non-empty")

    symbols_u = [s.strip().upper() for s in symbols]
    w = _normalize_weights(symbols_u, weights)

    if scenarios is None:
        scenarios = [
            StressScenario(name="inflation_spike", shock_bps=150),
            StressScenario(name="growth_slowdown", shock_bps=-75),
            StressScenario(
                name="equity_crash",
                shocks={s: -0.30 for s in symbols_u if s in {"VTI", "IWM", "EFA", "VWO", "VNQ"}},
            ),
        ]

    est = estimate_mu_sigma(
        symbols_u,
        base_dir=base_dir,
        annualize=annualize,
        trading_days=trading_days,
        min_observations=min_observations,
    )
    mu = est.mu.reindex(symbols_u).to_numpy(dtype=float)
    expected_return = float(mu @ np.array([w[s] for s in symbols_u], dtype=float))

    results: list[StressScenarioResult] = []
    worst_case_loss = 0.0

    for sc in scenarios:
        if not sc.name.strip():
            raise ValueError("scenario.name must be non-empty")

        asset_shocks: dict[str, float] = {s: 0.0 for s in symbols_u}

        if sc.shock_bps is not None:
            asset_shocks.update(_rate_shock_returns(symbols_u, shock_bps=float(sc.shock_bps)))

        if sc.shocks:
            for k, v in sc.shocks.items():
                sym = k.strip().upper()
                if sym not in asset_shocks:
                    raise ValueError(f"scenario '{sc.name}' shock refers to unknown symbol: {sym}")
                asset_shocks[sym] = float(v)

        portfolio_return = float(sum(w[s] * asset_shocks[s] for s in symbols_u))
        portfolio_drawdown = float(max(0.0, -portfolio_return))
        worst_case_loss = max(worst_case_loss, portfolio_drawdown)

        recovery_years = None
        if expected_return > 0 and portfolio_drawdown > 0:
            recovery_years = float(portfolio_drawdown / expected_return)

        results.append(
            StressScenarioResult(
                name=sc.name,
                portfolio_return=portfolio_return,
                portfolio_drawdown=portfolio_drawdown,
                recovery_years_estimate=recovery_years,
                asset_shocks=asset_shocks,
            )
        )

    return {
        "symbols": symbols_u,
        "weights": w,
        "portfolio_expected_return": expected_return,
        "worst_case_loss": float(worst_case_loss),
        "scenarios": [r.__dict__ for r in results],
    }

