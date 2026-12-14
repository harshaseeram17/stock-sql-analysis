-- Pairwise correlation of daily returns over the last 252 trading days.
WITH recent AS (
    SELECT ticker, date, daily_return
    FROM v_daily_returns
    WHERE daily_return IS NOT NULL
      AND date >= (
          SELECT MIN(date) FROM (
              SELECT DISTINCT date FROM daily_prices ORDER BY date DESC LIMIT 252
          )
      )
)
SELECT
    a.ticker AS ticker_a,
    b.ticker AS ticker_b,
    ROUND(CORR(a.daily_return, b.daily_return), 3) AS correlation,
    COUNT(*) AS overlapping_days
FROM recent a
JOIN recent b ON a.date = b.date AND a.ticker < b.ticker
GROUP BY a.ticker, b.ticker
ORDER BY correlation DESC;
