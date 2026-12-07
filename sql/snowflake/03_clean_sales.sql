-- Cleaning: arm's-length single-family sales, with a step-by-step funnel.
-- Snowflake port of src/build_clean_sales.py. Each rule is a flag column written ONCE;
-- the funnel and the final table are both built from those flags, so they cannot disagree.

USE SCHEMA HOME_PRICING.ANALYTICS;

CREATE OR REPLACE TABLE MULTI_PARCEL_SALES AS
SELECT excise_tax_nbr
FROM STG_SALES
WHERE excise_tax_nbr IS NOT NULL
GROUP BY excise_tax_nbr
HAVING COUNT(DISTINCT pin) > 1;

CREATE OR REPLACE TABLE SINGLE_BLDG AS
SELECT *
FROM STG_RESBLDG
WHERE pin IN (SELECT pin FROM STG_RESBLDG GROUP BY pin HAVING COUNT(*) = 1);

CREATE OR REPLACE TABLE SALES_FLAGGED AS
WITH joined AS (
    SELECT s.*,
           b.* RENAME (pin AS b_pin),
           p.* RENAME (pin AS p_pin),
           m.excise_tax_nbr AS multi_excise
    FROM STG_SALES s
    LEFT JOIN SINGLE_BLDG        b ON s.pin = b.pin
    LEFT JOIN STG_PARCEL         p ON s.pin = p.pin
    LEFT JOIN MULTI_PARCEL_SALES m ON s.excise_tax_nbr = m.excise_tax_nbr
)
SELECT *,
    sale_date >= '2015-01-01'::DATE                              AS f01_since_2015,
    principal_use = 6                                            AS f02_residential,
    sale_instrument IN (2, 3)                                    AS f03_warranty_deed,
    sale_reason = 1                                              AS f04_reason_none,
    sale_warning IS NULL                                         AS f05_no_warnings,
    sale_price >= 50000                                          AS f06_price_floor,
    excise_tax_nbr IS NOT NULL AND multi_excise IS NULL          AS f07_single_parcel,
    b_pin IS NOT NULL                                            AS f08_one_building,
    nbr_living_units = 1                                         AS f09_one_unit,
    p_pin IS NOT NULL                                            AS f10_has_parcel,
    yr_built <= YEAR(sale_date)
      AND (yr_renovated = 0 OR yr_renovated <= YEAR(sale_date))  AS f11_built_before_sale
FROM joined;

-- Funnel: rows remaining after each rule is applied cumulatively
CREATE OR REPLACE TABLE CLEANING_FUNNEL AS
WITH f AS (SELECT * FROM SALES_FLAGGED)
          SELECT  0 AS step_order, 'All recorded sales' AS step, COUNT(*) AS rows_remaining FROM f
UNION ALL SELECT  1, 'Sold 2015 or later', COUNT_IF(f01_since_2015) FROM f
UNION ALL SELECT  2, 'Principal use = residential (6)', COUNT_IF(f01_since_2015 AND f02_residential) FROM f
UNION ALL SELECT  3, 'Warranty deed (2) or statutory warranty deed (3)',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed) FROM f
UNION ALL SELECT  4, 'Sale reason = none (1)',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none) FROM f
UNION ALL SELECT  5, 'No sale warnings',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings) FROM f
UNION ALL SELECT  6, 'Price >= $50,000',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor) FROM f
UNION ALL SELECT  7, 'Single-parcel transaction',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor AND f07_single_parcel) FROM f
UNION ALL SELECT  8, 'Exactly one residential building',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor AND f07_single_parcel
                              AND f08_one_building) FROM f
UNION ALL SELECT  9, 'Single living unit',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor AND f07_single_parcel
                              AND f08_one_building AND f09_one_unit) FROM f
UNION ALL SELECT 10, 'Has parcel record',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor AND f07_single_parcel
                              AND f08_one_building AND f09_one_unit AND f10_has_parcel) FROM f
UNION ALL SELECT 11, 'Built and not renovated after the sale',
                     COUNT_IF(f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none
                              AND f05_no_warnings AND f06_price_floor AND f07_single_parcel
                              AND f08_one_building AND f09_one_unit AND f10_has_parcel
                              AND f11_built_before_sale) FROM f;

-- Final modelling table: sales that pass every rule
CREATE OR REPLACE TABLE INT_SALES_CLEAN AS
SELECT * EXCLUDE (b_pin, p_pin, multi_excise,
                  f01_since_2015, f02_residential, f03_warranty_deed, f04_reason_none, f05_no_warnings,
                  f06_price_floor, f07_single_parcel, f08_one_building, f09_one_unit, f10_has_parcel,
                  f11_built_before_sale)
FROM SALES_FLAGGED
WHERE f01_since_2015 AND f02_residential AND f03_warranty_deed AND f04_reason_none AND f05_no_warnings
  AND f06_price_floor AND f07_single_parcel AND f08_one_building AND f09_one_unit AND f10_has_parcel
  AND f11_built_before_sale;
