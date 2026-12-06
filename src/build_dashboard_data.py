"""Lesson 6: build the market (assessor area) scorecard the dashboard uses.
REAL: valuation accuracy by area, year-over-year price trend by area.
SIMULATED: expected contribution and acceptance (from the offer simulator).
"""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

con = duckdb.connect("lab.duckdb", read_only=True)

# 1) Per-home valuation results (real) joined to simulated offer outcomes
g = con.sql("""
SELECT pin, sale_date::DATE AS sale_date, CAST(area AS VARCHAR) AS area, sale_price, est_value, est_low, est_high
FROM gbm_estimates
""").df()
ph = pd.read_csv("data/processed/per_home.csv", dtype={"pin": str})
ph["sale_date"] = pd.to_datetime(ph["sale_date"]).dt.date
g["sale_date"] = pd.to_datetime(g["sale_date"]).dt.date
homes = g.merge(ph, on=["pin", "sale_date"], how="inner").drop_duplicates(["pin", "sale_date"])
homes["err"] = homes["est_value"] / homes["sale_price"] - 1
high_u = homes["uncertainty"].quantile(0.80)
print(f"Joined {len(homes):,} homes ({len(ph):,} simulated, {len(g):,} valued)")

area = homes.groupby("area").agg(
    holdout_sales=("err", "size"),
    median_abs_err=("err", lambda e: np.median(np.abs(e))),
    median_bias=("err", "median"),
    share_high_uncertainty=("uncertainty", lambda u: (u > high_u).mean()),
    accept_base=("prob_base", "mean"),
    accept_adj=("prob_adj", "mean"),
    contrib_base=("exp_contrib_base", "mean"),
    contrib_adj=("exp_contrib_adj", "mean"),
)
area["uplift"] = area["contrib_adj"] - area["contrib_base"]

# 2) Real local price trend: year-over-year change in median $/sqft (Jul-Sep 2026 vs Jul-Sep 2025)
trend = con.sql("""
SELECT CAST(area AS VARCHAR) AS area,
       MEDIAN(sale_price / sqft_living) FILTER (WHERE sale_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30') AS ppsf_recent,
       MEDIAN(sale_price / sqft_living) FILTER (WHERE sale_date BETWEEN DATE '2025-07-01' AND DATE '2025-09-30') AS ppsf_year_ago,
       COUNT(*) FILTER (WHERE sale_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30') AS n_recent,
       COUNT(*) FILTER (WHERE sale_date BETWEEN DATE '2025-07-01' AND DATE '2025-09-30') AS n_year_ago
FROM int_sales_clean
WHERE sqft_living > 0
GROUP BY 1
""").df().set_index("area")
trend["price_yoy"] = trend["ppsf_recent"] / trend["ppsf_year_ago"] - 1
area = area.join(trend[["price_yoy", "n_recent", "n_year_ago"]], how="left")
area = area.reset_index().sort_values("contrib_adj", ascending=False)
area.to_csv("data/processed/area_scorecard.csv", index=False)

# 3) County monthly index for the monitoring tab
con.sql("SELECT month, n, med_ppsf, idx_ppsf FROM price_index ORDER BY month").df() \
   .to_csv("data/processed/county_index.csv", index=False)

# 4) Headline numbers for the dashboard
import json
summary = {
    "homes": int(len(homes)),
    "valuation_median_abs_err": float(np.median(np.abs(homes["err"]))),
    "valuation_median_bias": float(homes["err"].median()),
    "range_coverage_80": float(((homes["sale_price"] >= homes["est_low"]) & (homes["sale_price"] <= homes["est_high"])).mean()),
    "accept_base": float(homes["prob_base"].mean()), "accept_adj": float(homes["prob_adj"].mean()),
    "contrib_base": float(homes["exp_contrib_base"].mean()), "contrib_adj": float(homes["exp_contrib_adj"].mean()),
}
Path("data/processed/summary.json").write_text(json.dumps(summary, indent=2))

print(f"Saved data/processed/area_scorecard.csv ({len(area)} areas) and data/processed/county_index.csv")
cols = ["area", "holdout_sales", "median_abs_err", "median_bias", "price_yoy", "accept_adj", "contrib_adj", "uplift"]
print("\nTop 10 areas by simulated contribution per offer (adjusted policy):")
print(area[cols].head(10).to_string(index=False, formatters={
    "median_abs_err": "{:.1%}".format, "median_bias": "{:+.1%}".format, "price_yoy": "{:+.1%}".format,
    "accept_adj": "{:.1%}".format, "contrib_adj": "${:,.0f}".format, "uplift": "${:,.0f}".format}))
