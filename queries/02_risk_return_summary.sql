-- Full-history risk/return profile per ticker:
-- CAGR, annualized volatility, Sharpe ratio (risk-free rate assumed 0), max drawdown.
WITH bounds AS (
    SELECT
        ticker,
        arg_min(adj_close, date) AS first_px,
        arg_max(adj_close, date) AS last_px,
        MIN(date) AS first_date,
        MAX(date) AS last_date
    FROM daily_prices
    GROUP BY ticker
),
stats AS (
    SELECT
        ticker,
        AVG(log_return)          AS mean_log_ret,
        STDDEV_SAMP(log_return)  AS sd_log_ret,
        COUNT(log_return)        AS n_days
    FROM v_daily_returns
    GROUP BY ticker
),
dd AS (
    SELECT ticker, MIN(drawdown) AS max_drawdown
    FROM v_drawdowns
    GROUP BY ticker
)
SELECT
    b.ticker,
    b.first_date,
    b.last_date,
    s.n_days,
    ROUND(100 * (POWER(b.last_px / b.first_px, 365.25 / NULLIF(b.last_date - b.first_date, 0)) - 1), 2) AS cagr_pct,
    ROUND(100 * s.sd_log_ret * SQRT(252), 2)                                AS ann_vol_pct,
    ROUND((s.mean_log_ret * 252) / NULLIF(s.sd_log_ret * SQRT(252), 0), 2)  AS sharpe,
    ROUND(100 * d.max_drawdown, 2)                                          AS max_drawdown_pct
FROM bounds b
JOIN stats s USING (ticker)
JOIN dd d USING (ticker)
ORDER BY sharpe DESC NULLS LAST;
