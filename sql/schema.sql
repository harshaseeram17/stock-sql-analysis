-- Core tables. Safe to run repeatedly.

CREATE TABLE IF NOT EXISTS tickers (
    ticker      VARCHAR PRIMARY KEY,
    name        VARCHAR,
    sector      VARCHAR,
    asset_type  VARCHAR DEFAULT 'stock'   -- 'stock' or 'etf'
);

-- One row per ticker per trading day (OHLCV).
-- close is the raw close; adj_close is adjusted for splits and dividends
-- and is what all return calculations use.
CREATE TABLE IF NOT EXISTS daily_prices (
    ticker     VARCHAR NOT NULL,
    date       DATE    NOT NULL,
    open       DOUBLE,
    high       DOUBLE,
    low        DOUBLE,
    close      DOUBLE,
    adj_close  DOUBLE,
    volume     BIGINT,
    source     VARCHAR DEFAULT 'yfinance',
    loaded_at  TIMESTAMP DEFAULT current_timestamp,
    PRIMARY KEY (ticker, date)
);

-- Audit trail of loader runs.
CREATE TABLE IF NOT EXISTS load_log (
    ticker       VARCHAR,
    start_date   DATE,
    end_date     DATE,
    rows_loaded  INTEGER,
    status       VARCHAR,
    message      VARCHAR,
    loaded_at    TIMESTAMP DEFAULT current_timestamp
);
