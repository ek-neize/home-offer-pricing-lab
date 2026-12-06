"""Run the comps baseline, evaluate it on held-out sales, and chart where it over/undervalues."""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

MIN_COMPS = 3
con = duckdb.connect("lab.duckdb")
for stmt in Path("sql/02_comps_baseline.sql").read_text().split(";"):
    if stmt.strip():
        con.execute(stmt)

df = con.sql("SELECT * FROM comp_estimates").df()
df["valued"] = df["n_comps"] >= MIN_COMPS
v = df[df["valued"]].copy()
v["pct_err"] = v["est_value"] / v["sale_price"] - 1          # > 0 = overvalued
v["abs_err"] = v["pct_err"].abs()
v["in_interval"] = (v["sale_price"] >= v["est_low"]) & (v["sale_price"] <= v["est_high"])

COLS = ["pct_err", "abs_err", "in_interval"]
def summarize(g):
    return pd.Series({
        "n": len(g),
        "median_abs_pct_err": g["abs_err"].median(),
        "median_signed_pct_err": g["pct_err"].median(),
        "within_5pct": (g["abs_err"] <= 0.05).mean(),
        "within_10pct": (g["abs_err"] <= 0.10).mean(),
        "interval_80_coverage": g["in_interval"].mean(),
    })

# Bands use the ESTIMATE (known at offer time), not the sale price
bins = [0, 600e3, 800e3, 1e6, 1.5e6, 2e6, np.inf]
labels = ["<$600k", "$600-800k", "$800k-1M", "$1-1.5M", "$1.5-2M", "$2M+"]
v["band"] = pd.cut(v["est_value"], bins=bins, labels=labels)

overall = summarize(v).to_frame("all held-out sales").T
by_band = v.groupby("band", observed=True)[COLS].apply(summarize)
by_area = v.groupby("area")[COLS].apply(summarize)
by_area = by_area[by_area["n"] >= 50]

def md(table, index_name):
    cols = list(table.columns)
    out = ["| " + " | ".join([index_name] + cols) + " |", "|" + "---|" * (len(cols) + 1)]
    for idx, row in table.iterrows():
        cells = [f"{int(row[c]):,}" if c == "n" else f"{row[c]:.1%}" for c in cols]
        out.append("| " + " | ".join([str(idx)] + cells) + " |")
    return "\n".join(out)

coverage = df["valued"].mean()
report = [
    "# Comparable-sales baseline: held-out results (Apr 1 - Sep 30, 2026)",
    f"\nHeld-out sales: {len(df):,}. Valued (>= {MIN_COMPS} comps): {len(v):,} (**coverage {coverage:.1%}**).",
    "Signed error > 0 means the estimate was above the sale price (overvalued).\n",
    "## Overall", md(overall, "set"),
    "\n## By estimated value band", md(by_band, "band"),
    "\n## Areas with largest bias (>= 50 sales)",
    md(pd.concat([by_area.nsmallest(5, "median_signed_pct_err"),
                  by_area.nlargest(5, "median_signed_pct_err")]), "area"),
]
Path("reports/comps_baseline_metrics.md").write_text("\n".join(report) + "\n")
print("\n".join(report))

# ---------- Chart ----------
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
BLUE, RED = "#257de0", "#ec4647"          # diverging poles: under / over
plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2})
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1, 1.15]})

# A. error by estimated value band
q = v.groupby("band", observed=True)["pct_err"].quantile([0.25, 0.5, 0.75]).unstack() * 100
n_band = v.groupby("band", observed=True).size()
x = np.arange(len(q))
ax1.axhline(0, color=TEXT2, lw=1)
ax1.vlines(x, q[0.25], q[0.75], color=BLUE, lw=2)
ax1.scatter(x, q[0.5], s=70, color=BLUE, edgecolor="white", linewidth=2, zorder=3)
for xi, med in zip(x, q[0.5]):
    ax1.annotate(f"{med:+.1f}%", (xi, med), xytext=(8, 0), textcoords="offset points",
                 va="center", fontsize=9, color=TEXT)
ax1.set_xticks(x, [f"{b}\nn={n:,}" for b, n in zip(q.index, n_band)])
ax1.set_ylabel("Estimate vs. sale price (%)")
ax1.set_title("A. Error by estimated value band\nDot = median, line = middle 50% of errors",
              loc="left", fontsize=11)
ax1.text(0.01, 0.98, "Above 0 = overvalued", transform=ax1.transAxes, va="top", color=TEXT2, fontsize=9)
ax1.text(0.01, 0.02, "Below 0 = undervalued", transform=ax1.transAxes, va="bottom", color=TEXT2, fontsize=9)

# B. areas with the largest median bias
a = by_area.sort_values("median_signed_pct_err")
sel = pd.concat([a.head(8), a.tail(8)]).drop_duplicates()
y = np.arange(len(sel))
vals = sel["median_signed_pct_err"] * 100
ax2.barh(y, vals, color=[RED if e > 0 else BLUE for e in vals], height=0.7)
ax2.axvline(0, color=TEXT2, lw=1)
ax2.set_yticks(y, [f"Area {int(i)}  (n={int(n):,})" for i, n in zip(sel.index, sel["n"])])
ax2.set_xlabel("Median estimate vs. sale price (%)")
ax2.set_title("B. Areas with the largest median bias (areas with 50+ held-out sales)",
              loc="left", fontsize=11)
ax2.legend(handles=[Patch(color=RED, label="Overvalued"), Patch(color=BLUE, label="Undervalued")],
           frameon=False, loc="lower right")

for ax in (ax1, ax2):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.grid(axis="y" if ax is ax1 else "x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)

fig.suptitle(f"Comparable-sales baseline on held-out King County sales, Apr-Sep 2026 "
             f"(n={len(v):,}, coverage {coverage:.0%})", x=0.01, ha="left", fontsize=13, color=TEXT)
fig.tight_layout()
fig.savefig("reports/figures/comps_bias.png", dpi=160)
print("\nSaved reports/figures/comps_bias.png")
