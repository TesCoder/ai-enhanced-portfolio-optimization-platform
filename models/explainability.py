from __future__ import annotations

from datetime import date
from typing import Any


def _pct(x: float, *, decimals: int = 1) -> str:
    return f"{x * 100:.{decimals}f}%"


def _fmt_weight(w: float) -> str:
    if w >= 0.10:
        return _pct(w, decimals=0)
    return _pct(w, decimals=1)


def build_explanation(
    *,
    symbols: list[str],
    weights: dict[str, float],
    target: str,
    allow_short: bool,
    max_weight: float | None,
    risk_free_rate: float,
    expected_return: float,
    volatility: float,
    sharpe_ratio: float,
    # Estimation meta (optional but helpful)
    price_start: date | None = None,
    price_end: date | None = None,
    n_prices: int | None = None,
    n_returns: int | None = None,
    annualized: bool = True,
    trading_days: int = 252,
    # Context toggles
    black_litterman: dict[str, Any] | None = None,
    regime: dict[str, Any] | None = None,
    stress_test_available: bool = True,
) -> dict[str, Any]:
    """
    Deterministic, structured explanation payload for `/optimize`.

    Design goals:
    - product-first summary
    - structured fields for UI rendering
    - no LLM calls
    """
    symbols_u = [s.strip().upper() for s in symbols]

    ordered = sorted(
        ((s, float(weights.get(s, 0.0))) for s in symbols_u),
        key=lambda kv: kv[1],
        reverse=True,
    )
    nonzero = [(s, w) for s, w in ordered if abs(w) > 1e-8]
    top = nonzero[:5]

    top_1 = top[0] if top else None
    top_2 = top[1] if len(top) > 1 else None

    summary_parts: list[str] = []
    if target == "max_sharpe":
        summary_parts.append("Max Sharpe allocation")
    elif target == "min_variance":
        summary_parts.append("Minimum-variance allocation")
    else:
        summary_parts.append(f"Allocation target={target}")

    if top_1 and top_2:
        summary_parts.append(f"tilts to {top_1[0]} ({_fmt_weight(top_1[1])}) and {top_2[0]} ({_fmt_weight(top_2[1])}).")
    elif top_1:
        summary_parts.append(f"tilts to {top_1[0]} ({_fmt_weight(top_1[1])}).")

    metrics_sentence = (
        f"Expected return {_pct(expected_return, decimals=1)}, volatility {_pct(volatility, decimals=1)}, "
        f"Sharpe {sharpe_ratio:.2f} (rf={_pct(risk_free_rate, decimals=1)})."
    )
    summary = " ".join(summary_parts + [metrics_sentence])

    # Risk notes
    risk_notes: list[str] = []
    if nonzero:
        top2_conc = float(sum(w for _, w in nonzero[:2]))
        if top2_conc >= 0.90:
            risk_notes.append(f"Concentration: top-2 holdings are {_pct(top2_conc, decimals=0)} of the portfolio.")
        if len(nonzero) <= 2:
            risk_notes.append("Diversification is limited (few non-zero allocations).")

    if max_weight is not None:
        risk_notes.append(f"Max weight cap enabled: max_weight={_pct(float(max_weight), decimals=0)}.")
    if allow_short:
        risk_notes.append("Short selling enabled: weights may be negative and leverage may be present.")
    else:
        risk_notes.append("Long-only: weights constrained to be non-negative and sum to 1.")

    if not (sharpe_ratio == sharpe_ratio):  # NaN check
        risk_notes.append("Sharpe ratio is undefined (zero volatility); check inputs and constraints.")
    elif sharpe_ratio < 0:
        risk_notes.append("Sharpe ratio is negative for this configuration; consider adjusting the universe, constraints, or risk-free rate.")

    # Context blocks
    estimation: dict[str, Any] = {
        "data_source": "stooq_ascii_local",
        "frequency": "daily",
        "annualized": bool(annualized),
        "trading_days": int(trading_days),
    }
    if price_start:
        estimation["price_start"] = price_start.isoformat()
    if price_end:
        estimation["price_end"] = price_end.isoformat()
    if n_prices is not None:
        estimation["n_prices"] = int(n_prices)
    if n_returns is not None:
        estimation["n_returns"] = int(n_returns)

    stress_test: dict[str, Any] = {
        "available": bool(stress_test_available),
        "endpoint": "/stress_test" if stress_test_available else None,
        "note": "Run stress scenarios to see drawdown and worst-case loss estimates."
        if stress_test_available
        else "Stress testing not available.",
    }

    explanation: dict[str, Any] = {
        "version": 1,
        "summary": summary,
        "allocation_highlights": [{"symbol": s, "weight": float(w)} for s, w in top],
        "constraints": {
            "target": target,
            "allow_short": bool(allow_short),
            "max_weight": float(max_weight) if max_weight is not None else None,
            "risk_free_rate": float(risk_free_rate),
        },
        "metrics": {
            "expected_return": float(expected_return),
            "volatility": float(volatility),
            "sharpe_ratio": float(sharpe_ratio),
        },
        "estimation": estimation,
        "risk_notes": risk_notes,
        "black_litterman": black_litterman,
        "regime": regime,
        "stress_test": stress_test,
        "disclaimer": "Research tool. Not investment advice. Historical data does not guarantee future results.",
    }

    return explanation

