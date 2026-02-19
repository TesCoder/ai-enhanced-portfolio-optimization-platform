"""
market_data/__init__.py
Makes the package nicer to import by re-exporting the main functions/types, so you can do:
from market_data import estimate_mu_sigma
Instead of importing from the deeper module paths.
"""

from .stooq import (
    DEFAULT_STOOQ_ETF_DIR,
    read_stooq_ascii_ohlcv,
    stooq_symbol_to_filename,
)
from .estimation import (
    ReturnEstimates,
    compute_returns,
    estimate_mu_sigma,
    load_close_prices,
)

__all__ = [
    "DEFAULT_STOOQ_ETF_DIR",
    "ReturnEstimates",
    "compute_returns",
    "estimate_mu_sigma",
    "load_close_prices",
    "read_stooq_ascii_ohlcv",
    "stooq_symbol_to_filename",
]

