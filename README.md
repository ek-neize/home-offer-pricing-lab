# Home Offer Pricing & Experimentation Lab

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
