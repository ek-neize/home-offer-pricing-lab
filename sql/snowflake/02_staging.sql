-- Staging: one clean, typed table per raw file. No business filtering here.
-- Snowflake port of sql/01_staging.sql. Differences from DuckDB:
--   read_csv(...)         -> RAW tables loaded by src/snowflake_load_raw.py
--   TRY_STRPTIME(x, fmt)  -> TRY_TO_DATE(x, 'MM/DD/YYYY')
--   to_int() macro        -> TRY_CAST(TRIM(x) AS INTEGER) written out (no macros in Snowflake SQL)
--   column "condition"    -> bldg_condition (avoids a SQL keyword)

USE SCHEMA HOME_PRICING.ANALYTICS;

CREATE OR REPLACE TABLE STG_SALES AS
SELECT
    NULLIF(TRIM(EXCISETAXNBR), '')                                  AS excise_tax_nbr,
    LPAD(TRIM(MAJOR), 6, '0') || LPAD(TRIM(MINOR), 4, '0')          AS pin,
    TRY_TO_DATE(TRIM(DOCUMENTDATE), 'MM/DD/YYYY')                   AS sale_date,
    TRY_CAST(TRIM(SALEPRICE) AS BIGINT)                             AS sale_price,
    TRY_CAST(TRIM(PROPERTYTYPE) AS INTEGER)                         AS property_type,
    TRY_CAST(TRIM(PRINCIPALUSE) AS INTEGER)                         AS principal_use,
    TRY_CAST(TRIM(SALEINSTRUMENT) AS INTEGER)                       AS sale_instrument,
    TRY_CAST(TRIM(SALEREASON) AS INTEGER)                           AS sale_reason,
    TRY_CAST(TRIM(PROPERTYCLASS) AS INTEGER)                        AS property_class,
    NULLIF(TRIM(SALEWARNING), '')                                   AS sale_warning
FROM HOME_PRICING.RAW.KC_SALES;

CREATE OR REPLACE TABLE STG_RESBLDG AS
SELECT
    LPAD(TRIM(MAJOR), 6, '0') || LPAD(TRIM(MINOR), 4, '0')          AS pin,
    TRY_CAST(TRIM(BLDGNBR) AS INTEGER)            AS bldg_nbr,
    TRY_CAST(TRIM(NBRLIVINGUNITS) AS INTEGER)     AS nbr_living_units,
    LEFT(TRIM(ZIPCODE), 5)                        AS zip_code,
    TRY_CAST(TRIM(STORIES) AS DOUBLE)             AS stories,
    TRY_CAST(TRIM(BLDGGRADE) AS INTEGER)          AS bldg_grade,
    TRY_CAST(TRIM(SQFTTOTLIVING) AS INTEGER)      AS sqft_living,
    TRY_CAST(TRIM(SQFTTOTBASEMENT) AS INTEGER)    AS sqft_basement,
    TRY_CAST(TRIM(SQFTFINBASEMENT) AS INTEGER)    AS sqft_fin_basement,
    TRY_CAST(TRIM(SQFTGARAGEATTACHED) AS INTEGER) AS sqft_garage,
    TRY_CAST(TRIM(BEDROOMS) AS INTEGER)           AS bedrooms,
    TRY_CAST(TRIM(BATHFULLCOUNT) AS INTEGER)      AS bath_full,
    TRY_CAST(TRIM(BATH3QTRCOUNT) AS INTEGER)      AS bath_3qtr,
    TRY_CAST(TRIM(BATHHALFCOUNT) AS INTEGER)      AS bath_half,
    TRY_CAST(TRIM(YRBUILT) AS INTEGER)            AS yr_built,
    TRY_CAST(TRIM(YRRENOVATED) AS INTEGER)        AS yr_renovated,
    TRY_CAST(TRIM(CONDITION) AS INTEGER)          AS bldg_condition
FROM HOME_PRICING.RAW.KC_RESBLDG;

CREATE OR REPLACE TABLE STG_PARCEL AS
SELECT
    LPAD(TRIM(MAJOR), 6, '0') || LPAD(TRIM(MINOR), 4, '0')          AS pin,
    TRY_CAST(TRIM(AREA) AS INTEGER)        AS area,
    TRY_CAST(TRIM(SUBAREA) AS INTEGER)     AS sub_area,
    TRY_CAST(TRIM(PRESENTUSE) AS INTEGER)  AS present_use,
    TRY_CAST(TRIM(SQFTLOT) AS INTEGER)     AS sqft_lot,
    COALESCE(TRY_CAST(TRIM(MTRAINIER) AS INTEGER), 0) + COALESCE(TRY_CAST(TRIM(OLYMPICS) AS INTEGER), 0)
      + COALESCE(TRY_CAST(TRIM(CASCADES) AS INTEGER), 0) + COALESCE(TRY_CAST(TRIM(TERRITORIAL) AS INTEGER), 0)
      + COALESCE(TRY_CAST(TRIM(SEATTLESKYLINE) AS INTEGER), 0) + COALESCE(TRY_CAST(TRIM(PUGETSOUND) AS INTEGER), 0)
      + COALESCE(TRY_CAST(TRIM(LAKEWASHINGTON) AS INTEGER), 0) + COALESCE(TRY_CAST(TRIM(LAKESAMMAMISH) AS INTEGER), 0)
      + COALESCE(TRY_CAST(TRIM(SMALLLAKERIVERCREEK) AS INTEGER), 0) + COALESCE(TRY_CAST(TRIM(OTHERVIEW) AS INTEGER), 0)
                                           AS view_score,
    COALESCE(TRY_CAST(TRIM(WFNTLOCATION) AS INTEGER), 0) > 0   AS is_waterfront,
    COALESCE(TRY_CAST(TRIM(TRAFFICNOISE) AS INTEGER), 0)       AS traffic_noise
FROM HOME_PRICING.RAW.KC_PARCEL;

-- Data-quality checks (expect 0 for each)
CREATE OR REPLACE TABLE DQ_CHECKS AS
SELECT 'duplicate parcel PINs' AS check_name, COUNT(*) - COUNT(DISTINCT pin) AS failures FROM STG_PARCEL
UNION ALL SELECT 'sales with unparseable date',  COUNT_IF(sale_date IS NULL)  FROM STG_SALES
UNION ALL SELECT 'sales with unparseable price', COUNT_IF(sale_price IS NULL) FROM STG_SALES;
