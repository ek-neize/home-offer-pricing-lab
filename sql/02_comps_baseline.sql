-- Comparable-sales baseline. Targets = holdout sales (Apr 1 - Sep 30, 2026).
-- Rule: every comp and index value must be known BEFORE the target sale.

-- 1) Monthly market index: median $/sqft, smoothed over 3 months
CREATE OR REPLACE TABLE price_index AS
WITH m AS (
    SELECT date_trunc('month', sale_date)::DATE AS month,
           MEDIAN(sale_price * 1.0 / sqft_living)  AS med_ppsf,
           COUNT(*)                                AS n
    FROM int_sales_clean
    WHERE sqft_living > 0
    GROUP BY 1
)
SELECT month, n, med_ppsf,
       AVG(med_ppsf) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS idx_ppsf
FROM m;

-- 2) Targets: the held-out sales
CREATE OR REPLACE TABLE comp_targets AS
SELECT ROW_NUMBER() OVER (ORDER BY sale_date, pin)                 AS target_id,
       *,
       (date_trunc('month', sale_date) - INTERVAL 1 MONTH)::DATE   AS ref_month
FROM int_sales_clean
WHERE sale_date BETWEEN DATE '2026-04-01' AND DATE '2026-09-30'
  AND sqft_living > 0;

-- 3) Candidate comps with a similarity distance (lower = more similar)
CREATE OR REPLACE TABLE comp_candidates AS
SELECT t.target_id,
       c.pin                                        AS comp_pin,
       c.sale_date                                  AS comp_date,
       date_trunc('month', c.sale_date)::DATE       AS comp_month,
       c.sale_price * 1.0 / c.sqft_living           AS comp_ppsf,
       (  ABS(LN(c.sqft_living * 1.0 / t.sqft_living)) / 0.10           -- 10% size gap = 1 point
        + ABS(c.bldg_grade - t.bldg_grade)                              -- 1 grade = 1 point
        + COALESCE(ABS(c.yr_built - t.yr_built) / 20.0, 1)              -- 20 years = 1 point
        + COALESCE(ABS(c.bedrooms - t.bedrooms) / 2.0, 1)               -- 2 bedrooms = 1 point
        + date_diff('day', c.sale_date, t.sale_date) / 90.0             -- 90 days old = 1 point
        + CASE WHEN c.sub_area = t.sub_area THEN 0 ELSE 1 END           -- different sub-area = 1 point
       ) AS distance
FROM comp_targets t
JOIN int_sales_clean c
  ON  c.area = t.area
  AND c.sale_date <  t.sale_date                          -- known before the target sale
  AND c.sale_date >= t.sale_date - INTERVAL 180 DAY
  AND c.sqft_living BETWEEN t.sqft_living * 0.75 AND t.sqft_living * 1.25
  AND ABS(c.bldg_grade - t.bldg_grade) <= 1
  AND c.pin <> t.pin;

-- 4) Keep the 10 closest comps per target
CREATE OR REPLACE TABLE comp_selected AS
SELECT * FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY target_id ORDER BY distance, comp_date DESC) AS rk
    FROM comp_candidates
) WHERE rk <= 10;

-- 5) Time-adjust comps and estimate value with a range
CREATE OR REPLACE TABLE comp_estimates AS
SELECT t.target_id, t.pin, t.sale_date, t.sale_price, t.area, t.sqft_living,
       COUNT(s.comp_pin)                                                              AS n_comps,
       MEDIAN(s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf) * t.sqft_living                AS est_value,
       QUANTILE_CONT(s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf, 0.10) * t.sqft_living   AS est_low,
       QUANTILE_CONT(s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf, 0.90) * t.sqft_living   AS est_high
FROM comp_targets t
LEFT JOIN comp_selected s USING (target_id)
LEFT JOIN price_index   ci ON ci.month = s.comp_month
LEFT JOIN price_index   ri ON ri.month = t.ref_month
GROUP BY t.target_id, t.pin, t.sale_date, t.sale_price, t.area, t.sqft_living;
