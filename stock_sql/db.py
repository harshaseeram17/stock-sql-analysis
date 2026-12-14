"""DuckDB connection and schema helpers."""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
QUERIES_DIR = ROOT / "queries"
DEFAULT_DB = ROOT / "data" / "stocks.duckdb"


def db_path() -> Path:
    """Database location; override with the STOCK_DB environment variable."""
    return Path(os.environ.get("STOCK_DB", DEFAULT_DB))


def connect(path: str | Path | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    path = Path(path) if path else db_path()
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)


def run(con: duckdb.DuckDBPyConnection, sql: str, params=None) -> None:
    """Execute a statement and drain its result (DuckDB 2.x requires this before the next statement)."""
    con.execute(sql, params or []).fetchall()


def init_db(con: duckdb.DuckDBPyConnection) -> None:
    """Create tables (if missing) and (re)create analytical views."""
    con.execute((SQL_DIR / "schema.sql").read_text())
    con.execute((SQL_DIR / "views.sql").read_text())


def upsert_tickers(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> int:
    cols = ["ticker", "name", "sector", "asset_type"]
    df = df.reindex(columns=cols)
    con.register("_tickers_in", df)
    run(
        con,
        "INSERT OR REPLACE INTO tickers (ticker, name, sector, asset_type) "
        "SELECT ticker, name, sector, asset_type FROM _tickers_in"
    )
    con.unregister("_tickers_in")
    return len(df)


PRICE_COLS = ["ticker", "date", "open", "high", "low", "close", "adj_close", "volume"]


def upsert_prices(con: duckdb.DuckDBPyConnection, df: pd.DataFrame, source: str = "yfinance") -> int:
    """Insert or replace rows keyed on (ticker, date)."""
    if df.empty:
        return 0
    df = df[PRICE_COLS].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["source"] = source
    con.register("_prices_in", df)
    run(
        con,
        "INSERT OR REPLACE INTO daily_prices "
        "(ticker, date, open, high, low, close, adj_close, volume, source) "
        "SELECT ticker, date, open, high, low, close, adj_close, CAST(volume AS BIGINT), source "
        "FROM _prices_in"
    )
    con.unregister("_prices_in")
    return len(df)


def list_queries() -> list[Path]:
    return sorted(QUERIES_DIR.glob("*.sql"))


def find_query(name: str) -> Path:
    """Find a query by file name, stem, or number prefix (e.g. '02' or 'risk_return_summary')."""
    for q in list_queries():
        if name in (q.name, q.stem) or q.stem.startswith(name + "_") or q.stem.split("_", 1)[-1] == name:
            return q
    raise FileNotFoundError(f"No query matching {name!r} in {QUERIES_DIR}")


def run_query(con: duckdb.DuckDBPyConnection, name: str) -> pd.DataFrame:
    return con.execute(find_query(name).read_text()).df()
