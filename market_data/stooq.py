"""
market_data/stooq.py
Converts a symbol like "VTI" → filename like vti.us.txt
Knows where your Stooq files live by default (data/data/daily/us/nyse/etfs/)
Reads a Stooq ASCII file into a pandas DataFrame, parses dates, and exposes clean numeric columns (especially close)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


DEFAULT_STOOQ_ETF_DIR = (
    Path(__file__).resolve().parents[1] / "data" / "data" / "daily" / "us" / "nyse" / "etfs"
)

_STOOQ_RENAME = {
    "<TICKER>": "ticker",
    "<PER>": "per",
    "<DATE>": "date",
    "<TIME>": "time",
    "<OPEN>": "open",
    "<HIGH>": "high",
    "<LOW>": "low",
    "<CLOSE>": "close",
    "<VOL>": "volume",
    "<OPENINT>": "openint",
}


def stooq_symbol_to_filename(symbol: str) -> str:
    sym = symbol.strip().lower()
    if not sym:
        raise ValueError("symbol must be non-empty")
    return f"{sym}.us.txt"


def read_stooq_ascii_ohlcv(path: Path) -> pd.DataFrame:
    """
    Read Stooq "ASCII" daily data files (e.g. `vti.us.txt`).

    Expected columns (first header row):
    <TICKER>,<PER>,<DATE>,<TIME>,<OPEN>,<HIGH>,<LOW>,<CLOSE>,<VOL>,<OPENINT>
    """
    df = pd.read_csv(path)
    df = df.rename(columns=_STOOQ_RENAME)

    required = {"date", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Unexpected Stooq file format in {path}. Missing columns: {sorted(missing)}")

    # Daily files use YYYYMMDD integers and time is usually 000000.
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d", errors="coerce")
    df = df.dropna(subset=["date"])
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last")
    df = df.set_index("date")

    for col in ("open", "high", "low", "close", "volume", "openint"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df

