-- Example Snowflake queries. Assume the CSVs have been loaded into PORTFOLIO,
-- STRESS, STRESS_DETAIL and BACKTEST with numeric columns and DATE typed as DATE.
-- These examples were not executed in Snowflake.
SELECT s.scenario, p.maturity, p.weight, d.loss, s.loss AS total_loss
FROM stress_detail d JOIN portfolio p ON d.maturity=p.maturity
JOIN stress s ON d.scenario=s.scenario ORDER BY s.scenario,p.maturity;
WITH yearly AS (
 SELECT YEAR(date) AS forecast_year, model, confidence, COUNT(*) AS n,
 SUM(hit) AS breaches, AVG(var) AS average_var FROM backtest
 GROUP BY YEAR(date), model, confidence
)
SELECT *, breaches::FLOAT/NULLIF(n,0) AS breach_rate, (1-confidence)*n AS expected
FROM yearly ORDER BY forecast_year,confidence,model;
SELECT date,model,confidence,hit,
 SUM(hit) OVER (PARTITION BY model,confidence ORDER BY date ROWS BETWEEN 249 PRECEDING AND CURRENT ROW) AS trailing_hits,
 COUNT(*) OVER (PARTITION BY model,confidence ORDER BY date ROWS BETWEEN 249 PRECEDING AND CURRENT ROW) AS trailing_n
FROM backtest ORDER BY model,confidence,date;
