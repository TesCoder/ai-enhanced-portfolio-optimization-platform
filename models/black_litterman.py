from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BlackLittermanView:
    """
    A simple absolute view on a single asset.

    Provide either:
    - expected_return: absolute expected return (same units as `pi`)
    - excess_return: expected_return - pi for that symbol

    confidence is in (0, 1], where 1 means "very confident".
    """

    symbol: str
    expected_return: float | None = None
    excess_return: float | None = None
    confidence: float = 0.6


def _ensure_psd(mat: np.ndarray, *, eps: float = 1e-10) -> np.ndarray:
    mat = np.asarray(mat, dtype=float)
    mat = 0.5 * (mat + mat.T)
    min_eig = float(np.min(np.linalg.eigvalsh(mat)))
    if min_eig < eps:
        mat = mat + (eps - min_eig) * np.eye(mat.shape[0])
    return mat


def black_litterman_posterior_mean(
    *,
    pi: np.ndarray,
    sigma: np.ndarray,
    symbols: list[str],
    views: list[BlackLittermanView],
    tau: float = 0.05,
    min_confidence: float = 1e-3,
    omega_floor: float = 1e-12,
) -> np.ndarray:
    """
    Compute Black-Litterman posterior mean using the canonical closed form:

      mu_bl = [(tau Sigma)^-1 + P^T Omega^-1 P]^-1 [(tau Sigma)^-1 pi + P^T Omega^-1 Q]

    Notes for this repo (MVP):
    - We treat `pi` as the prior mean return vector (often equilibrium returns).
    - `sigma` is the asset return covariance matrix (same units as `pi`).
    - Views are absolute (single-asset) views only.
    """
    pi = np.asarray(pi, dtype=float).reshape(-1)
    sigma = np.asarray(sigma, dtype=float)

    n = pi.shape[0]
    if sigma.shape != (n, n):
        raise ValueError("sigma must be a square matrix matching pi length")
    if len(symbols) != n:
        raise ValueError("symbols length must match pi length")
    if not views:
        return pi
    if not (tau > 0):
        raise ValueError("tau must be > 0")

    symbols_u = [s.strip().upper() for s in symbols]
    sym_to_idx = {s: i for i, s in enumerate(symbols_u)}

    # Build P (k x n) and Q (k,)
    k = len(views)
    P = np.zeros((k, n), dtype=float)
    Q = np.zeros((k,), dtype=float)
    confidences = np.zeros((k,), dtype=float)

    for i, v in enumerate(views):
        sym = v.symbol.strip().upper()
        if sym not in sym_to_idx:
            raise ValueError(f"View symbol not in optimization universe: {sym}")
        if v.expected_return is None and v.excess_return is None:
            raise ValueError(f"View for {sym} must set expected_return or excess_return")
        if v.expected_return is not None and v.excess_return is not None:
            raise ValueError(f"View for {sym} must not set both expected_return and excess_return")

        c = float(v.confidence)
        if not np.isfinite(c) or c <= 0 or c > 1:
            raise ValueError(f"confidence for {sym} must be in (0, 1]")
        c = max(c, float(min_confidence))

        j = sym_to_idx[sym]
        P[i, j] = 1.0
        Q[i] = float(v.expected_return) if v.expected_return is not None else float(pi[j] + float(v.excess_return))
        confidences[i] = c

    sigma_psd = _ensure_psd(sigma)
    tau_sigma = tau * sigma_psd
    tau_sigma = _ensure_psd(tau_sigma)

    # Omega: diagonal view uncertainty. We scale the base view variance by (1-c)/c.
    base_view_var = np.diag(P @ tau_sigma @ P.T)
    omega_diag = base_view_var * ((1.0 - confidences) / confidences)
    omega_diag = np.maximum(omega_diag, float(omega_floor))

    Omega_inv = np.diag(1.0 / omega_diag)

    # Use pseudo-inverse for robustness on small problems.
    tau_sigma_inv = np.linalg.pinv(tau_sigma)

    A = tau_sigma_inv + P.T @ Omega_inv @ P
    b = tau_sigma_inv @ pi + P.T @ Omega_inv @ Q

    try:
        mu_bl = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        mu_bl = np.linalg.pinv(A) @ b

    return np.asarray(mu_bl, dtype=float).reshape(-1)

