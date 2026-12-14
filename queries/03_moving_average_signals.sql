-- Golden cross / death cross events: the 50-day SMA crossing the 200-day SMA.
-- Only counted once a ticker has 200 days of history.
WITH ma AS (
    SELECT
        ticker, date, adj_close, sma_50, sma_200,
        LAG(sma_50)  OVER (PARTITION BY ticker ORDER BY date) AS prev_sma_50,
        LAG(sma_200) OVER (PARTITION BY ticker ORDER BY date) AS prev_sma_200
    FROM v_moving_averages
    WHERE n_obs >= 200
)
SELECT
    ticker,
    date,
    ROUND(adj_close, 2) AS adj_close,
    CASE WHEN sma_50 > sma_200 THEN 'golden_cross' ELSE 'death_cross' END AS signal
FROM ma
WHERE prev_sma_50 IS NOT NULL
  AND SIGN(sma_50 - sma_200) <> SIGN(prev_sma_50 - prev_sma_200)
ORDER BY date DESC, ticker;
