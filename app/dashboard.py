"""Home Offer Pricing & Experimentation Lab: decision dashboard.
Answers: Where should we pilot? How much downside should we tolerate? What evidence would make us stop?
Valuation accuracy and price trends are REAL (King County). Seller behaviour and costs are SIMULATED.
Run from the repo root:  streamlit run app/dashboard.py
"""
import json
from pathlib import Path
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

DATA = Path("data/processed")
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b3b3b3"
POLICY_COLORS = alt.Scale(domain=["Baseline", "Uncertainty-adjusted"], range=[ORANGE, BLUE])

st.set_page_config(page_title="Home Offer Pricing Lab", layout="wide")

@st.cache_data
def load():
    return (pd.read_csv(DATA / "area_scorecard.csv", dtype={"area": str}),
            pd.read_csv(DATA / "downside_grid.csv"),
            pd.read_csv(DATA / "county_index.csv", parse_dates=["month"]),
            json.loads((DATA / "summary.json").read_text()))

areas, grid, county, summary = load()

def break_even(policy, hold_mult, beta):
    """Resale-price change at which contribution per offer hits $0 (interpolated on the grid)."""
    g = grid[(grid["policy"] == policy) & (grid["hold_mult"] == hold_mult) & (grid["accept_beta"] == beta)]
    g = g.sort_values("resale_shock")
    x, y = g["resale_shock"].to_numpy(), g["contribution_per_offer"].to_numpy()
    if (y > 0).all():
        return -np.inf          # still profitable at the worst shock on the grid
    if (y < 0).all():
        return np.inf           # loses money even with the best shock on the grid
    return float(np.interp(0, y, x))

def pct(v, signed=False):
    if not np.isfinite(v):
        return "beyond grid"
    return f"{v:+.1%}" if signed else f"{v:.1%}"

def usd(v):
    return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"

base_be = break_even("Uncertainty-adjusted", 1.0, 25.0)

# ---------------- Header ----------------
st.title("Home Offer Pricing & Experimentation Lab")
st.caption("Can we make more competitive offers to home sellers while protecting resale margin and limiting "
           "downside risk?  **Valuation accuracy and price trends are real King County data (holdout Apr-Sep 2026). "
           "Seller acceptance, costs and resale outcomes are simulated assumptions.**")
k = st.columns(5)
k[0].metric("Valuation median error", f"{summary['valuation_median_abs_err']:.1%}",
            help="Gradient-boosted model vs. actual sale price, held-out sales")
k[1].metric("80% range coverage", f"{summary['range_coverage_80']:.1%}", help="Target 80%")
k[2].metric("Acceptance (simulated)", f"{summary['accept_adj']:.1%}",
            delta=f"{(summary['accept_adj'] - summary['accept_base']) * 100:+.1f} pp vs baseline")
k[3].metric("Contribution / offer (simulated)", usd(summary["contrib_adj"]),
            delta=f"{usd(summary['contrib_adj'] - summary['contrib_base'])} vs baseline")
k[4].metric("Break-even resale change", pct(base_be, signed=True),
            help="Resale-price move during holding at which the adjusted policy earns $0 per offer (base assumptions)")

# ---------------- Sidebar: pilot market rules ----------------
st.sidebar.header("Pilot market rules")
min_sales = st.sidebar.slider("Min. held-out sales in market", 20, 200, 60, 10)
max_err = st.sidebar.slider("Max. valuation median error", 0.04, 0.15, 0.08, 0.005, format="%.3f")
max_bias = st.sidebar.slider("Max. |valuation bias|", 0.01, 0.08, 0.03, 0.005, format="%.3f")
min_trend = st.sidebar.slider("Min. year-over-year price change", -0.10, 0.05,
                              float(np.clip(round(base_be, 3) if np.isfinite(base_be) else -0.03, -0.10, 0.05)),
                              0.005, format="%.3f",
                              help="Default = the break-even resale change: markets already falling faster are excluded")
n_pilot = st.sidebar.slider("Number of pilot markets", 1, 10, 5)

eligible = areas[(areas["holdout_sales"] >= min_sales) & (areas["median_abs_err"] <= max_err)
                 & (areas["median_bias"].abs() <= max_bias) & (areas["price_yoy"] >= min_trend)].copy()
eligible = eligible.sort_values("contrib_adj", ascending=False)
pilot = eligible.head(n_pilot)
st.sidebar.markdown(f"**{len(eligible)} of {len(areas)}** markets pass the rules; top **{len(pilot)}** selected.")

tab1, tab2, tab3 = st.tabs(["1. Where should we pilot?", "2. How much downside can we tolerate?",
                            "3. What evidence would make us stop?"])

# ---------------- Tab 1: where to pilot ----------------
with tab1:
    st.subheader("Markets ranked by simulated contribution per offer (uncertainty-adjusted policy)")
    st.markdown("A market qualifies when the valuation model is accurate and unbiased there, there is enough "
                "volume to learn from, and local prices are not already falling faster than the break-even. "
                "Adjust the rules in the sidebar.")
    plot = areas.copy()
    plot["status"] = np.where(plot["area"].isin(pilot["area"]), "Selected for pilot",
                              np.where(plot["area"].isin(eligible["area"]), "Eligible", "Fails a rule"))
    order = plot.sort_values("contrib_adj", ascending=False)["area"].tolist()
    chart = alt.Chart(plot).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("area:N", sort=order, title="Assessor area"),
        y=alt.Y("contrib_adj:Q", title="Contribution per offer ($, simulated)"),
        color=alt.Color("status:N", scale=alt.Scale(domain=["Selected for pilot", "Eligible", "Fails a rule"],
                                                     range=[BLUE, "#9dc8f7", GRAY]), title=None,
                        legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip("area:N", title="Area"), alt.Tooltip("status:N"),
                 alt.Tooltip("contrib_adj:Q", title="Contribution/offer", format="$,.0f"),
                 alt.Tooltip("uplift:Q", title="Uplift vs baseline", format="$,.0f"),
                 alt.Tooltip("median_abs_err:Q", title="Valuation error", format=".1%"),
                 alt.Tooltip("median_bias:Q", title="Valuation bias", format="+.1%"),
                 alt.Tooltip("price_yoy:Q", title="Price change YoY", format="+.1%"),
                 alt.Tooltip("holdout_sales:Q", title="Held-out sales")],
    ).properties(height=320)
    st.altair_chart(chart, width="stretch")

    show = pilot[["area", "holdout_sales", "median_abs_err", "median_bias", "price_yoy",
                  "share_high_uncertainty", "accept_adj", "contrib_adj", "uplift"]].rename(columns={
        "area": "Area", "holdout_sales": "Held-out sales", "median_abs_err": "Valuation error",
        "median_bias": "Valuation bias", "price_yoy": "Price change YoY",
        "share_high_uncertainty": "High-uncertainty homes", "accept_adj": "Acceptance (sim.)",
        "contrib_adj": "Contribution/offer (sim.)", "uplift": "Uplift vs baseline (sim.)"})
    st.markdown("**Selected pilot markets**")
    st.dataframe(show.style.format({
        "Valuation error": "{:.1%}", "Valuation bias": "{:+.1%}", "Price change YoY": "{:+.1%}",
        "High-uncertainty homes": "{:.0%}", "Acceptance (sim.)": "{:.1%}",
        "Contribution/offer (sim.)": "${:,.0f}", "Uplift vs baseline (sim.)": "${:,.0f}"}),
        hide_index=True, width="stretch")
    st.info("Within each pilot market, sellers are randomised between policies, so the comparison is fair inside "
            "these markets. Because they were chosen for favourable conditions, results may not carry over to "
            "harder markets: plan a second wave that includes them before a full rollout.")

# ---------------- Tab 2: downside ----------------
with tab2:
    st.subheader("Stress the assumptions the result depends on")
    c = st.columns(3)
    shock = c[0].select_slider("Resale price change during holding",
                               options=sorted(grid["resale_shock"].unique()), value=0.0,
                               format_func=lambda v: f"{v:+.0%}")
    hold = c[1].select_slider("Holding time vs. plan", options=sorted(grid["hold_mult"].unique()), value=1.0,
                              format_func=lambda v: f"{v:g}x")
    beta = c[2].select_slider("Seller price sensitivity", options=sorted(grid["accept_beta"].unique()), value=25.0,
                              format_func=lambda v: {15.0: "Low", 25.0: "Base", 35.0: "High", 50.0: "Very high"}.get(v, v))

    sel = grid[(grid["resale_shock"] == shock) & (grid["hold_mult"] == hold) & (grid["accept_beta"] == beta)]
    m = st.columns(2)
    for col, pol in zip(m, ["Baseline", "Uncertainty-adjusted"]):
        r = sel[sel["policy"] == pol].iloc[0]
        col.markdown(f"**{pol}**")
        mm = col.columns(4)
        mm[0].metric("Contribution / offer", usd(r["contribution_per_offer"]))
        mm[1].metric("Acceptance", f"{r['acceptance_rate']:.1%}")
        mm[2].metric("Loss-making purchases", f"{r['loss_share']:.0%}")
        mm[3].metric("Capital / 1,000 offers", f"${r['capital_per_1000_offers_musd']:,.0f}M")

    line_data = grid[(grid["hold_mult"] == hold) & (grid["accept_beta"] == beta)]
    lines = alt.Chart(line_data).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=40)).encode(
        x=alt.X("resale_shock:Q", title="Resale price change during holding", axis=alt.Axis(format="+%")),
        y=alt.Y("contribution_per_offer:Q", title="Contribution per eligible offer ($, simulated)"),
        color=alt.Color("policy:N", scale=POLICY_COLORS, title=None, legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip("policy:N"), alt.Tooltip("resale_shock:Q", title="Resale change", format="+.0%"),
                 alt.Tooltip("contribution_per_offer:Q", title="Contribution/offer", format="$,.0f"),
                 alt.Tooltip("loss_share:Q", title="Loss-making purchases", format=".0%")])
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#666666").encode(y="y:Q")
    now = alt.Chart(pd.DataFrame({"x": [shock]})).mark_rule(color="#666666", strokeDash=[4, 4]).encode(x="x:Q")
    st.altair_chart((zero + now + lines).properties(height=320), width="stretch")

    be = break_even("Uncertainty-adjusted", hold, beta)
    st.markdown(f"**Break-even for the adjusted policy at these settings: resale prices can change by "
                f"{pct(be, signed=True)} during holding before contribution per offer turns negative.**")

    st.markdown("**Downside tolerance map**: break-even resale change for the adjusted policy "
                "(more negative = more room for prices to fall)")
    tol = pd.DataFrame([{"Holding time": f"{h:g}x",
                         "Seller sensitivity": {15.0: "Low", 25.0: "Base", 35.0: "High", 50.0: "Very high"}[b],
                         "Break-even": break_even("Uncertainty-adjusted", h, b)}
                        for h in sorted(grid["hold_mult"].unique()) for b in sorted(grid["accept_beta"].unique())])
    tol = tol.pivot(index="Holding time", columns="Seller sensitivity", values="Break-even")[
        ["Low", "Base", "High", "Very high"]]
    st.dataframe(tol.style.format(lambda v: pct(v, signed=True)), width="stretch")

# ---------------- Tab 3: stop rules ----------------
with tab3:
    st.subheader("Stop rules from the pre-analysis plan")
    st.markdown("The pilot has not started, so these are thresholds to monitor, not results.")
    rules = pd.DataFrame([
        ["Loss-making purchase share", "Adjusted arm exceeds baseline by > 5 pp", "Monthly, from closed resales", "Not started"],
        ["Capital committed", "Exceeds approved pilot cap", "Weekly", "Not started"],
        ["Local resale prices", f"Fall more than {pct(-base_be) if np.isfinite(base_be) else 'the break-even'} from purchase",
         "Monthly price index per pilot market", "Monitoring (see below)"],
        ["Acceptance in least-certain homes", "Rises above baseline (policy should be more cautious there)",
         "Monthly", "Not started"],
        ["Valuation bias", "Median bias outside +/-3% in a pilot market", "Monthly, recent sales", "Not started"],
    ], columns=["Rule", "Stop if", "How measured", "Status"])
    st.dataframe(rules, hide_index=True, width="stretch")

    st.markdown("**County price index** (median $/sqft by month, real data; the most recent months are "
                "incomplete because of recording lag)")
    idx = alt.Chart(county).mark_line(strokeWidth=2, color=BLUE, point=alt.OverlayMarkDef(size=30, color=BLUE)).encode(
        x=alt.X("month:T", title=None),
        y=alt.Y("med_ppsf:Q", title="Median $ per sq ft", scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("month:T", format="%b %Y"), alt.Tooltip("med_ppsf:Q", title="$/sqft", format="$,.0f"),
                 alt.Tooltip("n:Q", title="Sales")])
    st.altair_chart(idx.properties(height=260), width="stretch")

    st.markdown("**Pilot markets vs. the price stop rule** (year-over-year change, Jul-Sep 2026 vs Jul-Sep 2025)")
    watch = pilot[["area", "price_yoy", "n_recent"]].copy()
    watch["Status"] = np.where(watch["price_yoy"] < base_be, "Would trigger review", "OK")
    st.dataframe(watch.rename(columns={"area": "Area", "price_yoy": "Price change YoY", "n_recent": "Recent sales"})
                 .style.format({"Price change YoY": "{:+.1%}"}), hide_index=True, width="stretch")
    st.caption("A market already falling faster than the break-even fails the pilot rules on tab 1; this table is "
               "the ongoing check once the pilot runs.")
