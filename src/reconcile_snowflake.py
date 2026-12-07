"""Check that the Snowflake build reproduces the DuckDB build: same funnel, same clean data, same baseline.
Writes reports/snowflake_reconciliation.md.
"""
import re
from pathlib import Path
import duckdb
import snowflake.connector

# Same SQL runs on both engines (MEDIAN, CASE and ABS mean the same thing in each)
CHECKS = {
    "Clean sales (rows)":            "SELECT COUNT(*) FROM int_sales_clean",
    "Clean sales (sum of prices)":   "SELECT SUM(sale_price) FROM int_sales_clean",
    "Clean sales (first date)":      "SELECT MIN(sale_date) FROM int_sales_clean",
    "Clean sales (last date)":       "SELECT MAX(sale_date) FROM int_sales_clean",
    "Holdout sales (rows)":          "SELECT COUNT(*) FROM comp_estimates",
    "Valued by comps (>= 3 comps)":  "SELECT SUM(CASE WHEN n_comps >= 3 THEN 1 ELSE 0 END) FROM comp_estimates",
    "Comps median abs error":        "SELECT MEDIAN(CASE WHEN n_comps >= 3 THEN ABS(est_value / sale_price - 1) END) FROM comp_estimates",
    "Comps median bias":             "SELECT MEDIAN(CASE WHEN n_comps >= 3 THEN est_value / sale_price - 1 END) FROM comp_estimates",
}
# Comp selection can differ on exact ties (Snowflake adds a pin tie-breaker), so error metrics get a tolerance
TOLERANCE = {"Comps median abs error": 0.001, "Comps median bias": 0.001}

duck = duckdb.connect("lab.duckdb", read_only=True)
sf = snowflake.connector.connect(connection_name="home_pricing")
cur = sf.cursor()
cur.execute("USE WAREHOUSE HOME_PRICING_WH")
cur.execute("USE SCHEMA HOME_PRICING.ANALYTICS")

def same(a, b, tol):
    """Numbers compare by value (Snowflake returns Decimal, DuckDB float); dates compare as text."""
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return str(a) == str(b)

rows, all_ok = [], True
for name, sql in CHECKS.items():
    d = duck.sql(sql).fetchall()[0][0]
    s = cur.execute(sql).fetchone()[0]
    ok = same(d, s, TOLERANCE.get(name, 0))
    all_ok &= ok
    rows.append((name, d, s, ok))

# Funnel: DuckDB's funnel is in reports/cleaning_funnel.md; Snowflake's is a table
duck_funnel = [int(m.group(1).replace(",", "")) for m in
               re.finditer(r"^\|[^|]+\|\s*([\d,]+)\s*\|", Path("reports/cleaning_funnel.md").read_text(), re.M)]
sf_funnel = [r[0] for r in cur.execute("SELECT rows_remaining FROM CLEANING_FUNNEL ORDER BY step_order")]
for i, (d, s) in enumerate(zip(duck_funnel, sf_funnel)):
    ok = d == s
    all_ok &= ok
    rows.append((f"Funnel step {i}", d, s, ok))
if len(duck_funnel) != len(sf_funnel):
    all_ok = False
    rows.append(("Funnel step count", len(duck_funnel), len(sf_funnel), False))

def fmt(v):
    if isinstance(v, int):
        return f"{v:,}"
    try:
        x = float(v)
        return f"{x:,.0f}" if x == int(x) and abs(x) > 1 else f"{x:.4f}"
    except (TypeError, ValueError):
        return str(v)

lines = ["# DuckDB vs Snowflake reconciliation", "",
         f"**Result: {'ALL CHECKS MATCH' if all_ok else 'MISMATCHES FOUND'}**", "",
         "| Check | DuckDB | Snowflake | Match |", "|---|---:|---:|:---:|"]
lines += [f"| {n} | {fmt(d)} | {fmt(s)} | {'yes' if ok else '**NO**'} |" for n, d, s, ok in rows]
Path("reports/snowflake_reconciliation.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
sf.close()
