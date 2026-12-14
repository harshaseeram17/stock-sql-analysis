-- Month-by-month returns per ticker (last adjusted close of month vs. previous month).
WITH month_end AS (
    SELECT
        ticker,
        date_trunc('month', date) AS month,
        arg_max(adj_close, date)  AS month_close
    FROM daily_prices
    GROUP BY ticker, date_trunc('month', date)
)
SELECT
    ticker,
    strftime(month, '%Y-%m') AS month,
    ROUND(100 * (month_close / LAG(month_close) OVER (PARTITION BY ticker ORDER BY month) - 1), 2) AS return_pct
FROM month_end
QUALIFY return_pct IS NOT NULL
ORDER BY ticker, month;
