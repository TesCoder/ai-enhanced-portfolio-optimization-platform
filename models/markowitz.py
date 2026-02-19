from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import cvxpy as cp
import numpy as np


Target = Literal["max_sharpe", "min_variance"]


@dataclass(frozen=True)
class OptimizationResult:
    weights: np.ndarray  # shape (n,)
    expected_return: float
    volatility: float
    sharpe_ratio: float


def _ensure_psd(sigma: np.ndarray, *, eps: float = 1e-10) -> np.ndarray:
    sigma = np.asarray(sigma, dtype=float)
    sigma = 0.5 * (sigma + sigma.T)
    min_eig = float(np.min(np.linalg.eigvalsh(sigma)))
    if min_eig < eps:
        sigma = sigma + (eps - min_eig) * np.eye(sigma.shape[0])
    return sigma


def _solve_qp(problem: cp.Problem) -> None:
    try:
        problem.solve(solver=cp.OSQP, verbose=False)
    except cp.error.SolverError:
        problem.solve(solver=cp.SCS, verbose=False)


def portfolio_metrics(
    mu: np.ndarray,
    sigma: np.ndarray,
    w: np.ndarray,
    *,
    risk_free_rate: float = 0.0,
) -> tuple[float, float, float]:
    mu = np.asarray(mu, dtype=float).reshape(-1)
    sigma = np.asarray(sigma, dtype=float)
    w = np.asarray(w, dtype=float).reshape(-1)

    expected_return = float(mu @ w)
    var = float(w.T @ sigma @ w)
    volatility = float(np.sqrt(max(var, 0.0)))
    sharpe = float((expected_return - risk_free_rate) / volatility) if volatility > 0 else float("nan")
    return expected_return, volatility, sharpe


def _build_constraints(
    w: cp.Variable,
    *,
    allow_short: bool,
    max_weight: float | None,
    max_abs_weight_when_short: float = 1.0,
) -> list[cp.Constraint]:
    constraints: list[cp.Constraint] = [cp.sum(w) == 1]

    if allow_short:
        if max_weight is not None:
            constraints.append(w <= max_weight)
            constraints.append(w >= -max_weight)
        else:
            constraints.append(w <= max_abs_weight_when_short)
            constraints.append(w >= -max_abs_weight_when_short)
    else:
        constraints.append(w >= 0)
        if max_weight is not None:
            constraints.append(w <= max_weight)

    return constraints


def solve_min_variance(
    sigma: np.ndarray,
    *,
    allow_short: bool = False,
    max_weight: float | None = None,
) -> np.ndarray:
    sigma = _ensure_psd(sigma)
    n = sigma.shape[0]
    w = cp.Variable(n)
    objective = cp.Minimize(cp.quad_form(w, sigma))
    constraints = _build_constraints(w, allow_short=allow_short, max_weight=max_weight)
    problem = cp.Problem(objective, constraints)
    _solve_qp(problem)

    if w.value is None:
        raise ValueError("Optimization failed: no solution returned by solver")

    weights = np.asarray(w.value, dtype=float).reshape(-1)
    return weights


def solve_min_variance_for_target_return(
    mu: np.ndarray,
    sigma: np.ndarray,
    *,
    target_return: float,
    allow_short: bool = False,
    max_weight: float | None = None,
) -> np.ndarray:
    mu = np.asarray(mu, dtype=float).reshape(-1)
    sigma = _ensure_psd(sigma)
    n = sigma.shape[0]

    w = cp.Variable(n)
    objective = cp.Minimize(cp.quad_form(w, sigma))
    constraints = _build_constraints(w, allow_short=allow_short, max_weight=max_weight)
    constraints.append(mu @ w >= target_return)
    problem = cp.Problem(objective, constraints)
    _solve_qp(problem)

    if w.value is None:
        raise ValueError("Optimization failed: no solution returned by solver")

    weights = np.asarray(w.value, dtype=float).reshape(-1)
    return weights


def solve_max_return(
    mu: np.ndarray,
    *,
    allow_short: bool = False,
    max_weight: float | None = None,
) -> np.ndarray:
    """
    Maximize expected return subject to the same weight constraints used elsewhere.

    This is useful for determining the upper bound of target returns when building
    an efficient frontier or scanning for max Sharpe.
    """
    mu = np.asarray(mu, dtype=float).reshape(-1)
    n = mu.shape[0]

    w = cp.Variable(n)
    objective = cp.Maximize(mu @ w)
    constraints = _build_constraints(w, allow_short=allow_short, max_weight=max_weight)
    problem = cp.Problem(objective, constraints)
    _solve_qp(problem)

    if w.value is None:
        raise ValueError("Optimization failed: no solution returned by solver")

    weights = np.asarray(w.value, dtype=float).reshape(-1)
    return weights


def _max_return_long_only(mu: np.ndarray, *, max_weight: float | None) -> float:
    mu = np.asarray(mu, dtype=float).reshape(-1)
    if max_weight is None or max_weight >= 1.0:
        return float(np.max(mu))

    if max_weight <= 0:
        raise ValueError("max_weight must be > 0")

    # Greedy: allocate cap to highest mu assets until sum(weights)=1.
    remaining = 1.0
    max_ret = 0.0
    for r in sorted(mu, reverse=True):
        w = min(max_weight, remaining)
        max_ret += w * float(r)
        remaining -= w
        if remaining <= 1e-12:
            break
    if remaining > 1e-8:
        raise ValueError(f"max_weight={max_weight} makes the problem infeasible (cannot sum to 1)")
    return float(max_ret)


def optimize_markowitz(
    mu: np.ndarray,
    sigma: np.ndarray,
    *,
    target: Target = "max_sharpe",
    risk_free_rate: float = 0.0,
    allow_short: bool = False,
    max_weight: float | None = None,
    n_sharpe_grid: int = 25,
) -> OptimizationResult:
    mu = np.asarray(mu, dtype=float).reshape(-1)
    sigma = np.asarray(sigma, dtype=float)

    if mu.ndim != 1:
        raise ValueError("mu must be a 1D array")
    if sigma.shape != (mu.shape[0], mu.shape[0]):
        raise ValueError("sigma must be a square matrix matching mu length")

    if target == "min_variance":
        w = solve_min_variance(sigma, allow_short=allow_short, max_weight=max_weight)
        er, vol, sr = portfolio_metrics(mu, _ensure_psd(sigma), w, risk_free_rate=risk_free_rate)
        return OptimizationResult(weights=w, expected_return=er, volatility=vol, sharpe_ratio=sr)

    if target != "max_sharpe":
        raise ValueError(f"Unknown target: {target}")

    # Long-only max Sharpe via efficient-frontier scan (stable and DCP-compliant).
    w_mv = solve_min_variance(sigma, allow_short=allow_short, max_weight=max_weight)
    sigma_psd = _ensure_psd(sigma)
    r_mv, _, _ = portfolio_metrics(mu, sigma_psd, w_mv, risk_free_rate=risk_free_rate)

    w_max = solve_max_return(mu, allow_short=allow_short, max_weight=max_weight)
    r_max = float(mu @ w_max)

    if not np.isfinite(r_mv) or not np.isfinite(r_max):
        raise ValueError("Non-finite return bounds; cannot optimize")

    if r_max <= r_mv + 1e-12 or n_sharpe_grid <= 1:
        er, vol, sr = portfolio_metrics(mu, sigma_psd, w_mv, risk_free_rate=risk_free_rate)
        return OptimizationResult(weights=w_mv, expected_return=er, volatility=vol, sharpe_ratio=sr)

    best = None
    for r_tgt in np.linspace(r_mv, r_max, int(n_sharpe_grid)):
        try:
            w = solve_min_variance_for_target_return(
                mu,
                sigma_psd,
                target_return=float(r_tgt),
                allow_short=allow_short,
                max_weight=max_weight,
            )
        except Exception:
            continue

        er, vol, sr = portfolio_metrics(mu, sigma_psd, w, risk_free_rate=risk_free_rate)
        if not np.isfinite(sr):
            continue

        if best is None or sr > best.sharpe_ratio:
            best = OptimizationResult(weights=w, expected_return=er, volatility=vol, sharpe_ratio=sr)

    if best is None:
        er, vol, sr = portfolio_metrics(mu, sigma_psd, w_mv, risk_free_rate=risk_free_rate)
        return OptimizationResult(weights=w_mv, expected_return=er, volatility=vol, sharpe_ratio=sr)

    return best


def compute_efficient_frontier(
    mu: np.ndarray,
    sigma: np.ndarray,
    *,
    n_points: int = 25,
    risk_free_rate: float = 0.0,
    allow_short: bool = False,
    max_weight: float | None = None,
) -> list[OptimizationResult]:
    """
    Compute an efficient frontier by sweeping target returns and solving a
    minimum-variance problem at each target.

    Returns a list of `OptimizationResult` with weights + metrics for each point.
    """
    mu = np.asarray(mu, dtype=float).reshape(-1)
    sigma = np.asarray(sigma, dtype=float)

    if n_points <= 0:
        raise ValueError("n_points must be > 0")
    if sigma.shape != (mu.shape[0], mu.shape[0]):
        raise ValueError("sigma must be a square matrix matching mu length")

    sigma_psd = _ensure_psd(sigma)

    w_gmv = solve_min_variance(sigma_psd, allow_short=allow_short, max_weight=max_weight)
    r_min, vol_min, sr_min = portfolio_metrics(mu, sigma_psd, w_gmv, risk_free_rate=risk_free_rate)
    gmv = OptimizationResult(weights=w_gmv, expected_return=r_min, volatility=vol_min, sharpe_ratio=sr_min)

    if n_points == 1:
        return [gmv]

    w_max = solve_max_return(mu, allow_short=allow_short, max_weight=max_weight)
    r_max = float(mu @ w_max)

    if not np.isfinite(r_min) or not np.isfinite(r_max):
        raise ValueError("Non-finite return bounds; cannot compute frontier")

    if r_max <= r_min + 1e-12:
        return [gmv for _ in range(int(n_points))]

    points: list[OptimizationResult] = []
    last_good: OptimizationResult | None = None

    for r_tgt in np.linspace(r_min, r_max, int(n_points)):
        try:
            w = solve_min_variance_for_target_return(
                mu,
                sigma_psd,
                target_return=float(r_tgt),
                allow_short=allow_short,
                max_weight=max_weight,
            )
            er, vol, sr = portfolio_metrics(mu, sigma_psd, w, risk_free_rate=risk_free_rate)
            res = OptimizationResult(weights=w, expected_return=er, volatility=vol, sharpe_ratio=sr)
            last_good = res
            points.append(res)
        except Exception:
            if last_good is None:
                points.append(gmv)
            else:
                points.append(last_good)

    return points

