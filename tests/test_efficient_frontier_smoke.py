from __future__ import annotations

from pathlib import Path

import numpy as np

from market_data.estimation import estimate_mu_sigma
from models.markowitz import compute_efficient_frontier


def test_efficient_frontier_smoke_fixture_data() -> None:
    base_dir = Path(__file__).resolve().parent / "fixtures" / "stooq"
    symbols = ["VTI", "AGG", "GLD"]

    est = estimate_mu_sigma(
        symbols,
        base_dir=base_dir,
        annualize=False,
        min_observations=10,
    )

    mu = est.mu.reindex(symbols).to_numpy(dtype=float)
    sigma = est.sigma.reindex(index=symbols, columns=symbols).to_numpy(dtype=float)

    points = compute_efficient_frontier(
        mu,
        sigma,
        n_points=8,
        risk_free_rate=0.0,
        allow_short=False,
    )

    assert len(points) == 8

    ers = [p.expected_return for p in points]
    vols = [p.volatility for p in points]

    # Efficient frontier outputs should be ordered and valid.
    for p in points:
        w = np.asarray(p.weights, dtype=float).reshape(-1)
        assert w.shape == (len(symbols),)
        assert abs(float(w.sum()) - 1.0) < 1e-4
        # Solvers can return tiny constraint violations; keep this tolerance tight but realistic.
        assert float(w.min()) >= -1e-5
        assert float(w.max()) <= 1.0 + 1e-5
        assert np.isfinite(p.expected_return)
        assert np.isfinite(p.volatility)
        assert p.volatility >= -1e-12

    # Expected return and volatility should be non-decreasing along the sweep.
    for i in range(len(points) - 1):
        assert ers[i + 1] >= ers[i] - 1e-8
        assert vols[i + 1] >= vols[i] - 1e-8

