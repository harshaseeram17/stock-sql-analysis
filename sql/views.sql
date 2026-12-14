-- Reusable analytical views built on daily_prices. Recreated on every init.

-- Daily simple and log returns from adjusted close.
CREATE OR REPLACE VIEW v_daily_returns AS
SELECT
    ticker,
    date,
    adj_close,
    volume,
    adj_close / LAG(adj_close) OVER w - 1        AS daily_return,
    LN(adj_close / LAG(adj_close) OVER w)        AS log_return
FROM daily_prices
WINDOW w AS (PARTITION BY ticker ORDER BY date);

-- Simple moving averages and 20-day Bollinger bands.
CREATE OR REPLACE VIEW v_moving_averages AS
SELECT
    ticker,
    date,
    adj_close,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW)  AS sma_20,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 49 PRECEDING AND CURRENT ROW)  AS sma_50,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW) AS sma_200,
    STDDEV_SAMP(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS std_20,
    COUNT(*) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS n_obs
FROM daily_prices;

-- Rolling 21-day and 63-day annualized volatility (252 trading days a year).
CREATE OR REPLACE VIEW v_rolling_volatility AS
SELECT
    ticker,
    date,
    STDDEV_SAMP(log_return) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 20 PRECEDING AND CURRENT ROW) * SQRT(252) AS vol_21d,
    STDDEV_SAMP(log_return) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 62 PRECEDING AND CURRENT ROW) * SQRT(252) AS vol_63d
FROM v_daily_returns;

-- Drawdown from the running peak.
CREATE OR REPLACE VIEW v_drawdowns AS
SELECT
    ticker,
    date,
    adj_close,
    MAX(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_peak,
    adj_close / MAX(adj_close) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) - 1 AS drawdown
FROM daily_prices;
