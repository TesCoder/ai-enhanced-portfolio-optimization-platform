# Black-Litterman Model

Black–Litterman (BL) is a Bayesian framework that stabilizes mean–variance optimization by combining:
- a market-implied “prior” return vector ($\pi$), and
- investor views ($P, Q$) with confidence ($\Omega$),

to produce posterior expected returns ($\mu_{BL}$) that are typically more stable than raw sample estimates.

This repo implements the **Black-Litterman posterior mean** (views + confidence) and can apply it to both:
- `POST /optimize`
- `POST /efficient_frontier`

## Table of contents
- [Why BL exists](#why-bl-exists)
- [High-level ingredients](#high-level-ingredients)
- [Posterior mean (canonical form)](#posterior-mean-canonical-form)
- [How this repo will expose it](#how-this-repo-will-expose-it)
- [Related docs](#related-docs)

## Why BL exists
Mean–variance optimization is very sensitive to expected returns ($\mu$). BL reduces that sensitivity by “shrinking” expected returns toward a prior unless you have strong, explicit views.

## High-level ingredients
A common BL setup uses:
- $\Sigma$: covariance matrix of returns
- $\pi$: prior (equilibrium) returns, often derived from market-cap weights
- $\tau$: scalar that scales prior uncertainty
- $P$: “pick” matrix mapping views to assets
- $Q$: view returns
- $\Omega$: view uncertainty (smaller = more confidence)

## Posterior mean (canonical form)
One widely used closed form for the BL posterior mean is:

$$
\mu_{BL} = \left[(\tau \Sigma)^{-1} + P^\top \Omega^{-1} P\right]^{-1}\left[(\tau \Sigma)^{-1}\pi + P^\top \Omega^{-1} Q\right]
$$

(Variants differ in how $\pi$ is formed, how $\Omega$ is chosen, and whether a posterior covariance is also computed.)

## How this repo will expose it
- **Config spec**: `configs/baseline.yaml` sketches “views” and “confidence” fields (full YAML wiring is still a roadmap item).
- **API**: pass a `black_litterman` object with `enabled`, `tau`, and `views`.
- **Implementation**: `models/black_litterman.py` (posterior mean) applied in `models/optimize.py`.

### API example (absolute view)

```json
{
  "symbols": ["VTI", "AGG", "GLD", "EFA", "VNQ", "BIL"],
  "target": "max_sharpe",
  "allow_short": false,
  "risk_free_rate": 0.02,
  "black_litterman": {
    "enabled": true,
    "tau": 0.05,
    "views": [
      { "symbol": "GLD", "expected_return": 0.15, "confidence": 0.7 }
    ]
  }
}
```

### API example (excess-return view)

`excess_return` is interpreted as: `view_expected_return = pi + excess_return`.

```json
{
  "symbols": ["VTI", "AGG", "GLD", "EFA", "VNQ", "BIL"],
  "target": "max_sharpe",
  "allow_short": false,
  "risk_free_rate": 0.02,
  "black_litterman": {
    "enabled": true,
    "tau": 0.05,
    "views": [
      { "symbol": "GLD", "excess_return": 0.03, "confidence": 0.8 }
    ]
  }
}
```

### Notes (MVP choice)
- In this repo, the prior `pi` is taken as the baseline expected return estimate (historical mean/EMA) rather than market-cap implied equilibrium returns.
- This BL implementation adjusts the mean return vector; the covariance matrix used for optimization remains the estimated `Sigma`.

## Related docs
- [Markowitz mean-variance optimization](about-markowitz-mean-variance-optimizer.md)
- [Robust optimization](about-robust-optimization.md)

