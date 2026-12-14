# stock-sql-analysis

Stock market analysis with SQL. Daily prices are loaded from Yahoo Finance into a local
DuckDB database, analysed with plain SQL files, and explored in a Streamlit dashboard.

## Quick start

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

python -m stock_sql load                 # download prices for config/tickers.csv (since 2015)
python -m stock_sql queries              # list the analyses
python -m stock_sql query 02             # run one by number or name
python -m stock_sql query monthly_returns --csv out.csv
streamlit run dashboard/app.py           # open the dashboard
```

No internet, or just want to try it? `python -m stock_sql sample` fills the database with
**synthetic** prices (clearly flagged in the dashboard), so every query and chart works offline.

Re-running `load` is incremental: each ticker resumes from the day after its last stored date.
Use `--full-refresh` to reload everything, `--only AAPL MSFT` to load a subset, and
`--start` / `--end` to change the window. Each run is recorded in the `load_log` table.

## Design choices

| Choice | Why |
|---|---|
| **DuckDB** (`data/stocks.duckdb`) | Single file, no server, very fast window functions and analytics. Swap to Postgres later if you need a shared server; the SQL is close to standard. |
| **yfinance** | Free, no API key, decades of daily history. It is an unofficial Yahoo API, so for production use consider Polygon, Tiingo or Alpha Vantage. Only `stock_sql/loader.py::fetch_prices` would change. |
| **Adjusted close for all returns** | Accounts for splits and dividends, so returns are total returns. Raw OHLC is stored too. |
| **Analytics as views + SQL files** | Reusable building blocks live in `sql/views.sql`; each question is a readable `.sql` file in `queries/` you can open in any SQL client. |
| **252 trading days / year, risk-free rate 0** | Standard annualisation; Sharpe can be refined with a T-bill series later. |
| **Streamlit + Plotly dashboard** | Pure Python, reads the same views and query files. |

## Schema

```
tickers       (ticker PK, name, sector, asset_type)
daily_prices  (ticker, date) PK, open, high, low, close, adj_close, volume, source, loaded_at
load_log      ticker, start_date, end_date, rows_loaded, status, message, loaded_at
```

Views (`sql/views.sql`):

- `v_daily_returns`: simple and log daily returns
- `v_moving_averages`: 20/50/200-day SMAs and a 20-day standard deviation (Bollinger)
- `v_rolling_volatility`: 21- and 63-day annualised volatility
- `v_drawdowns`: running peak and drawdown

## Analyses (`queries/`)

| File | Question |
|---|---|
| `01_latest_snapshot` | Latest price and 1d / 1m / YTD / 1y returns |
| `02_risk_return_summary` | CAGR, volatility, Sharpe, max drawdown per ticker |
| `03_moving_average_signals` | Golden / death crosses (50 vs 200-day SMA) |
| `04_max_drawdown_periods` | Worst drawdown: peak, trough, depth, recovery |
| `05_monthly_returns` | Month-by-month returns |
| `06_correlation_matrix` | Pairwise return correlation, last 252 days |
| `07_beta_vs_benchmark` | Beta and correlation vs SPY |
| `08_sector_performance` | Equal-weighted sector returns by year |
| `09_volume_spikes` | Days with volume > 3x the 50-day average |

You can also query directly: `duckdb data/stocks.duckdb` then e.g.
`SELECT * FROM v_drawdowns WHERE ticker = 'NVDA' ORDER BY drawdown LIMIT 5;`

## Tickers

Edit `config/tickers.csv` (`ticker,name,sector,asset_type`). Keep `SPY` in the list; the beta
query uses it as the benchmark.

## Layout

```
config/tickers.csv     universe to load
sql/schema.sql         tables
sql/views.sql          analytical views
queries/*.sql          analyses
stock_sql/             loader, DB helpers, CLI (python -m stock_sql)
dashboard/app.py       Streamlit dashboard
tests/                 pytest suite (runs offline on synthetic data)
```

## Tests

```bash
pytest
```

## Ideas for next steps

- Fundamentals table (earnings, P/E, market cap) and valuation queries
- Benchmark-relative returns and rolling beta
- Simple backtests of the moving-average signals
- Scheduled daily load (cron or GitHub Actions)
