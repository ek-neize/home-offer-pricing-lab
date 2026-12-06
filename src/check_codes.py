"""Show the lookup rows behind the codes used in the cleaning filters."""
import duckdb

LOOKUP = "data/raw/EXTR_LookUp.txt"

df = duckdb.sql(f"""
SELECT TRIM(LUType) AS lu_type, TRIM(LUItem) AS lu_item, TRIM(LUDescription) AS description
FROM read_csv('{LOOKUP}', all_varchar=true)
WHERE TRIM(LUItem) IN ('1', '3', '6')
  AND (   LUDescription ILIKE '%warranty%'
       OR LUDescription ILIKE '%residential%'
       OR LUDescription ILIKE '%none%')
ORDER BY TRY_CAST(TRIM(LUType) AS INT), TRY_CAST(TRIM(LUItem) AS INT)
""").df()

print(df.to_string(index=False))
