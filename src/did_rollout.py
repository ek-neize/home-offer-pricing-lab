"""Lesson 5b: staggered rollout across markets, estimated with difference-in-differences.
Everything here is SIMULATED so the true effect is known and we can check whether each method recovers it.
Outcome: contribution per eligible offer, per market per month ($).
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.lines
import matplotlib.ticker

# ---------- Design (ASSUMPTIONS, stated) ----------
N_MARKETS, N_MONTHS = 40, 30
COHORTS = {8: 8, 12: 8, 16: 8, 20: 8}       # launch month -> number of markets; remaining 8 never treated
OFFERS_PER_CELL = 1500                      # eligible offers per market per month
EFFECT_MAX, RAMP_MONTHS = 800, 6            # true effect ($/offer) ramps up over the first 6 months
REPS, BOOT, SEED = 300, 300, 2026

# Per-offer noise from the power analysis inputs (realised outcome = contribution if accepted, else 0)
d = np.load("data/processed/sim_per_home.npz")
pb, cb = d["prob_base"], d["contrib_base"]
SD_OFFER = float(np.sqrt((pb * cb ** 2).mean() - (pb * cb).mean() ** 2))
SD_CELL = SD_OFFER / np.sqrt(OFFERS_PER_CELL)

G = np.full(N_MARKETS, np.inf)               # launch month per market (inf = never treated)
i = 0
for g, k in COHORTS.items():
    G[i:i + k] = g
    i += k
months = np.arange(N_MONTHS)
E = months[None, :] - G[:, None]             # event time (months since launch)
TREATED = E >= 0

def true_effect(e):
    return np.where(e >= 0, EFFECT_MAX * np.minimum(1, (e + 1) / RAMP_MONTHS), 0.0)

SCENARIOS = {
    "1. Parallel trends hold": "clean",
    "2. Early adopters were already improving": "pretrend",
    "3. Local downturn hits a cohort at launch": "shock",
}

def simulate(kind, rng):
    alpha = rng.normal(2500, 600, N_MARKETS)[:, None]                       # market level
    season = 400 * np.sin(2 * np.pi * months / 12)
    drift = np.cumsum(rng.normal(0, 80, N_MONTHS))
    y = alpha + (season + drift)[None, :] + true_effect(E) + rng.normal(0, SD_CELL, (N_MARKETS, N_MONTHS))
    if kind == "pretrend":   # markets chosen to launch first were on an upward trend all along
        y[G == 8] += 120 * months[None, :]
    if kind == "shock":      # a local resale downturn starts in the month-12 cohort exactly at launch
        y[np.ix_(G == 12, months >= 12)] -= 1500
    return y

# ---------- Estimators ----------
def att_gt(y, groups):
    """Group-time effects (Callaway-Sant'Anna style): each cohort vs. not-yet/never-treated markets,
    differenced from the month before launch. Returns {(g, t): estimate}."""
    out = {}
    for g in sorted(set(groups[np.isfinite(groups)])):
        g = int(g)
        base, tr = g - 1, groups == g
        for t in range(N_MONTHS):
            if t == base:
                continue
            ctrl = groups > max(t, base)
            if ctrl.sum() == 0 or tr.sum() == 0:
                continue
            out[(g, t)] = (y[tr, t] - y[tr, base]).mean() - (y[ctrl, t] - y[ctrl, base]).mean()
    return out

def summarize_cs(att):
    post = {k: v for k, v in att.items() if k[1] >= k[0]}
    overall = np.mean(list(post.values()))
    truth = np.mean([true_effect(np.array(t - g)) for g, t in post])
    es = {}
    for (g, t), v in att.items():
        es.setdefault(t - g, []).append(v)
    es = {e: np.mean(v) for e, v in sorted(es.items())}
    leads = {}
    for (g, t), v in att.items():
        if -6 <= t - g <= -2:
            leads.setdefault(g, []).append(v)
    pre = max(abs(np.mean(v)) for v in leads.values())   # worst cohort, so one bad cohort can't hide
    return overall, truth, es, pre

def twfe(y):
    """Two-way fixed effects: y = market FE + month FE + beta * treated (balanced panel, double-demeaned)."""
    def dd(a):
        return a - a.mean(1, keepdims=True) - a.mean(0, keepdims=True) + a.mean()
    dy, dt = dd(y), dd(TREATED.astype(float))
    return (dt * dy).sum() / (dt ** 2).sum()

# ---------- 1) Repeated simulations: bias and pre-trend detection ----------
rng = np.random.default_rng(SEED)
rows, panels = [], {}
for name, kind in SCENARIOS.items():
    panels[name] = []
    for r in range(REPS):
        y = simulate(kind, rng)
        panels[name].append(y)
        overall, truth, es, pre = summarize_cs(att_gt(y, G))
        rows.append({"scenario": name, "truth": truth, "cs": overall, "twfe": twfe(y), "pretrend": pre})
sims = pd.DataFrame(rows)
threshold = np.percentile(sims.loc[sims["scenario"] == list(SCENARIOS)[0], "pretrend"], 95)

summary = sims.groupby("scenario", sort=False).apply(lambda s: pd.Series({
    "true ATT": s["truth"].mean(),
    "staggered DiD (mean)": s["cs"].mean(),
    "staggered DiD bias": s["cs"].mean() - s["truth"].mean(),
    "staggered DiD RMSE": np.sqrt(((s["cs"] - s["truth"]) ** 2).mean()),
    "naive TWFE (mean)": s["twfe"].mean(),
    "naive TWFE bias": s["twfe"].mean() - s["truth"].mean(),
    "pre-trend flagged": (s["pretrend"] > threshold).mean(),
}), include_groups=False)

# ---------- 2) Displayed run = the median rollout of each scenario (not a lucky or unlucky one) ----------
display = {}
rng_d = np.random.default_rng(SEED + 100)
for name, kind in SCENARIOS.items():
    est = sims.loc[sims["scenario"] == name, "cs"].to_numpy()
    y = panels[name][int(np.argmin(np.abs(est - np.median(est))))]
    overall, truth, es, pre = summarize_cs(att_gt(y, G))
    boot_es, boot_all = [], []
    for _ in range(BOOT):
        idx = np.concatenate([rng_d.choice(np.where(G == g)[0], (G == g).sum(), replace=True)
                              for g in np.unique(G)])
        o, _, e_b, _ = summarize_cs(att_gt(y[idx], G[idx]))
        boot_all.append(o)
        boot_es.append(e_b)
    es_df = pd.DataFrame(boot_es)
    display[name] = dict(es=es, lo=es_df.quantile(0.025), hi=es_df.quantile(0.975), overall=overall,
                         ci=np.percentile(boot_all, [2.5, 97.5]), truth=truth, twfe=twfe(y), pre=pre)

# ---------- 3) Report ----------
def money(v):
    return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"
lines = ["| scenario | " + " | ".join(summary.columns) + " |", "|" + "---|" * (len(summary.columns) + 1)]
for name, r in summary.iterrows():
    cells = [f"{r[c]:.0%}" if c == "pre-trend flagged" else money(r[c]) for c in summary.columns]
    lines.append(f"| {name} | " + " | ".join(cells) + " |")
disp_lines = ["| scenario | estimate | 95% CI | true ATT | naive TWFE |", "|---|---|---|---|---|"]
for name, v in display.items():
    disp_lines.append(f"| {name} | {money(v['overall'])} | {money(v['ci'][0])} to {money(v['ci'][1])} | "
                      f"{money(v['truth'])} | {money(v['twfe'])} |")
report = "\n".join([
    "# Staggered rollout: does difference-in-differences recover the known effect? (SIMULATED)",
    f"\n{N_MARKETS} markets x {N_MONTHS} months. Launch cohorts (month: markets): {COHORTS}; "
    f"{N_MARKETS - sum(COHORTS.values())} never treated. True effect ramps to ${EFFECT_MAX}/offer over "
    f"{RAMP_MONTHS} months. Cell noise SD ${SD_CELL:,.0f} ({OFFERS_PER_CELL:,} offers/market-month, "
    f"per-offer SD ${SD_OFFER:,.0f}).",
    "\nStaggered DiD = each launch cohort compared with not-yet-treated and never-treated markets, "
    "differenced from the month before launch, then averaged. Naive TWFE = one regression with market "
    "and month fixed effects.",
    f"\n## Across {REPS} simulated rollouts per scenario", "\n".join(lines),
    f"\nPre-trend flag: for any launch cohort, the average pre-launch estimate (months -6 to -2) is beyond "
    f"{money(threshold)}, the 95th percentile under parallel trends (so ~5% false alarms in scenario 1 by construction).",
    "\n## Median rollout per scenario (shown in the chart)", "\n".join(disp_lines),
])
Path("reports/did_rollout.md").write_text(report + "\n")
print(report)

# ---------- 4) Chart: event studies ----------
TEXT, TEXT2, GRID, BLUE = "#191919", "#666666", "#e5e5e5", "#257de0"
plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2})
fig, axes = plt.subplots(1, 3, figsize=(16, 5.4), sharey=True, layout="constrained")
ev = np.arange(-8, 13)
for ax, (name, v) in zip(axes, display.items()):
    es = pd.Series(v["es"]).reindex(ev)
    lo, hi = v["lo"].reindex(ev), v["hi"].reindex(ev)
    ax.axhline(0, color=TEXT2, lw=1)
    ax.axvline(-0.5, color=TEXT2, lw=1, ls=":")
    ax.plot(ev, true_effect(ev), color=TEXT, lw=1.5, ls="--", zorder=2)
    ax.vlines(ev, lo, hi, color=BLUE, lw=2, alpha=0.5, zorder=2)
    ax.scatter(ev, es, s=40, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    ax.set_title(f"{name}\nEstimate {money(v['overall'])} vs true {money(v['truth'])}; "
                 f"naive TWFE {money(v['twfe'])}", loc="left", fontsize=10)
    ax.set_xticks(range(-8, 13, 2))
    ax.set_xlabel("Months since launch")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
axes[0].set_ylabel("Effect on contribution per offer ($)")
axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: money(x)))
handles = [matplotlib.lines.Line2D([], [], color=BLUE, marker="o", lw=2, alpha=0.8,
                                   label="Staggered DiD estimate, 95% CI"),
           matplotlib.lines.Line2D([], [], color=TEXT, lw=1.5, ls="--", label="True effect (known)")]
axes[0].legend(handles=handles, frameon=False, loc="upper left")
fig.suptitle("SIMULATED staggered rollout across 40 markets: event-study estimates vs. the known effect "
             "(median of 300 rollouts per scenario; left of dotted line = before launch, should be ~0)", x=0.01, ha="left", fontsize=12, color=TEXT)
Path("reports/figures").mkdir(parents=True, exist_ok=True)
fig.savefig("reports/figures/did_rollout.png", dpi=160)
print("\nSaved reports/figures/did_rollout.png")
