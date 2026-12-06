"""Lesson 5a: sample size, minimum detectable effect (MDE) and timing for the pilot.
Inputs come from the offer simulator: SYNTHETIC seller behaviour on REAL valuation errors.
Writes reports/power_analysis.md and docs/pre_analysis_plan.md.
"""
from pathlib import Path
from statistics import NormalDist
import numpy as np

# ---------- Planning assumptions (state them; change them as real data arrives) ----------
ALPHA, POWER = 0.05, 0.80
OFFERS_PER_MONTH = 4000      # ASSUMPTION: eligible offer requests per month across pilot markets
PURCHASE_CLOSE_DAYS = 30     # ASSUMPTION: days from accepted offer to closing the purchase
NI_MARGIN = 500              # ASSUMPTION: largest drop in contribution per offer we would accept ($)

z = NormalDist().inv_cdf
Z_TWO = z(1 - ALPHA / 2) + z(POWER)      # two-sided test
Z_ONE = z(1 - ALPHA) + z(POWER)          # one-sided (non-inferiority) test

d = np.load("data/processed/sim_per_home.npz")
pb, cb, pa, ca, est = d["prob_base"], d["contrib_base"], d["prob_adj"], d["contrib_adj"], d["est_value"]

# ---------- 1) Per-offer mean and variance of the realised outcome ----------
# Realised outcome per offer = contribution if the seller accepts, else 0.
# Its variance has two sources: which home it is, and whether that seller accepts.
def moments(p, c):
    mean = (p * c).mean()
    var = (p * c ** 2).mean() - mean ** 2
    return mean, var
m0, v0 = moments(pb, cb)
m1, v1 = moments(pa, ca)
delta = m1 - m0
sd0, sd1 = np.sqrt(v0), np.sqrt(v1)

# ---------- 2) Variance reduction from a pre-assignment covariate (CUPED / regression adjustment) ----------
rng = np.random.default_rng(11)
reps = 30
y = ((rng.random((reps, len(pb))) < pb) * cb).ravel()          # realised outcomes, baseline arm
x = np.tile(est, reps)                                           # covariate known before assignment
rho2 = np.corrcoef(y, x)[0, 1] ** 2
vr = np.sqrt(1 - rho2)                                           # SD multiplier after adjustment

# ---------- 3) Sample sizes ----------
n_profit = Z_TWO ** 2 * (v0 + v1) / delta ** 2 if delta > 0 else np.inf
n_profit_cuped = n_profit * (1 - rho2)
p0, p1 = pb.mean(), pa.mean()
n_accept = Z_TWO ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (p1 - p0) ** 2
n_ni = Z_ONE ** 2 * (v0 + v1) * (1 - rho2) / (delta + NI_MARGIN) ** 2   # non-inferiority, with CUPED

def months(n_per_arm):
    return 2 * n_per_arm / OFFERS_PER_MONTH

rows_mde = []
for m in [3, 6, 9, 12]:
    n = OFFERS_PER_MONTH * m / 2
    rows_mde.append((m, n, Z_TWO * np.sqrt((v0 + v1) / n), Z_TWO * np.sqrt((v0 + v1) / n) * vr,
                     Z_TWO * np.sqrt((p0 * (1 - p0) + p1 * (1 - p1)) / n)))

# ---------- 4) Timing: when do outcomes arrive? ----------
med, sig = float(d["hold_days_median"]), float(d["hold_days_sigma"])
hold_p50, hold_p90 = med, med * np.exp(sig * z(0.90))
outcome_p50, outcome_p90 = PURCHASE_CLOSE_DAYS + hold_p50, PURCHASE_CLOSE_DAYS + hold_p90
enroll_months = max(3, int(np.ceil(months(max(n_accept, n_ni)))))

# ---------- 5) Write the power report ----------
fmt_n = lambda n: "not reachable" if not np.isfinite(n) else f"{n:,.0f}"
power_md = f"""# Power analysis for the offer-policy pilot (inputs SIMULATED)

Assumptions: alpha = {ALPHA}, power = {POWER:.0%}, {OFFERS_PER_MONTH:,} eligible offers/month split 50/50,
non-inferiority margin ${NI_MARGIN:,}/offer. Outcome per offer = contribution if accepted, else $0.

## Per-offer outcome
| Arm | Mean contribution / offer | SD / offer | Acceptance |
|---|---|---|---|
| Baseline | ${m0:,.0f} | ${sd0:,.0f} | {p0:.1%} |
| Uncertainty-adjusted | ${m1:,.0f} | ${sd1:,.0f} | {p1:.1%} |

Simulated uplift: **${delta:,.0f}/offer**. The SD is about {sd0 / max(abs(m0), 1):.0f}x the mean: most offers earn $0
(declined), a few earn or lose tens of thousands. That makes profit a very noisy metric.

Regression adjustment on the pre-assignment estimate explains {rho2:.1%} of outcome variance
(SD x {vr:.3f}).

## Offers needed per arm (80% power)
| Question | Offers per arm | Months at {OFFERS_PER_MONTH:,}/month |
|---|---|---|
| Profit uplift of ${delta:,.0f} (superiority) | {fmt_n(n_profit)} | {months(n_profit):,.0f} |
| Same, with regression adjustment | {fmt_n(n_profit_cuped)} | {months(n_profit_cuped):,.0f} |
| Acceptance {p0:.1%} -> {p1:.1%} (superiority) | {fmt_n(n_accept)} | {months(n_accept):,.1f} |
| Profit not worse by more than ${NI_MARGIN:,} (non-inferiority, adjusted) | {fmt_n(n_ni)} | {months(n_ni):,.1f} |

## Minimum detectable effect by pilot length
| Months | Offers per arm | MDE profit/offer | MDE profit/offer (adjusted) | MDE acceptance (pp) |
|---|---|---|---|---|
""" + "\n".join(f"| {m} | {n:,.0f} | ${a:,.0f} | ${b:,.0f} | {c * 100:.2f} |" for m, n, a, b, c in rows_mde) + f"""

## When outcomes arrive
Purchase closes ~{PURCHASE_CLOSE_DAYS} days after acceptance; resale median {hold_p50:.0f} days, 90th percentile {hold_p90:.0f} days.
Realised contribution is known ~{outcome_p50:.0f} days after the offer for half of purchases, ~{outcome_p90:.0f} days for 90%.
"""
Path("reports").mkdir(exist_ok=True)
Path("reports/power_analysis.md").write_text(power_md)
print(power_md)

# ---------- 6) Write the pre-analysis plan ----------
pap = f"""# Pre-analysis plan: uncertainty-adjusted offer pilot

*Written before any pilot data is collected. Numbers come from `reports/power_analysis.md`, which uses
simulated seller behaviour on real valuation errors; they are planning estimates, to be updated if
early data shows different acceptance or variance.*

## 1. Decision this pilot informs
Whether to expand the uncertainty-adjusted offer policy (more competitive offers on homes we can value
confidently, more cautious offers on uncertain ones), iterate on it, or stop.

## 2. Hypotheses
- **H1 (acceptance, superiority):** the adjusted policy raises acceptance from about {p0:.1%} to {p1:.1%}.
- **H2 (contribution, non-inferiority):** contribution per eligible offer under the adjusted policy is not
  lower than baseline by more than **${NI_MARGIN:,}**.
- Profit *superiority* (simulated uplift ${delta:,.0f}/offer) is **not** a pre-registered test: it would need
  about {fmt_n(n_profit_cuped)} offers per arm even with regression adjustment, i.e. {months(n_profit_cuped):,.0f} months.
  It is reported as an estimate with a confidence interval.

## 3. Eligible sellers
Offer requests for single-family homes in pilot markets that both valuation methods can value
(at least 3 comparable sales). Repeat requests for the same property within 180 days keep their original arm.

## 4. Randomisation
- **Unit:** the property (parcel ID), assigned by a salted hash, 50/50. Seller-level randomisation gives
  thousands of units; market-level randomisation would give only a few dozen and far less power.
- **Stratification:** market x estimated-value band, so each arm has the same mix.
- **Interference risk:** both arms operate in the same markets. At pilot volume our own resale listings
  are a small share of supply, so spillover through resale competition is assumed negligible; it is
  checked by comparing control-arm outcomes with pre-pilot baselines.

## 5. Metrics
| Role | Metric |
|---|---|
| Primary (decision) | Contribution per eligible offer (realised; $0 if declined) |
| Primary (early read) | Acceptance rate |
| Secondary | Margin on purchases; offer-to-estimate ratio; contribution per $ of capital |
| Guardrails | Share of purchases that lose money; capital committed; acceptance in the least-certain fifth of homes |
| Leading indicators | Purchase price vs. current model value; days on market of resale listings |

## 6. Sample size and duration
- {OFFERS_PER_MONTH:,} eligible offers/month (assumption) split 50/50.
- H1 needs about {fmt_n(n_accept)} offers per arm; H2 needs about {fmt_n(n_ni)} per arm.
- **Enrolment: {enroll_months} months.** Analysis uses all offers enrolled in that window.

## 7. Delayed outcomes
Acceptance is known within days; realised contribution only after resale: ~{outcome_p50:.0f} days for half of
purchases, ~{outcome_p90:.0f} days for 90%. The final contribution read happens **{outcome_p90:.0f} days after
enrolment ends**. Homes still unsold then are valued at the current model estimate minus expected
selling costs, and reported separately.

## 8. Analysis
- Difference in means between arms; regression adjustment on the pre-assignment estimate and strata
  indicators; heteroskedasticity-robust standard errors.
- Ratio metrics (margin, contribution per $ capital) via the delta method.
- One pre-planned interim look, on guardrails only, at the midpoint of enrolment. No other peeking.
- Heterogeneity reported, not tested: by value band, market and uncertainty quintile.

## 9. Stop rules (checked monthly)
- Loss-making purchase share in the adjusted arm exceeds baseline by more than 5 percentage points.
- Capital committed exceeds the approved pilot cap.
- Local resale prices fall more than **2.7%** from purchase (the simulated break-even decline).
- Acceptance in the least-certain fifth of homes rises above baseline (the policy should be more
  cautious there; a rise means it is behaving unexpectedly).

## 10. Decision rules
- **Expand:** H1 significant, H2 non-inferiority met, no guardrail breached.
- **Iterate:** H1 significant but H2 not met (more deals, unproven economics): adjust the discount
  and re-test.
- **Stop:** H1 not significant, or any stop rule triggered.

## 11. Known threats
Seasonality (run through a full selling season if possible), market turns during holding, model drift
(re-check valuation bias monthly), and novelty effects in seller response.
"""
Path("docs").mkdir(exist_ok=True)
Path("docs/pre_analysis_plan.md").write_text(pap)
print("Saved reports/power_analysis.md and docs/pre_analysis_plan.md")
