"""Check the two biggest funnel drops and recent-month completeness."""
import duckdb

con = duckdb.connect("lab.duckdb", read_only=True)
LOOKUP = "read_csv('data/raw/EXTR_LookUp.txt', all_varchar=true)"

print("1) Deed types among otherwise-valid residential sales (2015+, reason=None, no warning, >= $50k)")
print(con.sql(f"""
SELECT s.sale_instrument, TRIM(l.LUDescription) AS deed_type, COUNT(*) AS n,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct,
       MEDIAN(s.sale_price) AS median_price
FROM stg_sales s
LEFT JOIN {LOOKUP} l ON TRIM(l.LUType) = '6' AND TRY_CAST(TRIM(l.LUItem) AS INT) = s.sale_instrument
WHERE s.sale_date >= DATE '2015-01-01' AND s.principal_use = 6
  AND s.sale_reason = 1 AND s.sale_warning IS NULL AND s.sale_price >= 50000
GROUP BY 1, 2 ORDER BY n DESC LIMIT 10
""").df().to_string(index=False))

print("\n2) Most common warning codes among otherwise-valid sales")
print(con.sql("""
SELECT code, COUNT(*) AS n
FROM (
  SELECT UNNEST(string_split(sale_warning, ' ')) AS code
  FROM stg_sales
  WHERE sale_date >= DATE '2015-01-01' AND principal_use = 6 AND sale_instrument IN (2, 3)
    AND sale_reason = 1 AND sale_price >= 50000 AND sale_warning IS NOT NULL
)
WHERE code <> ''
GROUP BY 1 ORDER BY n DESC LIMIT 10
""").df().to_string(index=False))

print("\n3) Clean sales per month, last 18 months (watch for a drop at the end = recording lag)")
print(con.sql("""
SELECT strftime(date_trunc('month', sale_date), '%Y-%m') AS month, COUNT(*) AS n,
       MEDIAN(sale_price) AS median_price
FROM int_sales_clean
WHERE sale_date >= (SELECT MAX(sale_date) FROM int_sales_clean) - INTERVAL 18 MONTH
GROUP BY 1 ORDER BY 1
""").df().to_string(index=False))
