"""Command line entry point: python -m stock_sql <command>."""
from __future__ import annotations

import argparse
import logging
import sys

import pandas as pd

from . import db, loader, sample

DEFAULT_TICKERS = db.ROOT / "config" / "tickers.csv"


def cmd_init(args):
    with db.connect(args.db) as con:
        db.init_db(con)
    print(f"Initialized {args.db or db.db_path()}")


def cmd_load(args):
    tickers = loader.load_ticker_list(args.tickers)
    if args.only:
        wanted = {t.upper() for t in args.only}
        tickers = tickers[tickers["ticker"].isin(wanted)]
    with db.connect(args.db) as con:
        db.init_db(con)
        results = loader.load(con, tickers, start=args.start, end=args.end, full_refresh=args.full_refresh)
    failed = [t for t, n in results.items() if n < 0]
    print(f"Loaded {sum(n for n in results.values() if n > 0)} rows for {len(results)} tickers.")
    if failed:
        print("Failed: " + ", ".join(failed), file=sys.stderr)
        return 1


def cmd_sample(args):
    tickers = loader.load_ticker_list(args.tickers)
    prices = sample.synthetic_prices(list(tickers["ticker"]))
    with db.connect(args.db) as con:
        db.init_db(con)
        db.upsert_tickers(con, tickers)
        n = db.upsert_prices(con, prices, source="synthetic")
    print(f"Wrote {n} synthetic rows (NOT real market data) for {len(tickers)} tickers.")


def cmd_queries(args):
    for q in db.list_queries():
        first = q.read_text().splitlines()[0].lstrip("- ")
        print(f"{q.stem:32s} {first}")


def cmd_query(args):
    with db.connect(args.db, read_only=True) as con:
        df = db.run_query(con, args.name)
    if args.csv:
        df.to_csv(args.csv, index=False)
        print(f"Wrote {len(df)} rows to {args.csv}")
    else:
        with pd.option_context("display.max_rows", args.limit, "display.width", 200, "display.max_columns", 50):
            print(df.head(args.limit).to_string(index=False))


def main(argv=None):
    p = argparse.ArgumentParser(prog="stock_sql", description="Stock market analysis with SQL (DuckDB).")
    p.add_argument("--db", help="DuckDB file (default: data/stocks.duckdb or $STOCK_DB)")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create tables and views").set_defaults(func=cmd_init)

    pl = sub.add_parser("load", help="download prices from Yahoo Finance")
    pl.add_argument("--tickers", default=DEFAULT_TICKERS, help="CSV with ticker,name,sector,asset_type")
    pl.add_argument("--only", nargs="+", help="load just these tickers")
    pl.add_argument("--start", default=loader.DEFAULT_START)
    pl.add_argument("--end")
    pl.add_argument("--full-refresh", action="store_true", help="reload from --start instead of resuming")
    pl.set_defaults(func=cmd_load)

    ps = sub.add_parser("sample", help="load synthetic data for offline testing")
    ps.add_argument("--tickers", default=DEFAULT_TICKERS)
    ps.set_defaults(func=cmd_sample)

    sub.add_parser("queries", help="list available SQL analyses").set_defaults(func=cmd_queries)

    pq = sub.add_parser("query", help="run a query from queries/ (by number or name)")
    pq.add_argument("name")
    pq.add_argument("--limit", type=int, default=50)
    pq.add_argument("--csv", help="write results to this CSV file")
    pq.set_defaults(func=cmd_query)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
