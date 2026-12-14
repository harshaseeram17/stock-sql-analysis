-- Beta and correlation of each ticker vs. SPY over the full shared history.
-- beta = cov(stock, market) / var(market)
WITH mkt AS (
    SELECT date, daily_return AS mkt_ret
    FROM v_daily_returns
    WHERE ticker = 'SPY' AND daily_return IS NOT NULL
)
SELECT
    r.ticker,
    ROUND(COVAR_SAMP(r.daily_return, m.mkt_ret) / VAR_SAMP(m.mkt_ret), 2) AS beta_vs_spy,
    ROUND(CORR(r.daily_return, m.mkt_ret), 3)                            AS corr_vs_spy,
    COUNT(*) AS days
FROM v_daily_returns r
JOIN mkt m USING (date)
WHERE r.ticker <> 'SPY' AND r.daily_return IS NOT NULL
GROUP BY r.ticker
ORDER BY beta_vs_spy DESC;
