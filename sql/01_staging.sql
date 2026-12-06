-- Staging: one clean, typed table per raw file. No business filtering here.
CREATE OR REPLACE MACRO to_int(x) AS TRY_CAST(TRIM(x) AS INTEGER);

CREATE OR REPLACE TABLE stg_sales AS
SELECT
    NULLIF(TRIM(ExciseTaxNbr), '')                                  AS excise_tax_nbr,
    LPAD(TRIM(Major), 6, '0') || LPAD(TRIM(Minor), 4, '0')          AS pin,
    TRY_STRPTIME(TRIM(DocumentDate), '%m/%d/%Y')::DATE              AS sale_date,
    TRY_CAST(TRIM(SalePrice) AS BIGINT)                             AS sale_price,
    to_int(PropertyType)                                            AS property_type,
    to_int(PrincipalUse)                                            AS principal_use,
    to_int(SaleInstrument)                                          AS sale_instrument,
    to_int(SaleReason)                                              AS sale_reason,
    to_int(PropertyClass)                                           AS property_class,
    NULLIF(TRIM(SaleWarning), '')                                   AS sale_warning
FROM read_csv('data/raw/EXTR_RPSale.csv', all_varchar=true);

CREATE OR REPLACE TABLE stg_resbldg AS
SELECT
    LPAD(TRIM(Major), 6, '0') || LPAD(TRIM(Minor), 4, '0')          AS pin,
    to_int(BldgNbr)            AS bldg_nbr,
    to_int(NbrLivingUnits)     AS nbr_living_units,
    LEFT(TRIM(ZipCode), 5)     AS zip_code,
    TRY_CAST(TRIM(Stories) AS DOUBLE) AS stories,
    to_int(BldgGrade)          AS bldg_grade,
    to_int(SqFtTotLiving)      AS sqft_living,
    to_int(SqFtTotBasement)    AS sqft_basement,
    to_int(SqFtFinBasement)    AS sqft_fin_basement,
    to_int(SqFtGarageAttached) AS sqft_garage,
    to_int(Bedrooms)           AS bedrooms,
    to_int(BathFullCount)      AS bath_full,
    to_int(Bath3qtrCount)      AS bath_3qtr,
    to_int(BathHalfCount)      AS bath_half,
    to_int(YrBuilt)            AS yr_built,
    to_int(YrRenovated)        AS yr_renovated,
    to_int(Condition)          AS condition
FROM read_csv('data/raw/EXTR_ResBldg.txt', all_varchar=true);

CREATE OR REPLACE TABLE stg_parcel AS
SELECT
    LPAD(TRIM(Major), 6, '0') || LPAD(TRIM(Minor), 4, '0')          AS pin,
    to_int(Area)        AS area,
    to_int(SubArea)     AS sub_area,
    to_int(PresentUse)  AS present_use,
    to_int(SqFtLot)     AS sqft_lot,
    COALESCE(to_int(MtRainier),0) + COALESCE(to_int(Olympics),0) + COALESCE(to_int(Cascades),0)
      + COALESCE(to_int(Territorial),0) + COALESCE(to_int(SeattleSkyline),0)
      + COALESCE(to_int(PugetSound),0) + COALESCE(to_int(LakeWashington),0)
      + COALESCE(to_int(LakeSammamish),0) + COALESCE(to_int(SmallLakeRiverCreek),0)
      + COALESCE(to_int(OtherView),0)                               AS view_score,
    COALESCE(to_int(WfntLocation),0) > 0                            AS is_waterfront,
    COALESCE(to_int(TrafficNoise),0)                                AS traffic_noise
FROM read_csv('data/raw/EXTR_Parcel.txt', all_varchar=true);
