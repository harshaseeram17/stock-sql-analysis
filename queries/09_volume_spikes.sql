-- Days where volume was more than 3x its trailing 50-day average, with that day's return.
WITH v AS (
    SELECT
        ticker, date, volume, daily_return,
        AVG(volume) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN 50 PRECEDING AND 1 PRECEDING) AS avg_vol_50
    FROM v_daily_returns
)
SELECT
    ticker,
    date,
    volume,
    ROUND(volume / avg_vol_50, 1)    AS volume_multiple,
    ROUND(100 * daily_return, 2)     AS return_pct
FROM v
WHERE avg_vol_50 > 0 AND volume > 3 * avg_vol_50
ORDER BY date DESC, volume_multiple DESC
LIMIT 100;
