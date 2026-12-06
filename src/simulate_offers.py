"""Lesson 4: offer policy simulator.
REAL: valuation estimates, ranges and actual sale prices (holdout, Apr-Sep 2026).
SYNTHETIC: seller acceptance, holding time, renovation and resale outcomes (assumptions below).
"""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import matplotlib.lines

SEED = 7
BASE = dict(                     # ILLUSTRATIVE assumptions, not any company's actual figures
    service_fee=0.05,            # deducted from the offer; seller receives offer x (1 - fee)
    seller_alt_cost=0.09,        # seller's all-in cost of a traditional sale: agent, repairs, prep,
                                 # showings, double move, carrying two homes (why sellers value certainty)
    seller_noise_sd=0.04,        # how far a seller's own value belief strays from true value
    accept_alpha=0.0,            # acceptance log-odds when our cash equals their outside option
    accept_beta=25.0,            # price sensitivity of acceptance
    hold_days_median=90, hold_days_sigma=0.5,
    hold_cost_annual=0.08,       # financing, tax, insurance, utilities (% of cash paid per year)
    reno_mean=0.02, reno_cv=0.8,   # renovation as share of value
    resale_noise_sd=0.03,        # resale price luck
    resale_shock=0.0,            # market move during holding
    sell_cost=0.04,              # commissions and closing on resale (scale buyer, lower than a typical seller)
)
SCENARIOS = {
    "Base case": {},
    "Resale values 5% lower": {"resale_shock": -0.05},
    "Holding time doubled": {"hold_days_median": 180},
    "Price-sensitive sellers": {"accept_beta": 50.0},
    "Better-informed sellers": {"seller_noise_sd": 0.01},
    "Downturn: -5% resale + 2x holding": {"resale_shock": -0.05, "hold_days_median": 180},
}

# ---------- 1) Eligible homes: holdout homes valued by both methods ----------
con = duckdb.connect("lab.duckdb", read_only=True)
h = con.sql("""
SELECT g.pin, g.sale_date, g.sale_price AS true_value, g.est_value, g.est_low, c.est_value AS comps_value
FROM gbm_estimates g
JOIN comp_estimates c ON c.pin = g.pin AND c.sale_date = g.sale_date
WHERE c.n_comps >= 3
""").df().drop_duplicates(["pin", "sale_date"]).reset_index(drop=True)
n = len(h)
est, true = h["est_value"].to_numpy(), h["true_value"].to_numpy()

# ---------- 2) Uncertainty score, and a check that it predicts error ----------
h["band_downside"] = 1 - h["est_low"] / h["est_value"]
h["disagreement"] = np.abs(np.log(h["est_value"] / h["comps_value"]))
h["uncertainty"] = h["band_downside"] + h["disagreement"]
u_c = (h["uncertainty"] - h["uncertainty"].mean()).to_numpy()

h["err"] = h["est_value"] / h["true_value"] - 1
h["u_quintile"] = pd.qcut(h["uncertainty"], 5, labels=["Q1 (most certain)", "Q2", "Q3", "Q4", "Q5 (least certain)"])
check = h.groupby("u_quintile", observed=True).agg(
    n=("err", "size"),
    median_abs_err=("err", lambda e: np.median(np.abs(e))),
    share_overvalued_5pct=("err", lambda e: (e > 0.05).mean()))
check.index.name = "uncertainty quintile"

# ---------- 3) One set of random draws, reused everywhere (common random numbers) ----------
rng = np.random.default_rng(SEED)
Z = {k: rng.standard_normal(n) for k in ["seller", "hold", "reno", "resale"]}

def world(p):
    s_reno = np.sqrt(np.log(1 + p["reno_cv"] ** 2))
    return dict(
        seller_value=true * np.exp(p["seller_noise_sd"] * Z["seller"]),
        hold_days=p["hold_days_median"] * np.exp(p["hold_days_sigma"] * Z["hold"]),
        reno=true * p["reno_mean"] * np.exp(s_reno * Z["reno"] - s_reno ** 2 / 2),
        resale=true * (1 + p["resale_shock"]) * np.exp(p["resale_noise_sd"] * Z["resale"]),
    )

def evaluate(d0, lam, p, w):
    mult = np.clip(1 - d0 - lam * u_c, 0.6, 1.05)
    cash = est * mult * (1 - p["service_fee"])
    outside = w["seller_value"] * (1 - p["seller_alt_cost"])
    prob = 1 / (1 + np.exp(-(p["accept_alpha"] + p["accept_beta"] * (cash / outside - 1))))
    hold_cost = cash * p["hold_cost_annual"] * w["hold_days"] / 365
    contrib = w["resale"] * (1 - p["sell_cost"]) - cash - w["reno"] - hold_cost
    return prob, contrib, cash, w["reno"]

def summarize(prob, contrib, cash, reno):
    exp_c = prob * contrib
    return {
        "acceptance_rate": prob.mean(),
        "contribution_per_offer": exp_c.mean(),
        "contribution_per_purchase": exp_c.sum() / prob.sum(),
        "margin_on_purchase": exp_c.sum() / (prob * cash).sum(),
        "loss_share": (prob * (contrib < 0)).sum() / prob.sum(),
        "capital_per_1000_offers_musd": (prob * (cash + reno)).mean() * 1000 / 1e6,
    }

# ---------- 4) Sweep both policies in the base case ----------
w0 = world(BASE)
rows = []
for lam in [0.0, 0.5, 1.0, 1.5]:
    for d0 in np.round(np.arange(0.0, 0.305, 0.005), 3):
        rows.append({"lam": lam, "d0": d0, **summarize(*evaluate(d0, lam, BASE, w0))})
sweep = pd.DataFrame(rows)

best = sweep.loc[sweep.groupby("lam")["contribution_per_offer"].idxmax()].set_index("lam")
base_pt = best.loc[0.0]
adj_lam = best.drop(index=0.0)["contribution_per_offer"].idxmax()
adj_pt = best.loc[adj_lam]

# "More competitive": highest acceptance on the adjusted policy that still earns >= the baseline optimum
adj_curve = sweep[sweep["lam"] == adj_lam]
ok = adj_curve[adj_curve["contribution_per_offer"] >= base_pt["contribution_per_offer"]]
competitive = ok.loc[ok["acceptance_rate"].idxmax()] if len(ok) else None

# ---------- 5) Is the improvement bigger than noise? Bootstrap over homes ----------
def per_home(d0, lam, p, w):
    prob, contrib, _, _ = evaluate(d0, lam, p, w)
    return prob * contrib
e_base = per_home(base_pt["d0"], 0.0, BASE, w0)
e_adj = per_home(adj_pt["d0"], adj_lam, BASE, w0)
boot_rng = np.random.default_rng(SEED + 1)
diffs = np.array([(e_adj[i] - e_base[i]).mean() for i in
                  (boot_rng.integers(0, n, n) for _ in range(1000))])
ci_lo, ci_hi = np.percentile(diffs, [2.5, 97.5])

# ---------- 6) Stress tests: policies fixed at base-case settings, world changes ----------
stress_rows = []
for name, mods in SCENARIOS.items():
    p = {**BASE, **mods}
    w = world(p)
    for label, d0, lam in [("Baseline", base_pt["d0"], 0.0), ("Uncertainty-adjusted", adj_pt["d0"], adj_lam)]:
        stress_rows.append({"scenario": name, "policy": label, **summarize(*evaluate(d0, lam, p, w))})
stress = pd.DataFrame(stress_rows)

# ---------- 7) Report ----------
FMT = {"acceptance_rate": "{:.1%}", "contribution_per_offer": "${:,.0f}", "contribution_per_purchase": "${:,.0f}",
       "margin_on_purchase": "{:.2%}", "loss_share": "{:.1%}", "capital_per_1000_offers_musd": "${:,.0f}M",
       "d0": "{:.3f}", "lam": "{:.1f}", "n": "{:,.0f}", "median_abs_err": "{:.1%}", "share_overvalued_5pct": "{:.1%}"}
def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join([df.index.name or ""] + cols) + " |", "|" + "---|" * (len(cols) + 1)]
    for idx, r in df.iterrows():
        out.append("| " + " | ".join([str(idx)] + [FMT.get(c, "{}").format(r[c]) for c in cols]) + " |")
    return "\n".join(out)

ops = pd.DataFrame([base_pt, adj_pt], index=["Baseline (best d)", f"Uncertainty-adjusted (best d, lambda={adj_lam})"])
if competitive is not None:
    ops.loc["Uncertainty-adjusted, most competitive at >= baseline contribution"] = competitive
ops.index.name = "operating point"
stress_tbl = stress.pivot(index="scenario", columns="policy", values=["contribution_per_offer", "loss_share", "acceptance_rate"])
stress_tbl = stress_tbl.reindex(list(SCENARIOS))
stress_tbl.columns = [f"{m} ({pol})" for m, pol in stress_tbl.columns]
for c in stress_tbl.columns:
    FMT[c] = FMT[c.split(" (")[0]]
stress_tbl.index.name = "scenario"

report = [
    "# Offer policy simulation (SIMULATED seller behaviour and costs on REAL valuation errors)",
    f"\nEligible offers: {n:,} holdout homes (Apr-Sep 2026) valued by both GBM and comps.",
    "Valuation errors are real; acceptance, holding, renovation and resale are synthetic and illustrative.\n",
    "## Assumptions", "\n".join(f"- {k}: {v}" for k, v in BASE.items()),
    "\n## Does the uncertainty score predict valuation error?", md(check),
    "\n## Operating points (base case)", md(ops),
    f"\nUplift in contribution per eligible offer (adjusted - baseline): **${(e_adj - e_base).mean():,.0f}** "
    f"(95% bootstrap CI ${ci_lo:,.0f} to ${ci_hi:,.0f}).",
    "\n## Stress tests (policies fixed at base-case settings)", md(stress_tbl),
]
Path("reports/offer_policy_simulation.md").write_text("\n".join(report) + "\n")
print("\n".join(report))

# ---------- 8) Chart ----------
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
COL = {"Baseline": "#f47230", "Uncertainty-adjusted": "#257de0"}
plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2})
def usd(v):
    return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"
dollar_fmt = matplotlib.ticker.FuncFormatter(lambda v, _: usd(v))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1, 1.15]},
                               layout="constrained")

# A. trade-off curves; operating points listed in a text box instead of floating labels
box_lines = []
for i, (label, lam, pt) in enumerate([("Baseline", 0.0, base_pt), ("Uncertainty-adjusted", adj_lam, adj_pt)], 1):
    c = sweep[sweep["lam"] == lam]
    ax1.plot(c["acceptance_rate"] * 100, c["contribution_per_offer"], color=COL[label], lw=2)
    ax1.scatter(pt["acceptance_rate"] * 100, pt["contribution_per_offer"], s=90, color=COL[label],
                edgecolor="white", linewidth=2, zorder=3)
    box_lines.append(f"{label}" + ("" if lam == 0 else f" (lambda={lam})") +
                     f"\n  best discount {pt['d0']:.3f}: {pt['acceptance_rate']:.1%} accept, "
                     f"{usd(pt['contribution_per_offer'])} per offer")
peak = max(base_pt["contribution_per_offer"], adj_pt["contribution_per_offer"])
if peak > 0:                                   # zoom on the useful region; deep-loss tails run off the bottom
    ax1.set_ylim(-1.6 * peak, 1.35 * peak)
    on_screen = sweep[sweep["contribution_per_offer"] >= -1.6 * peak]["acceptance_rate"]
    ax1.set_xlim(0, on_screen.max() * 100 * 1.03)
ax1.text(0.03, 0.04, "Dots = best operating point\n\n" + "\n".join(box_lines), transform=ax1.transAxes,
         ha="left", va="bottom", fontsize=9, color=TEXT,
         bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor=GRID))
ax1.axhline(0, color=TEXT2, lw=1)
ax1.yaxis.set_major_formatter(dollar_fmt)
ax1.set_xlabel("Acceptance rate (%)  ->  more competitive offers")
ax1.set_ylabel("Expected contribution per eligible offer")
ax1.set_title("A. Trade-off curve: each point on a line is one discount level", loc="left", fontsize=11, pad=10)

# B. stress tests; value labels placed outside each dumbbell so they never sit on a dot
scen = list(SCENARIOS)
yy = {s: i for i, s in enumerate(scen)}
sp = stress.pivot(index="scenario", columns="policy", values="contribution_per_offer").reindex(scen)
span = sp.max().max() - sp.min().min()
for s in scen:
    lo_pol, hi_pol = sp.loc[s].idxmin(), sp.loc[s].idxmax()
    ax2.hlines(yy[s], sp.loc[s, lo_pol], sp.loc[s, hi_pol], color=GRID, lw=3, zorder=1)
    ax2.annotate(usd(sp.loc[s, lo_pol]), (sp.loc[s, lo_pol], yy[s]), xytext=(-9, 0),
                 textcoords="offset points", ha="right", va="center", fontsize=9, color=TEXT)
    ax2.annotate(usd(sp.loc[s, hi_pol]), (sp.loc[s, hi_pol], yy[s]), xytext=(9, 0),
                 textcoords="offset points", ha="left", va="center", fontsize=9, color=TEXT)
for label, color in COL.items():
    ax2.scatter(sp[label], [yy[s] for s in scen], s=80, color=color, edgecolor="white", linewidth=2, zorder=3)
ax2.set_xlim(sp.min().min() - 0.22 * span, sp.max().max() + 0.22 * span)   # room for the labels
ax2.axvline(0, color=TEXT2, lw=1)
ax2.set_yticks(range(len(scen)), scen)
ax2.set_ylim(len(scen) - 0.5, -0.5)
ax2.xaxis.set_major_formatter(dollar_fmt)
ax2.set_xlabel("Expected contribution per eligible offer")
ax2.set_title("B. Stress tests (policies fixed at base-case settings)", loc="left", fontsize=11, pad=10)

for ax in (ax1, ax2):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)

handles = [matplotlib.lines.Line2D([], [], color=COL[k], marker="o", lw=2, markersize=8, label=k) for k in COL]
ax1.legend(handles=handles, loc="upper right", frameon=False)   # same colours in both panels
fig.suptitle(f"SIMULATED offer policies on real valuation errors ({n:,} King County homes, Apr-Sep 2026)\n"
             "Seller behaviour and costs are synthetic assumptions", x=0.01, ha="left",
             fontsize=12, color=TEXT, linespacing=1.4)
fig.savefig("reports/figures/offer_policy_simulation.png", dpi=160)
print("\nSaved reports/figures/offer_policy_simulation.png")

# ---------- 9) Save per-home results for the experiment design (Lesson 5) ----------
Path("data/processed").mkdir(parents=True, exist_ok=True)
prob_b, contrib_b, _, _ = evaluate(base_pt["d0"], 0.0, BASE, w0)
prob_a, contrib_a, _, _ = evaluate(adj_pt["d0"], adj_lam, BASE, w0)
np.savez("data/processed/sim_per_home.npz",
         prob_base=prob_b, contrib_base=contrib_b, prob_adj=prob_a, contrib_adj=contrib_a,
         est_value=est, hold_days_median=BASE["hold_days_median"], hold_days_sigma=BASE["hold_days_sigma"])
print("Saved data/processed/sim_per_home.npz")

# ---------- 10) Dashboard inputs: per-home results and a downside grid (Lesson 6) ----------
pd.DataFrame({
    "pin": h["pin"], "sale_date": h["sale_date"], "uncertainty": h["uncertainty"],
    "prob_base": prob_b, "exp_contrib_base": prob_b * contrib_b,
    "prob_adj": prob_a, "exp_contrib_adj": prob_a * contrib_a,
}).to_csv("data/processed/per_home.csv", index=False)

grid = []
for shock in np.round(np.arange(-0.10, 0.051, 0.01), 2):
    for hold_mult in [1.0, 1.5, 2.0, 3.0]:
        for beta in [15.0, 25.0, 35.0, 50.0]:
            p = {**BASE, "resale_shock": shock, "accept_beta": beta,
                 "hold_days_median": BASE["hold_days_median"] * hold_mult}
            w = world(p)
            for label, d0, lam in [("Baseline", base_pt["d0"], 0.0), ("Uncertainty-adjusted", adj_pt["d0"], adj_lam)]:
                grid.append({"resale_shock": shock, "hold_mult": hold_mult, "accept_beta": beta,
                             "policy": label, **summarize(*evaluate(d0, lam, p, w))})
pd.DataFrame(grid).to_csv("data/processed/downside_grid.csv", index=False)
print("Saved data/processed/per_home.csv and data/processed/downside_grid.csv")
