-- Latest price per ticker with 1-day, 1-month (21d), YTD and 1-year (252d) returns.
WITH ranked AS (
    SELECT
        ticker, date, adj_close,
        LAG(adj_close, 1)   OVER w AS px_1d,
        LAG(adj_close, 21)  OVER w AS px_21d,
        LAG(adj_close, 252) OVER w AS px_252d,
        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY date DESC) AS rn
    FROM daily_prices
    WINDOW w AS (PARTITION BY ticker ORDER BY date)
),
ytd_base AS (
    SELECT ticker, arg_min(adj_close, date) AS px_ytd_start
    FROM daily_prices
    WHERE date >= date_trunc('year', (SELECT MAX(date) FROM daily_prices))
    GROUP BY ticker
)
SELECT
    r.ticker,
    t.name,
    t.sector,
    r.date                                     AS as_of,
    ROUND(r.adj_close, 2)                      AS adj_close,
    ROUND(100 * (r.adj_close / r.px_1d   - 1), 2) AS ret_1d_pct,
    ROUND(100 * (r.adj_close / r.px_21d  - 1), 2) AS ret_1m_pct,
    ROUND(100 * (r.adj_close / y.px_ytd_start - 1), 2) AS ret_ytd_pct,
    ROUND(100 * (r.adj_close / r.px_252d - 1), 2) AS ret_1y_pct
FROM ranked r
LEFT JOIN tickers t USING (ticker)
LEFT JOIN ytd_base y USING (ticker)
WHERE r.rn = 1
ORDER BY ret_ytd_pct DESC NULLS LAST;
