# Robust Portfolio Optimization (overview)

Robust optimization is an extension of classical mean–variance portfolio construction that explicitly accounts for **estimation error** in inputs like expected returns ($\mu$) and covariances ($\Sigma$).

> [!TIP]
> **TL;DR:** Optimize for portfolios that stay reasonable when your inputs are *slightly wrong*, not just when they’re exactly right.

## Table of contents
- [Why it’s needed](#why-its-needed)
- [Core idea: uncertainty sets](#core-idea-uncertainty-sets)
- [What changes in the portfolio](#what-changes-in-the-portfolio)
- [Simple example](#simple-example)
- [Common implementation patterns](#common-implementation-patterns)
- [How it relates to Black-Litterman](#how-it-relates-to-black-litterman)
- [How this repo plans to use it](#how-this-repo-plans-to-use-it)
- [Related docs](#related-docs)

## Why it’s needed
Mean–variance optimization requires estimates of:
- expected returns ($\mu$)
- covariance matrix ($\Sigma$)

In real data, $\mu$ is especially noisy. Small changes in inputs can produce large swings in “optimal” weights (often extreme concentration), which makes naive Markowitz portfolios unstable out-of-sample.

## Core idea: uncertainty sets
Instead of treating inputs as exact, robust optimization assumes they lie within plausible ranges (“uncertainty sets”). A simple return-uncertainty example:

$$
\mu_i \in [\hat{\mu}_i - \delta_i,\; \hat{\mu}_i + \delta_i]
$$

Robust formulations vary, but the common theme is choosing weights $w$ to perform well under unfavorable (but realistic) parameter deviations.

> [!NOTE]
> “Robust optimization” is an umbrella term: different choices of uncertainty sets and objectives lead to different robust problems.

## What changes in the portfolio
Compared to standard Markowitz solutions, robust portfolios typically:
- **diversify more**
- **avoid extreme allocations**
- are **less sensitive** to small changes in $\mu$ / $\Sigma$
- perform more consistently **out-of-sample** (at the cost of some in-sample optimality)

## Simple example
If Asset A is estimated at 10.0% expected return and Asset B at 9.8%, a naive optimizer might heavily favor A. If those estimates have ±1% error, the difference may not be meaningful—robust methods often reduce over-commitment to such small (uncertain) edges.

## Common implementation patterns
- **Uncertainty sets**: explicit bounds (box) or ellipsoids around $\mu$ and/or $\Sigma$
- **Regularization / penalties**: discourage concentration or turnover (e.g., $\lVert w \rVert_2$, $\lVert w \rVert_1$, group penalties)
- **Shrinkage estimators**: stabilize $\Sigma$ (and sometimes $\mu$) before optimization

## How it relates to Black-Litterman
Both robust optimization and Black–Litterman aim to reduce sensitivity to noisy estimates:
- **Black–Litterman**: Bayesian blending of a prior (equilibrium) with views + confidence.
- **Robust optimization**: worst-case (or distributionally robust) hedging against parameter uncertainty.

## How this repo plans to use it
Robust optimization is **not implemented yet** in the API. The intended knobs are sketched in `configs/baseline.yaml`, and will likely be exposed as an optional mode for `POST /optimize`.

## Related docs
- [Markowitz mean–variance optimization](about-markowitz-mean-variance-optimizer.md)
- [Black–Litterman (planned)](about-black-litterman.md)

