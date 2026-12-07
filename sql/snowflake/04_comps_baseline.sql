-- Comparable-sales baseline. Snowflake port of sql/02_comps_baseline.sql.
-- Targets = holdout sales (Apr 1 - Sep 30, 2026). Every comp and index value is known BEFORE the target sale.
-- Differences from DuckDB: DATEADD/DATEDIFF instead of INTERVAL/date_diff, QUALIFY for top-10,
-- PERCENTILE_CONT ... WITHIN GROUP instead of QUANTILE_CONT, and comp_pin as a final tie-breaker
-- so the top 10 comps are the same on every run.

USE SCHEMA HOME_PRICING.ANALYTICS;

-- 1) Monthly market index: median $/sqft, smoothed over 3 months
CREATE OR REPLACE TABLE PRICE_INDEX AS
WITH m AS (
    SELECT DATE_TRUNC('month', sale_date)::DATE     AS month,
           MEDIAN(sale_price / sqft_living)        AS med_ppsf,
           COUNT(*)                                AS n
    FROM INT_SALES_CLEAN
    WHERE sqft_living > 0
    GROUP BY 1
)
SELECT month, n, med_ppsf,
       AVG(med_ppsf) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS idx_ppsf
FROM m;

-- 2) Targets: the held-out sales
CREATE OR REPLACE TABLE COMP_TARGETS AS
SELECT ROW_NUMBER() OVER (ORDER BY s.sale_date, s.pin)                   AS target_id,
       s.*,
       DATEADD(month, -1, DATE_TRUNC('month', s.sale_date))::DATE        AS ref_month
FROM INT_SALES_CLEAN s
WHERE s.sale_date BETWEEN '2026-04-01'::DATE AND '2026-09-30'::DATE
  AND s.sqft_living > 0;

-- 3) Candidate comps with a similarity distance (lower = more similar), keeping the 10 closest
CREATE OR REPLACE TABLE COMP_SELECTED AS
SELECT t.target_id,
       c.pin                                        AS comp_pin,
       c.sale_date                                  AS comp_date,
       DATE_TRUNC('month', c.sale_date)::DATE       AS comp_month,
       c.sale_price / c.sqft_living                 AS comp_ppsf,
       (  ABS(LN(c.sqft_living / t.sqft_living)) / 0.10                 -- 10% size gap = 1 point
        + ABS(c.bldg_grade - t.bldg_grade)                              -- 1 grade = 1 point
        + COALESCE(ABS(c.yr_built - t.yr_built) / 20.0, 1)              -- 20 years = 1 point
        + COALESCE(ABS(c.bedrooms - t.bedrooms) / 2.0, 1)               -- 2 bedrooms = 1 point
        + DATEDIFF(day, c.sale_date, t.sale_date) / 90.0                -- 90 days old = 1 point
        + IFF(c.sub_area = t.sub_area, 0, 1)                            -- different sub-area = 1 point
       ) AS distance
FROM COMP_TARGETS t
JOIN INT_SALES_CLEAN c
  ON  c.area = t.area
  AND c.sale_date <  t.sale_date                          -- known before the target sale
  AND c.sale_date >= DATEADD(day, -180, t.sale_date)
  AND c.sqft_living BETWEEN t.sqft_living * 0.75 AND t.sqft_living * 1.25
  AND ABS(c.bldg_grade - t.bldg_grade) <= 1
  AND c.pin <> t.pin
QUALIFY ROW_NUMBER() OVER (PARTITION BY t.target_id ORDER BY distance, c.sale_date DESC, c.pin) <= 10;

-- 4) Time-adjust comps and estimate value with a 10th-90th percentile range
CREATE OR REPLACE TABLE COMP_ESTIMATES AS
SELECT t.target_id, t.pin, t.sale_date, t.sale_price, t.area, t.sqft_living,
       COUNT(s.comp_pin)                                                                     AS n_comps,
       MEDIAN(s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf) * t.sqft_living                       AS est_value,
       PERCENTILE_CONT(0.10) WITHIN GROUP (ORDER BY s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf)
           * t.sqft_living                                                                   AS est_low,
       PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY s.comp_ppsf * ri.idx_ppsf / ci.idx_ppsf)
           * t.sqft_living                                                                   AS est_high
FROM COMP_TARGETS t
LEFT JOIN COMP_SELECTED s USING (target_id)
LEFT JOIN PRICE_INDEX   ci ON ci.month = s.comp_month
LEFT JOIN PRICE_INDEX   ri ON ri.month = t.ref_month
GROUP BY t.target_id, t.pin, t.sale_date, t.sale_price, t.area, t.sqft_living;
