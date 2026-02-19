from __future__ import annotations

import numpy as np
import pytest

from models.black_litterman import BlackLittermanView, black_litterman_posterior_mean


def test_black_litterman_moves_toward_high_confidence_view() -> None:
    symbols = ["AAA", "BBB"]
    pi = np.array([0.10, 0.05])
    sigma = np.array([[0.04, 0.0], [0.0, 0.01]])

    views = [BlackLittermanView(symbol="AAA", expected_return=0.20, confidence=0.8)]
    mu_bl = black_litterman_posterior_mean(pi=pi, sigma=sigma, symbols=symbols, views=views, tau=0.05)

    assert mu_bl.shape == (2,)
    assert mu_bl[0] > pi[0]
    assert abs(mu_bl[1] - pi[1]) < 1e-6


def test_black_litterman_low_confidence_has_smaller_shift() -> None:
    symbols = ["AAA", "BBB"]
    pi = np.array([0.10, 0.05])
    sigma = np.array([[0.04, 0.0], [0.0, 0.01]])

    view_high = [BlackLittermanView(symbol="AAA", expected_return=0.20, confidence=0.9)]
    view_low = [BlackLittermanView(symbol="AAA", expected_return=0.20, confidence=0.2)]

    mu_high = black_litterman_posterior_mean(pi=pi, sigma=sigma, symbols=symbols, views=view_high, tau=0.05)
    mu_low = black_litterman_posterior_mean(pi=pi, sigma=sigma, symbols=symbols, views=view_low, tau=0.05)

    assert (mu_high[0] - pi[0]) > (mu_low[0] - pi[0])


def test_black_litterman_excess_return_view() -> None:
    symbols = ["AAA", "BBB"]
    pi = np.array([0.10, 0.05])
    sigma = np.array([[0.04, 0.0], [0.0, 0.01]])

    views = [BlackLittermanView(symbol="BBB", excess_return=0.02, confidence=0.7)]
    mu_bl = black_litterman_posterior_mean(pi=pi, sigma=sigma, symbols=symbols, views=views, tau=0.05)

    assert mu_bl[1] > pi[1]
    assert abs(mu_bl[0] - pi[0]) < 1e-6


def test_black_litterman_unknown_symbol_errors() -> None:
    symbols = ["AAA", "BBB"]
    pi = np.array([0.10, 0.05])
    sigma = np.array([[0.04, 0.0], [0.0, 0.01]])

    views = [BlackLittermanView(symbol="CCC", expected_return=0.20, confidence=0.8)]
    with pytest.raises(ValueError):
        black_litterman_posterior_mean(pi=pi, sigma=sigma, symbols=symbols, views=views, tau=0.05)

