"""Build staging tables, run data-quality checks, and produce int_sales_clean with a filter funnel."""
from pathlib import Path
import duckdb

con = duckdb.connect("lab.duckdb")

# 1) Staging
for stmt in Path("sql/01_staging.sql").read_text().split(";"):
    if stmt.strip():
        con.execute(stmt)

# 2) Data-quality checks
checks = {
    "duplicate parcel PINs (expect 0)":      "SELECT COUNT(*) - COUNT(DISTINCT pin) FROM stg_parcel",
    "sales with unparseable date":           "SELECT COUNT(*) FROM stg_sales WHERE sale_date IS NULL",
    "sales with unparseable price":          "SELECT COUNT(*) FROM stg_sales WHERE sale_price IS NULL",
}
print("Data-quality checks")
for name, q in checks.items():
    print(f"  {name}: {con.sql(q).fetchall()[0][0]:,}")

# 3) Helper tables
con.execute("""
CREATE OR REPLACE TABLE multi_parcel_sales AS
SELECT excise_tax_nbr FROM stg_sales
WHERE excise_tax_nbr IS NOT NULL          -- NULLs here would break NOT IN below
GROUP BY 1 HAVING COUNT(DISTINCT pin) > 1
""")
con.execute("""
CREATE OR REPLACE TABLE single_bldg AS
SELECT * FROM stg_resbldg
WHERE pin IN (SELECT pin FROM stg_resbldg GROUP BY pin HAVING COUNT(*) = 1)
""")

BASE = """
FROM stg_sales s
LEFT JOIN single_bldg b ON s.pin = b.pin
LEFT JOIN stg_parcel  p ON s.pin = p.pin
"""

# 4) Filters, applied cumulatively (single source of truth)
STEPS = [
    ("All recorded sales",                          "TRUE"),
    ("Sold 2015 or later",                          "s.sale_date >= DATE '2015-01-01'"),
    ("Principal use = residential (6)",             "s.principal_use = 6"),
    ("Warranty deed (2) or statutory warranty deed (3)", "s.sale_instrument IN (2, 3)"),
    ("Sale reason = none (1)",                      "s.sale_reason = 1"),
    ("No sale warnings",                            "s.sale_warning IS NULL"),
    ("Price >= $50,000",                            "s.sale_price >= 50000"),
    ("Single-parcel transaction",                   "s.excise_tax_nbr NOT IN (SELECT excise_tax_nbr FROM multi_parcel_sales)"),
    ("Exactly one residential building",            "b.pin IS NOT NULL"),
    ("Single living unit",                          "b.nbr_living_units = 1"),
    ("Has parcel record",                           "p.pin IS NOT NULL"),
    ("Built and not renovated after the sale",      "b.yr_built <= year(s.sale_date) AND (b.yr_renovated = 0 OR b.yr_renovated <= year(s.sale_date))"),
]

conds, rows = [], []
for label, cond in STEPS:
    conds.append(f"({cond})")
    n = con.sql(f"SELECT COUNT(*) {BASE} WHERE {' AND '.join(conds)}").fetchall()[0][0]
    rows.append((label, n))

lines = ["| Step | Rows remaining | Rows dropped |", "|---|---:|---:|"]
prev = None
for label, n in rows:
    dropped = "" if prev is None else f"{prev - n:,}"
    lines.append(f"| {label} | {n:,} | {dropped} |")
    prev = n
funnel = "\n".join(lines)
print("\nCleaning funnel\n" + funnel)
Path("reports").mkdir(exist_ok=True)
Path("reports/cleaning_funnel.md").write_text("# Sales cleaning funnel\n\n" + funnel + "\n")

# 5) Final modeling table
con.execute(f"""
CREATE OR REPLACE TABLE int_sales_clean AS
SELECT s.*, b.* EXCLUDE (pin), p.* EXCLUDE (pin)
{BASE}
WHERE {' AND '.join(conds)}
""")
print("\nint_sales_clean summary")
print(con.sql("""
SELECT COUNT(*) AS n, MIN(sale_date) AS first_sale, MAX(sale_date) AS last_sale,
       MEDIAN(sale_price) AS median_price
FROM int_sales_clean
""").df().to_string(index=False))
