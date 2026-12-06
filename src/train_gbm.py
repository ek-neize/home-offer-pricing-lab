"""Lesson 3: gradient-boosted valuation with calibrated 80% ranges, compared head-to-head with comps."""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TRAIN_END = pd.Timestamp("2025-10-01")   # model A trains on sales before this
CAL_END   = pd.Timestamp("2026-04-01")   # calibration window = [TRAIN_END, CAL_END)
TEST_END  = pd.Timestamp("2026-09-30")   # holdout = [CAL_END, TEST_END]
BINS   = [0, 600e3, 800e3, 1e6, 1.5e6, 2e6, np.inf]
LABELS = ["<$600k", "$600-800k", "$800k-1M", "$1-1.5M", "$1.5-2M", "$2M+"]

con = duckdb.connect("lab.duckdb")

# ---------- 1) Data + market index known at prediction time (previous month) ----------
df = con.sql("""
SELECT s.*, pi.idx_ppsf AS ref_idx
FROM int_sales_clean s
JOIN price_index pi
  ON pi.month = (date_trunc('month', s.sale_date) - INTERVAL 1 MONTH)::DATE
WHERE s.sqft_living > 0 AND s.sale_date <= DATE '2026-09-30'
""").df()
df["sale_date"] = pd.to_datetime(df["sale_date"])

# ---------- 2) Features (all known at the time of sale) ----------
NUMERIC = ["sqft_living", "sqft_lot", "sqft_fin_basement", "sqft_garage", "bldg_grade", "condition",
           "stories", "bedrooms", "bath_full", "bath_3qtr", "bath_half", "yr_built", "yr_renovated",
           "view_score", "traffic_noise"]
for c in NUMERIC:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
df["is_waterfront"] = df["is_waterfront"].fillna(False).astype(float)
year = df["sale_date"].dt.year
df["month_of_year"] = df["sale_date"].dt.month
df["age"] = year - df["yr_built"]
df["years_since_update"] = year - np.where(df["yr_renovated"] > 0, df["yr_renovated"], df["yr_built"])
df["baths"] = df["bath_full"] + 0.75 * df["bath_3qtr"] + 0.5 * df["bath_half"]
df["area_sub"] = df["area"].astype(str) + "_" + df["sub_area"].astype(str)
for c in ["area", "area_sub", "zip_code"]:
    df[c] = df[c].astype(str).astype("category")

FEATURES = ["sqft_living", "sqft_lot", "sqft_fin_basement", "sqft_garage", "bldg_grade", "condition",
            "stories", "bedrooms", "baths", "age", "years_since_update", "view_score", "is_waterfront",
            "traffic_noise", "month_of_year", "area", "area_sub", "zip_code"]

# Target: log price relative to last month's market index (trees can't extrapolate time)
y = np.log(df["sale_price"]) - np.log(df["ref_idx"])

d = df["sale_date"]
train_a = d < TRAIN_END
cal_m   = (d >= TRAIN_END) & (d < CAL_END)
train_b = d < CAL_END
test_m  = (d >= CAL_END) & (d <= TEST_END)
print(f"train A: {train_a.sum():,}  calibration: {cal_m.sum():,}  "
      f"train B: {train_b.sum():,}  holdout: {test_m.sum():,}")

import os
HALF_LIFE = float(os.environ.get("HALF_LIFE_YEARS", "2"))  # 0 = equal weights

PARAMS = dict(objective="regression", learning_rate=0.05, n_estimators=1500, num_leaves=63,
              min_child_samples=30, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
              reg_lambda=1.0, random_state=42, verbose=-1)

def fit(mask):
    m = lgb.LGBMRegressor(**PARAMS)
    w = None
    if HALF_LIFE > 0:  # recent sales count more: weight halves every HALF_LIFE years
        age_years = (d[mask].max() - d[mask]).dt.days / 365.25
        w = 0.5 ** (age_years / HALF_LIFE)
    m.fit(df.loc[mask, FEATURES], y[mask], sample_weight=w)
    return m

def predict_value(model, mask):
    return np.exp(model.predict(df.loc[mask, FEATURES]) + np.log(df.loc[mask, "ref_idx"]))

# ---------- 3) Model A -> calibration errors -> 80% range per value band ----------
print("Training model A (for calibration) ...")
model_a = fit(train_a)
cal = df.loc[cal_m, ["sale_price"]].copy()
cal["pred"] = predict_value(model_a, cal_m)
cal["resid"] = np.log(cal["sale_price"]) - np.log(cal["pred"])     # actual vs predicted, log scale
cal["band"] = pd.cut(cal["pred"], BINS, labels=LABELS)
cal_err = np.exp(-cal["resid"]) - 1   # estimate / price - 1
print(f"CALIBRATION (model A, half-life={HALF_LIFE}): median abs err {np.median(np.abs(cal_err)):.2%}, "
      f"median signed err {np.median(cal_err):+.2%}")
q = cal.groupby("band", observed=True)["resid"].quantile([0.10, 0.50, 0.90]).unstack()
q.columns = ["q_lo", "q_mid", "q_hi"]   # q_mid = typical bias per band
print("\nCalibrated range per band (multiplier on the estimate):")
print(np.exp(q).round(3).to_string())

# ---------- 4) Model B (all data before holdout) -> holdout predictions ----------
print("\nTraining model B (final) ...")
model_b = fit(train_b)
test = df.loc[test_m, ["pin", "sale_date", "sale_price", "area"]].copy()
test["raw_value"] = predict_value(model_b, test_m)
test["band"] = pd.cut(test["raw_value"], BINS, labels=LABELS)
test = test.merge(q, left_on="band", right_index=True, how="left")
BIAS_CORRECT = os.environ.get("BIAS_CORRECT", "1") == "1"
test["est_value"] = test["raw_value"] * (np.exp(test["q_mid"]) if BIAS_CORRECT else 1.0)
test["est_low"]   = test["raw_value"] * np.exp(test["q_lo"])     # range unchanged: same quantiles
test["est_high"]  = test["raw_value"] * np.exp(test["q_hi"])
test = test.drop_duplicates(["pin", "sale_date"])

con.register("gbm_tmp", test[["pin", "sale_date", "sale_price", "area", "est_value", "est_low", "est_high"]])
con.execute("CREATE OR REPLACE TABLE gbm_estimates AS SELECT * FROM gbm_tmp")

# ---------- 5) Head-to-head with comps on the same homes ----------
comps = con.sql("SELECT pin, sale_date, n_comps, est_value, est_low, est_high FROM comp_estimates").df()
comps["sale_date"] = pd.to_datetime(comps["sale_date"])
comps = comps.drop_duplicates(["pin", "sale_date"])
both = test.merge(comps, on=["pin", "sale_date"], suffixes=("_gbm", "_comps"))
common = both[both["n_comps"] >= 3]

def metrics(price, est, low, high):
    e = est / price - 1
    a = np.abs(e)
    return {"n": len(price), "median_abs_pct_err": np.median(a), "median_signed_pct_err": np.median(e),
            "within_5pct": (a <= 0.05).mean(), "within_10pct": (a <= 0.10).mean(),
            "interval_80_coverage": ((price >= low) & (price <= high)).mean()}

MODELS = {"Comps baseline": "comps", "Gradient boosting": "gbm"}
overall = pd.DataFrame({
    name: metrics(common["sale_price"], common[f"est_value_{s}"], common[f"est_low_{s}"], common[f"est_high_{s}"])
    for name, s in MODELS.items()}).T
overall.loc["Gradient boosting (all holdout homes)"] = metrics(
    test["sale_price"], test["est_value"], test["est_low"], test["est_high"])

rows = []
for name, s in MODELS.items():
    band = pd.cut(common[f"est_value_{s}"], BINS, labels=LABELS)      # each model's own estimate
    for lab, g in common.groupby(band, observed=True):
        rows.append({"model": name, "band": lab,
                     **metrics(g["sale_price"], g[f"est_value_{s}"], g[f"est_low_{s}"], g[f"est_high_{s}"])})
by_band = pd.DataFrame(rows)

imp = pd.Series(model_b.booster_.feature_importance("gain"), index=FEATURES)
imp = (imp / imp.sum()).sort_values(ascending=False)

def md(table, index_name):
    cols = list(table.columns)
    out = ["| " + " | ".join([index_name] + [str(c) for c in cols]) + " |", "|" + "---|" * (len(cols) + 1)]
    for idx, row in table.iterrows():
        cells = [f"{int(row[c]):,}" if c == "n" else f"{row[c]:.1%}" for c in cols]
        out.append("| " + " | ".join([str(idx)] + cells) + " |")
    return "\n".join(out)

wide = by_band.pivot(index="band", columns="model",
                     values=["median_abs_pct_err", "median_signed_pct_err", "interval_80_coverage"])
wide = wide.reindex([l for l in LABELS if l in wide.index])
wide.columns = [f"{m} ({'comps' if mdl.startswith('Comps') else 'GBM'})" for m, mdl in wide.columns]

report = [
    "# Gradient boosting vs. comps: held-out results (Apr 1 - Sep 30, 2026)",
    f"\nCompared on the {len(common):,} holdout homes both models could value. "
    "Signed error > 0 = overvalued. Ranges calibrated on Oct 2025 - Mar 2026 by estimated-value band.\n",
    "## Overall", md(overall, "model"),
    "\n## By estimated value band (each model banded by its own estimate)", md(wide, "band"),
    "\n## Top features (share of total gain)",
    "\n".join(f"- {f}: {v:.1%}" for f, v in imp.head(10).items()),
]
Path("reports/gbm_vs_comps.md").write_text("\n".join(report) + "\n")
print("\n" + "\n".join(report))

# ---------- 6) Chart: error and range coverage by band, comps vs GBM ----------
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
COL = {"Gradient boosting": "#257de0", "Comps baseline": "#f47230"}
plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2})
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)
panels = [("median_abs_pct_err", "A. Typical error (median absolute % error)\nLower is better"),
          ("interval_80_coverage", "B. How often the sale price fell inside the 80% range\nCloser to 80% is better")]
bands = [l for l in LABELS if l in set(by_band["band"])]
ypos = {b: i for i, b in enumerate(bands)}
for ax, (metric, title) in zip(axes, panels):
    p = by_band.pivot(index="band", columns="model", values=metric).reindex(bands) * 100
    for b in bands:
        ax.hlines(ypos[b], p.loc[b].min(), p.loc[b].max(), color=GRID, lw=3, zorder=1)
    for name, color in COL.items():
        ax.scatter(p[name], [ypos[b] for b in bands], s=80, color=color, edgecolor="white",
                   linewidth=2, zorder=3, label=name)
    for b in bands:
        val = p.loc[b, "Gradient boosting"]
        ax.annotate(f"{val:.1f}%", (val, ypos[b]), xytext=(0, 10), textcoords="offset points",
                    ha="center", fontsize=9, color=TEXT)
    if metric == "interval_80_coverage":
        ax.axvline(80, color=TEXT2, lw=1, ls="--")
        ax.text(80.5, len(bands) - 0.5, "80% target", color=TEXT2, fontsize=9, va="top")
    ax.set_yticks(range(len(bands)), bands)
    ax.set_xlabel("%")
    ax.set_title(title, loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
axes[0].invert_yaxis()
axes[0].legend(frameon=False, loc="lower right")
g, c = overall.loc["Gradient boosting"], overall.loc["Comps baseline"]
fig.suptitle(f"Held-out sales Apr-Sep 2026 (n={len(common):,}): median error {c.median_abs_pct_err:.1%} (comps) "
             f"vs {g.median_abs_pct_err:.1%} (GBM); 80% range coverage {c.interval_80_coverage:.0%} vs "
             f"{g.interval_80_coverage:.0%}", x=0.01, ha="left", fontsize=12, color=TEXT)
fig.tight_layout()
fig.savefig("reports/figures/gbm_vs_comps.png", dpi=160)
print("\nSaved reports/figures/gbm_vs_comps.png")
