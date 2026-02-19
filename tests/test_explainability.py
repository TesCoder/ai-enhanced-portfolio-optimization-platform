from __future__ import annotations

from pathlib import Path

from models.black_litterman import BlackLittermanView
from models.optimize import optimize_portfolio


def test_optimize_returns_structured_explanation() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    out = optimize_portfolio(
        ["VTI", "AGG", "GLD"],
        target="max_sharpe",
        allow_short=False,
        risk_free_rate=0.0,
        annualize=False,
        min_observations=10,
        data_base_dir=base_dir,
    )

    assert "explanation" in out
    exp = out["explanation"]
    assert isinstance(exp, dict)
    assert exp.get("version") == 1
    assert isinstance(exp.get("summary"), str) and len(exp["summary"]) > 10
    assert isinstance(exp.get("risk_notes"), list)
    assert isinstance(exp.get("allocation_highlights"), list)
    assert "disclaimer" in exp


def test_explanation_includes_black_litterman_context_when_enabled() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    out = optimize_portfolio(
        ["VTI", "AGG", "GLD"],
        target="max_sharpe",
        allow_short=False,
        risk_free_rate=0.0,
        use_black_litterman=True,
        black_litterman_tau=0.05,
        black_litterman_views=[BlackLittermanView(symbol="GLD", excess_return=0.01, confidence=0.7)],
        annualize=False,
        min_observations=10,
        data_base_dir=base_dir,
    )
    exp = out["explanation"]
    assert exp.get("black_litterman") is not None
    assert exp["black_litterman"]["enabled"] is True


def test_explanation_includes_regime_context_when_enabled() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    out = optimize_portfolio(
        ["VTI", "AGG", "GLD"],
        target="max_sharpe",
        allow_short=False,
        risk_free_rate=0.0,
        use_regime=True,
        regime_benchmark_symbol="VTI",
        regime_lookback_days=10,
        regime_bull_threshold=0.01,
        regime_bear_threshold=-0.01,
        annualize=False,
        min_observations=10,
        data_base_dir=base_dir,
    )
    exp = out["explanation"]
    assert exp.get("regime") is not None
    assert exp["regime"]["enabled"] is True

