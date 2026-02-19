from __future__ import annotations

from pathlib import Path

from models.stress_test import StressScenario, run_stress_test


def test_run_stress_test_smoke_fixture_data() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    symbols = ["VTI", "AGG", "GLD"]
    weights = {"VTI": 0.6, "AGG": 0.3, "GLD": 0.1}

    scenarios = [
        StressScenario(name="custom_shock", shocks={"VTI": -0.2, "AGG": -0.05, "GLD": 0.1}),
        StressScenario(name="rate_spike", shock_bps=100),
    ]

    out = run_stress_test(
        symbols,
        weights=weights,
        scenarios=scenarios,
        base_dir=base_dir,
        annualize=False,
        min_observations=10,
    )

    assert out["symbols"] == symbols
    assert abs(sum(out["weights"].values()) - 1.0) < 1e-8
    assert len(out["scenarios"]) == 2
    assert out["worst_case_loss"] >= 0.0

    # custom_shock should produce a negative portfolio return here.
    s0 = out["scenarios"][0]
    assert s0["name"] == "custom_shock"
    assert s0["portfolio_return"] < 0
    assert s0["portfolio_drawdown"] == -s0["portfolio_return"]

