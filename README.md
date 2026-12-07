# Home Offer Pricing & Experimentation Lab

> **Question:** Can we make more competitive offers to home sellers while protecting resale margin and limiting downside risk?
>
> **Answer:** Not proven yet, so pilot it. A gradient-boosted valuation model (6.6% median error vs 9.8% for comparable sales, calibrated 80% ranges) makes an uncertainty-adjusted offer policy possible. In simulation it wins ~48% more deals at equal profit per offer, but with thinner margins, 39% more capital, a profit uplift indistinguishable from zero, and a break-even at a 2.9% resale decline. Recommendation: a randomised, capital-capped pilot in five screened markets with pre-registered stop rules.
>
> **Read first:** [Decision memo](docs/decision_memo.md) · [Pre-analysis plan](docs/pre_analysis_plan.md) · Dashboard: `streamlit run app/dashboard.py`
>
> *Valuation results use real King County sales; seller behaviour and costs are simulated and labelled as such.*

## Data cleaning: key findings
- 2.45M recorded sales reduced to **240,150 arm's-length single-family sales (Jan 2015 - Dec 2026)**. Full step-by-step funnel: `reports/cleaning_funnel.md`.
- **Deed-coding change in 2020:** King County shifted market sales from *Statutory Warranty Deed* (code 3) to *Warranty Deed* (code 2). Filtering on code 3 alone silently dropped ~95% of 2021-2026 sales. Both codes are now included.
- **Point-in-time features:** building data reflects today's home. Sales where the home was built or renovated after the sale date, or flagged "characteristics changed since sale", are excluded to prevent leakage.
- **Recording lag:** Oct-Nov 2026 volumes are ~30% below the prior year vs ~6% for Aug-Sep, so they are incomplete. **Holdout = Apr 1 - Sep 30, 2026; training = sales through Mar 31, 2026.**

## Checkpoint 1: Comparable-sales baseline (held-out Apr - Sep 2026)
For each sale, the 10 most similar homes sold in the same area during the prior 180 days are time-adjusted and combined into an estimate with a 10th-90th percentile range. Only data available before the sale date is used.

| Coverage | Median abs. error | Median bias | Within 10% | 80% interval coverage |
|---|---|---|---|---|
| 97.5% | 9.8% | +2.0% (overvalues) | 50.8% | 67.4% (too narrow) |

![Where the comps baseline over- and undervalues](reports/figures/comps_bias.png)

**Takeaways:** error and overvaluation rise with estimated value (winner's-curse risk on accepted offers); the stated range is overconfident; a few areas (e.g., 44, 66) are poorly served by comps. Full tables: `reports/comps_baseline_metrics.md`.

**Bias diagnosis:** monthly bias rose from -0.6% (Apr) to +3.5% (Jul) as the market turned down after a June peak; the one-month-lagged index over-adjusted comps in Jul-Sep. But bias was also positive in May-Jun while prices were rising, pointing to a second cause: a county-wide median $/sqft index is sensitive to the mix of homes sold. A repeat-sales or area-level index is the planned fix.

## Checkpoint 2: Gradient-boosted valuation vs. comps (held-out Apr - Sep 2026)
LightGBM on ~229k prior sales; target = log(price / lagged market index) so the model never extrapolates time. 80% ranges calibrated by split conformal prediction on Oct 2025 - Mar 2026, per estimated-value band.

| Same 8,117 homes | Median abs. error | Within 10% | Median bias | 80% range coverage |
|---|---|---|---|---|
| Comps baseline | 9.8% | 50.8% | +2.0% | 67.4% |
| Gradient boosting | **7.4%** | **62.8%** | +2.7% | **80.2%** |

![GBM vs comps by value band](reports/figures/gbm_vs_comps.png)

**Takeaways:** GBM wins in every band and its ranges hold out of time. Downside ranges are wider than upside (e.g., 0.80x-1.13x at $1-1.5M). Overvaluation persists, concentrated at $800k-1.5M; next step tests recency weighting.

### Final valuation model (v2)
Changes chosen on the calibration window only (never the holdout): 2-year recency half-life (calibration error 7.49% -> 6.85%), and a per-band bias correction equal to the median calibration error. Recency weighting improved accuracy but not bias, so the bias is structural (suspected cause: mix-sensitive market index).

| Same 8,117 homes | Median abs. error | Within 10% | Median bias | 80% range coverage |
|---|---|---|---|---|
| Comps baseline | 9.8% | 50.8% | +2.0% | 67.4% |
| GBM v1 | 7.4% | 62.8% | +2.7% | 80.2% |
| **GBM v2 (final)** | **6.6%** | **67.4%** | **-1.0%** | **78.1%** |

Caveats: the bias correction slightly overshoots (mild undervaluation, the conservative direction); range coverage is slightly below 80%, lowest at $800k-1M (74%). Next improvements: repeat-sales or area-level index, parcel coordinates from King County GIS.

## Checkpoint 3: Offer policy simulator (SIMULATED behaviour on real valuation errors)
Seller acceptance, holding, renovation and resale are synthetic assumptions; valuation errors are the real holdout errors. Primary metric: expected contribution per eligible offer.

| | Baseline | Uncertainty-adjusted (max profit) | Uncertainty-adjusted (most competitive) |
|---|---|---|---|
| Acceptance | 8.5% | 9.6% | **12.6%** |
| Contribution / eligible offer | $2,543 | $2,819 | $2,549 |
| Margin on purchases | 2.90% | 3.12% | 2.09% |
| Loss-making purchases | 35.5% | 37.1% | 40.5% |
| Capital / 1,000 offers | $90M | $92M | $125M |

![Offer policy trade-off and stress tests](reports/figures/offer_policy_simulation.png)

**Findings:** (1) Uncertainty score is informative, mainly for the least-certain fifth (9.2% error vs 5.3%). (2) Adjusted policy can win ~48% more deals at equal contribution, but with thinner margins and ~39% more capital. (3) Profit uplift of $276/offer is not distinguishable from zero (95% CI -$76 to $653) -> needs a pilot. (4) Break-even at a ~2.7% resale decline during holding. (5) Results flip negative if sellers are more price-sensitive than assumed; seller price sensitivity is the key unknown a pilot must measure. (6) Adjusted policy matches or beats baseline in every stress scenario.

## Checkpoint 4: Experiment design and causal validation (SIMULATED)
- **Pre-analysis plan** (`docs/pre_analysis_plan.md`): property-level randomisation stratified by market x value band; acceptance tested for superiority (~6 months), contribution for non-inferiority ($500 margin, ~16 months), staged decision, stop rules. Profit superiority would need ~13 years at pilot volume (per-offer SD $41k vs. $2.5k mean), so it is reported as an estimate, not a test. See `reports/power_analysis.md`.
- **Staggered rollout** across 40 markets with a known effect (`reports/did_rollout.md`):

| Scenario | Staggered DiD bias | Naive TWFE bias | Pre-trend check flagged |
|---|---|---|---|
| Parallel trends hold | -$5 (-1%) | -$150 (-22%) | 5% (false-alarm rate) |
| Early adopters already improving | +$469 (+69%) | -$83 | 8% |
| Local downturn at launch | -$445 (-66%) | -$532 | 5% |

![Event studies vs. known effect](reports/figures/did_rollout.png)

**Takeaways:** naive TWFE is biased under staggered launches even with parallel trends; pre-trend checks have little power and cannot see shocks that start at launch; a violated assumption can produce a tight interval that excludes the truth. Hence: randomise launch order, keep holdout markets, monitor local market indicators, and treat the seller-level RCT as primary evidence.

## Decision dashboard
`streamlit run app/dashboard.py` (after running `src/simulate_offers.py` and `src/build_dashboard_data.py`).
Three tabs answer: **Where should we pilot?** (markets ranked by simulated contribution, filtered by valuation accuracy, bias, volume and local price trend), **How much downside can we tolerate?** (resale, holding-time and seller-sensitivity stress tests with a break-even map), **What evidence would make us stop?** (pre-registered stop rules and live price monitoring). Real data and simulated assumptions are labelled throughout.

## Snowflake port
The SQL layer (staging, cleaning funnel, comps baseline) also runs on Snowflake: `sql/snowflake/`. Raw files load through an internal stage with `COPY INTO` into all-VARCHAR RAW tables; models build in the ANALYTICS schema on an X-Small warehouse with auto-suspend and a 10-credit resource monitor. Scripts connect as a key-pair service user with a least-privilege role. Loading surfaced three real data quirks, each fixed in the file formats: invalid UTF-8 in buyer names, tab-separated .txt extracts, and literal backslashes and quotes in property names. `src/reconcile_snowflake.py` checks the Snowflake build against DuckDB step by step: see `reports/snowflake_reconciliation.md`.
