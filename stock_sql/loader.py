"""Load daily OHLCV prices from Yahoo Finance (via yfinance) into DuckDB."""
from __future__ import annotations

import datetime as dt
import logging
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

from . import db

log = logging.getLogger(__name__)

DEFAULT_START = "2015-01-01"
MARKET_TZ = ZoneInfo("America/New_York")


def market_today() -> dt.date:
    """Today's date on US exchanges. Using the machine's date (e.g. UTC) would ask Yahoo for
    a day that hasn't started in New York yet and log 'start date after end date' errors."""
    return dt.datetime.now(MARKET_TZ).date()


def load_ticker_list(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ticker"] = df["ticker"].str.strip().str.upper()
    if "asset_type" not in df:
        df["asset_type"] = "stock"
    return df


def fetch_prices(ticker: str, start: str | dt.date, end: str | dt.date | None = None) -> pd.DataFrame:
    """Download daily prices for one ticker. Returns columns matching db.PRICE_COLS."""
    import yfinance as yf  # imported lazily so the rest of the package works offline

    if end is None:
        end = (market_today() + dt.timedelta(days=1)).isoformat()  # yfinance's end is exclusive
    hist = yf.Ticker(ticker).history(start=start, end=end, interval="1d", auto_adjust=False, actions=False)
    if hist.empty:
        return pd.DataFrame(columns=db.PRICE_COLS)
    hist = hist.reset_index()
    out = pd.DataFrame(
        {
            "ticker": ticker,
            # Yahoo returns exchange-local timestamps; keep the calendar date only.
            "date": pd.to_datetime(hist["Date"]).dt.tz_localize(None).dt.date,
            "open": hist["Open"],
            "high": hist["High"],
            "low": hist["Low"],
            "close": hist["Close"],
            "adj_close": hist["Adj Close"],
            "volume": hist["Volume"].fillna(0).astype("int64"),
        }
    )
    return out.dropna(subset=["adj_close"])


def next_start(con: duckdb.DuckDBPyConnection, ticker: str, default: str) -> str:
    """Resume after the last stored date so repeated runs are incremental."""
    last = con.execute("SELECT MAX(date) FROM daily_prices WHERE ticker = ?", [ticker]).fetchall()[0][0]
    if last is None:
        return default
    return (last + dt.timedelta(days=1)).isoformat()


def load(
    con: duckdb.DuckDBPyConnection,
    tickers: pd.DataFrame,
    start: str = DEFAULT_START,
    end: str | None = None,
    full_refresh: bool = False,
    fetch=fetch_prices,
) -> dict[str, int]:
    """Load prices for every ticker. Returns rows loaded per ticker."""
    db.upsert_tickers(con, tickers)
    results: dict[str, int] = {}
    today = market_today().isoformat()
    for ticker in tickers["ticker"]:
        s = start if full_refresh else next_start(con, ticker, start)
        if s > (end or today):
            log.info("%s is up to date", ticker)
            results[ticker] = 0
            continue
        try:
            df = fetch(ticker, s, end)
            n = db.upsert_prices(con, df)
            db.run(
                con,
                "INSERT INTO load_log (ticker, start_date, end_date, rows_loaded, status) VALUES (?, ?, ?, ?, 'ok')",
                [ticker, s, end or today, n],
            )
            log.info("%s: %d rows from %s", ticker, n, s)
            results[ticker] = n
        except Exception as exc:  # keep going if one ticker fails
            log.warning("%s failed: %s", ticker, exc)
            db.run(
                con,
                "INSERT INTO load_log (ticker, start_date, end_date, rows_loaded, status, message) "
                "VALUES (?, ?, ?, 0, 'error', ?)",
                [ticker, s, end or today, str(exc)[:500]],
            )
            results[ticker] = -1
    return results
