"""Synthetic price data for offline demos and tests. Not real market data."""
from __future__ import annotations

import numpy as np
import pandas as pd


def synthetic_prices(tickers: list[str], start: str = "2020-01-01", end: str = "2024-12-31", seed: int = 7) -> pd.DataFrame:
    """Geometric Brownian motion with a shared market factor, on business days."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    n = len(dates)
    market = rng.normal(0.0004, 0.011, n)
    frames = []
    for i, t in enumerate(tickers):
        beta = 0.6 + 0.15 * (i % 6)
        idio = rng.normal(0.0001, 0.012, n)
        rets = beta * market + idio
        close = 50 * (1 + i) * np.exp(np.cumsum(rets))
        open_ = close * np.exp(rng.normal(0, 0.004, n))
        high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, n)))
        low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, n)))
        volume = (rng.lognormal(15, 0.35, n)).astype("int64")
        frames.append(
            pd.DataFrame(
                {
                    "ticker": t,
                    "date": dates.date,
                    "open": open_,
                    "high": high,
                    "low": low,
                    "close": close,
                    "adj_close": close,
                    "volume": volume,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
