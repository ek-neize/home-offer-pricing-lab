"""Run the Snowflake SQL models in order, then print the data-quality checks, funnel and summaries."""
from pathlib import Path
import snowflake.connector

MODELS = [
    "sql/snowflake/02_staging.sql",
    "sql/snowflake/03_clean_sales.sql",
    "sql/snowflake/04_comps_baseline.sql",
]

conn = snowflake.connector.connect(connection_name="home_pricing")
conn.cursor().execute("USE WAREHOUSE HOME_PRICING_WH")

for path in MODELS:
    print(f"Running {path} ...")
    for _ in conn.execute_string(Path(path).read_text(), remove_comments=True):
        pass

cur = conn.cursor()
cur.execute("USE SCHEMA HOME_PRICING.ANALYTICS")

print("\nData-quality checks (expect 0)")
for name, failures in cur.execute("SELECT check_name, failures FROM DQ_CHECKS").fetchall():
    print(f"  {name}: {failures:,}")

print("\nCleaning funnel")
prev = None
for _, step, n in cur.execute("SELECT step_order, step, rows_remaining FROM CLEANING_FUNNEL ORDER BY step_order"):
    dropped = "" if prev is None else f"  (-{prev - n:,})"
    print(f"  {step:<52} {n:>10,}{dropped}")
    prev = n

n, first, last, med = cur.execute(
    "SELECT COUNT(*), MIN(sale_date), MAX(sale_date), MEDIAN(sale_price) FROM INT_SALES_CLEAN").fetchone()
print(f"\nINT_SALES_CLEAN: {n:,} sales, {first} to {last}, median price ${med:,.0f}")

n, valued, mdape, bias = cur.execute("""
    SELECT COUNT(*), COUNT_IF(n_comps >= 3),
           MEDIAN(IFF(n_comps >= 3, ABS(est_value / sale_price - 1), NULL)),
           MEDIAN(IFF(n_comps >= 3, est_value / sale_price - 1, NULL))
    FROM COMP_ESTIMATES""").fetchone()
print(f"COMP_ESTIMATES: {n:,} holdout sales, {valued:,} valued ({valued / n:.1%}), "
      f"median abs error {mdape:.1%}, median bias {bias:+.1%}")
conn.close()
