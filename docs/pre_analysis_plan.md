# Pre-analysis plan: uncertainty-adjusted offer pilot

*Written before any pilot data is collected. Numbers come from `reports/power_analysis.md`, which uses
simulated seller behaviour on real valuation errors; they are planning estimates, to be updated if
early data shows different acceptance or variance.*

## 1. Decision this pilot informs
Whether to expand the uncertainty-adjusted offer policy (more competitive offers on homes we can value
confidently, more cautious offers on uncertain ones), iterate on it, or stop.

## 2. Hypotheses
- **H1 (acceptance, superiority):** the adjusted policy raises acceptance from about 8.5% to 9.6%.
- **H2 (contribution, non-inferiority):** contribution per eligible offer under the adjusted policy is not
  lower than baseline by more than **$500**.
- Profit *superiority* (simulated uplift $276/offer) is **not** a pre-registered test: it would need
  about 323,274 offers per arm even with regression adjustment, i.e. 162 months.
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
- 4,000 eligible offers/month (assumption) split 50/50.
- H1 needs about 11,953 offers per arm; H2 needs about 32,167 per arm.
- **Enrolment: 17 months.** Analysis uses all offers enrolled in that window.

## 7. Delayed outcomes
Acceptance is known within days; realised contribution only after resale: ~120 days for half of
purchases, ~201 days for 90%. The final contribution read happens **201 days after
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

## 12. Staged decision (added after power analysis, before any pilot data)
The $500 non-inferiority margin needs ~16 months of enrolment; acceptance (H1) needs ~6. Rather than
loosen the margin (a $1,000 margin would also need ~6 months but tolerates a 39% drop in contribution
per offer), the decision is staged:
- **Month 6:** if H1 is significant and no guardrail or stop rule is breached, expand to a limited
  share of volume (capital-capped). Otherwise iterate or stop per section 10.
- **Month ~16 (plus resale follow-up):** confirm H2 non-inferiority before full rollout.
Profit superiority (~162 months at current volume) is not a realistic test target; the uplift is
reported as an estimate with a confidence interval.
