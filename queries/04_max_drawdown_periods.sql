-- Worst drawdown per ticker: peak date, trough date, depth, and recovery date (if recovered).
WITH dd AS (
    SELECT * FROM v_drawdowns
),
trough AS (
    SELECT ticker, arg_min(date, drawdown) AS trough_date, MIN(drawdown) AS max_drawdown
    FROM dd
    GROUP BY ticker
),
peak AS (
    SELECT t.ticker, MAX(d.date) AS peak_date
    FROM trough t
    JOIN dd d ON d.ticker = t.ticker AND d.date <= t.trough_date AND d.drawdown = 0
    GROUP BY t.ticker
),
recovery AS (
    SELECT t.ticker, MIN(d.date) AS recovery_date
    FROM trough t
    JOIN dd d ON d.ticker = t.ticker AND d.date > t.trough_date AND d.drawdown = 0
    GROUP BY t.ticker
)
SELECT
    t.ticker,
    p.peak_date,
    t.trough_date,
    ROUND(100 * t.max_drawdown, 2)       AS max_drawdown_pct,
    r.recovery_date,
    t.trough_date - p.peak_date          AS days_peak_to_trough,
    r.recovery_date - t.trough_date      AS days_to_recover
FROM trough t
JOIN peak p USING (ticker)
LEFT JOIN recovery r USING (ticker)
ORDER BY max_drawdown_pct;
