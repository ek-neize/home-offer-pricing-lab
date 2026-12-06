# Gradient boosting vs. comps: held-out results (Apr 1 - Sep 30, 2026)

Compared on the 8,117 holdout homes both models could value. Signed error > 0 = overvalued. Ranges calibrated on Oct 2025 - Mar 2026 by estimated-value band.

## Overall
| model | n | median_abs_pct_err | median_signed_pct_err | within_5pct | within_10pct | interval_80_coverage |
|---|---|---|---|---|---|---|
| Comps baseline | 8,117 | 9.8% | 2.0% | 28.3% | 50.8% | 67.4% |
| Gradient boosting | 8,117 | 7.4% | 2.7% | 36.1% | 62.8% | 80.2% |
| Gradient boosting (all holdout homes) | 8,321 | 7.4% | 2.7% | 35.8% | 62.4% | 79.8% |

## By estimated value band (each model banded by its own estimate)
| band | median_abs_pct_err (comps) | median_abs_pct_err (GBM) | median_signed_pct_err (comps) | median_signed_pct_err (GBM) | interval_80_coverage (comps) | interval_80_coverage (GBM) |
|---|---|---|---|---|---|---|
| <$600k | 7.9% | 5.1% | -1.6% | -0.8% | 69.2% | 78.4% |
| $600-800k | 7.8% | 5.3% | 1.5% | 2.4% | 70.7% | 83.2% |
| $800k-1M | 9.7% | 8.2% | 2.6% | 5.5% | 68.1% | 75.2% |
| $1-1.5M | 10.9% | 8.6% | 2.5% | 4.0% | 65.3% | 81.5% |
| $1.5-2M | 11.0% | 7.7% | 2.8% | 1.7% | 65.9% | 81.6% |
| $2M+ | 12.9% | 8.5% | 3.6% | 1.5% | 65.6% | 79.1% |

## Top features (share of total gain)
- area: 44.3%
- sqft_living: 22.6%
- bldg_grade: 14.8%
- area_sub: 7.8%
- zip_code: 4.1%
- sqft_lot: 1.2%
- years_since_update: 0.8%
- is_waterfront: 0.8%
- baths: 0.7%
- view_score: 0.7%
