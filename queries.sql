-- Stress contributions by security
SELECT s.scenario,p.maturity,p.weight,d.loss,s.loss AS total_loss
FROM stress_detail d JOIN portfolio p ON d.maturity=p.maturity
JOIN stress s ON d.scenario=s.scenario ORDER BY s.scenario,p.maturity;
-- Annual calibration comparison
WITH yearly AS (
 SELECT SUBSTR(date,1,4) AS year,model,confidence,COUNT(*) AS n,
 SUM(hit) AS breaches,AVG("var") AS average_var
 FROM backtest GROUP BY SUBSTR(date,1,4),model,confidence
)
SELECT *,1.0*breaches/n AS breach_rate,(1-confidence)*n AS expected FROM yearly ORDER BY year,confidence,model;
-- Rolling 250-observation exceedances
SELECT date,model,confidence,hit,
 SUM(hit) OVER (PARTITION BY model,confidence ORDER BY date ROWS BETWEEN 249 PRECEDING AND CURRENT ROW) AS trailing_hits,
 COUNT(*) OVER (PARTITION BY model,confidence ORDER BY date ROWS BETWEEN 249 PRECEDING AND CURRENT ROW) AS trailing_n
FROM backtest ORDER BY model,confidence,date;
