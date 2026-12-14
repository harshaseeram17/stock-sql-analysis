-- Equal-weighted average daily return by sector, compounded by year.
WITH sector_daily AS (
    SELECT t.sector, r.date, AVG(r.log_return) AS avg_log_ret
    FROM v_daily_returns r
    JOIN tickers t USING (ticker)
    WHERE r.log_return IS NOT NULL
    GROUP BY t.sector, r.date
)
SELECT
    sector,
    YEAR(date) AS year,
    ROUND(100 * (EXP(SUM(avg_log_ret)) - 1), 2) AS return_pct,
    COUNT(*) AS trading_days
FROM sector_daily
GROUP BY sector, YEAR(date)
ORDER BY year DESC, return_pct DESC;
