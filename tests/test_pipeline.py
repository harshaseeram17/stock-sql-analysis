import datetime as dt

import pandas as pd
import pytest

from stock_sql import db, loader, sample

TICKERS = pd.DataFrame(
    {
        "ticker": ["AAA", "BBB", "SPY"],
        "name": ["A Co", "B Co", "Benchmark"],
        "sector": ["Tech", "Energy", "Benchmark"],
        "asset_type": ["stock", "stock", "etf"],
    }
)


@pytest.fixture
def con():
    c = db.connect(":memory:")
    db.init_db(c)
    db.upsert_tickers(c, TICKERS)
    db.upsert_prices(c, sample.synthetic_prices(list(TICKERS.ticker), "2022-01-01", "2023-12-31"), source="synthetic")
    yield c
    c.close()


@pytest.mark.parametrize("query", [q.stem for q in db.list_queries()])
def test_every_query_runs(con, query):
    df = db.run_query(con, query)
    assert isinstance(df, pd.DataFrame)


def test_upsert_is_idempotent(con):
    before = con.execute("SELECT COUNT(*) FROM daily_prices").fetchall()[0][0]
    db.upsert_prices(con, sample.synthetic_prices(["AAA"], "2022-01-01", "2023-12-31"))
    assert con.execute("SELECT COUNT(*) FROM daily_prices").fetchall()[0][0] == before


def test_daily_return_math():
    c = db.connect(":memory:")
    db.init_db(c)
    prices = pd.DataFrame(
        {
            "ticker": "X",
            "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
            "open": 1.0, "high": 1.0, "low": 1.0, "close": [100, 110, 99],
            "adj_close": [100.0, 110.0, 99.0], "volume": 1,
        }
    )
    db.upsert_prices(c, prices)
    rets = c.execute("SELECT daily_return FROM v_daily_returns ORDER BY date").fetchall()
    assert rets[0][0] is None
    assert rets[1][0] == pytest.approx(0.10)
    assert rets[2][0] == pytest.approx(-0.10)
    dd = c.execute("SELECT MIN(drawdown) FROM v_drawdowns").fetchall()[0][0]
    assert dd == pytest.approx(-0.10)


def test_beta_of_benchmark_proxy_is_one():
    c = db.connect(":memory:")
    db.init_db(c)
    spy = sample.synthetic_prices(["SPY"], "2023-01-01", "2023-12-31")
    clone = spy.assign(ticker="CLONE")
    db.upsert_prices(c, pd.concat([spy, clone]))
    df = db.run_query(c, "beta_vs_benchmark")
    assert df.loc[df.ticker == "CLONE", "beta_vs_spy"].item() == pytest.approx(1.0)


def test_loader_is_incremental_and_logs_errors():
    c = db.connect(":memory:")
    db.init_db(c)
    calls = []

    def fake_fetch(ticker, start, end):
        calls.append((ticker, start))
        if ticker == "BAD":
            raise RuntimeError("no data")
        return sample.synthetic_prices([ticker], start, "2024-01-31")

    tickers = pd.DataFrame({"ticker": ["GOOD", "BAD"], "name": None, "sector": None, "asset_type": "stock"})
    res = loader.load(c, tickers, start="2024-01-01", fetch=fake_fetch)
    assert res["GOOD"] > 0 and res["BAD"] == -1

    # Second run resumes the day after the last stored date.
    calls.clear()
    loader.load(c, tickers.iloc[:1], start="2024-01-01", end="2024-02-29", fetch=fake_fetch)
    assert calls == [("GOOD", "2024-02-01")]

    statuses = dict(c.execute("SELECT ticker, MAX(status) FROM load_log GROUP BY ticker").fetchall())
    assert statuses == {"GOOD": "ok", "BAD": "error"}


def test_find_query_by_number_and_name():
    assert db.find_query("02").stem == "02_risk_return_summary"
    assert db.find_query("risk_return_summary").stem == "02_risk_return_summary"
    with pytest.raises(FileNotFoundError):
        db.find_query("nope")
