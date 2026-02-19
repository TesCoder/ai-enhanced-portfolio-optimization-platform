# Markowitz Mean-Variance Optimization (MVO)

Mean-variance optimization (MVO) is the classic Modern Portfolio Theory framework (Markowitz, 1952) for choosing portfolio weights that trade off expected return and risk (variance).

> [!TIP]
> **TL;DR:** MVO is all about how assets move *together* (covariance). The fragile part is estimating expected returns, so practical systems often add stabilization (Black–Litterman, robust optimization, shrinkage).

## Table of contents
- [Core idea](#core-idea)
- [The optimization problem](#the-optimization-problem)
- [Efficient frontier](#efficient-frontier)
- [Practical example](#practical-example)
- [Limitations](#limitations)
- [How this repo uses it](#how-this-repo-uses-it)
- [Related docs](#related-docs)

## Core idea
- Investors prefer **higher expected return**.
- Investors prefer **lower risk** (variance / volatility).
- Portfolio risk depends on:
  - each asset’s volatility
  - the weight in each asset
  - how assets are correlated (covariance)

## The optimization problem
Let:
- $w$ be the portfolio weights (one per asset)
- $\mu$ be the vector of expected returns
- $\Sigma$ be the covariance matrix of returns

A common “minimum variance for a target return” formulation is:

$$
\begin{aligned}
\min_w \quad & w^\top \Sigma w \\
\text{s.t.}\quad & w^\top \mu \ge r_{\text{target}} \\
& \mathbf{1}^\top w = 1 \\
& w \ge 0 \quad (\text{long-only, optional})
\end{aligned}
$$

Alternative objectives you’ll often see:
- **Minimum variance** (drop the return constraint)
- **Maximum Sharpe**: maximize $\frac{w^\top \mu - r_f}{\sqrt{w^\top \Sigma w}}$ (often solved by scanning the efficient frontier)

## Efficient frontier
Solve the optimization for many values of $r_{\text{target}}$ and you trace the **efficient frontier**:
- Portfolios below the frontier are **inefficient** (too much risk for the return)
- Portfolios on the frontier are **optimal trade-offs** under the model assumptions

## Practical example (intuition)
Suppose you estimate:

| Asset | Expected return | Volatility |
| --- | ---: | ---: |
| Stocks | 12% | 15% |
| Bonds | 6% | 7% |

With correlation $\rho = 0.2$, the optimizer finds the mix that provides the best risk/return trade-off rather than choosing an arbitrary 50/50 split.

## Limitations
> [!IMPORTANT]
> Mean-variance optimization is highly sensitive to estimated inputs—especially expected returns ($\mu$). Small errors can lead to very different “optimal” weights.

That’s why real-world systems often use:
- **Black–Litterman**
- **Robust optimization**
- **Resampled efficiency / shrinkage**

## How this repo uses it
- **Optimizer code**: `models/markowitz.py`
- **Endpoints**:
  - `POST /optimize` (returns weights + annualized metrics)
  - `POST /efficient_frontier` (frontier points + weights)
- **Planned extensions**: Black–Litterman views/confidence and robustification (see `configs/baseline.yaml` for the spec)

## Related docs
- [Robust optimization](about-robust-optimization.md)
- [Black–Litterman (planned)](about-black-litterman.md)

