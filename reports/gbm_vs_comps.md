# Gradient boosting vs. comps: held-out results (Apr 1 - Sep 30, 2026)

Compared on the 8,117 holdout homes both models could value. Signed error > 0 = overvalued. Ranges calibrated on Oct 2025 - Mar 2026 by estimated-value band.

## Overall
| model | n | median_abs_pct_err | median_signed_pct_err | within_5pct | within_10pct | interval_80_coverage |
|---|---|---|---|---|---|---|
| Comps baseline | 8,117 | 9.8% | 2.0% | 28.3% | 50.8% | 67.4% |
| Gradient boosting | 8,117 | 6.6% | -1.0% | 39.4% | 67.4% | 78.1% |
| Gradient boosting (all holdout homes) | 8,321 | 6.6% | -1.0% | 39.1% | 67.0% | 77.7% |

## By estimated value band (each model banded by its own estimate)
| band | median_abs_pct_err (comps) | median_abs_pct_err (GBM) | median_signed_pct_err (comps) | median_signed_pct_err (GBM) | interval_80_coverage (comps) | interval_80_coverage (GBM) |
|---|---|---|---|---|---|---|
| <$600k | 7.9% | 5.0% | -1.6% | -2.0% | 69.2% | 78.7% |
| $600-800k | 7.8% | 5.5% | 1.5% | -1.1% | 70.7% | 79.1% |
| $800k-1M | 9.7% | 7.0% | 2.6% | -1.0% | 68.1% | 74.1% |
| $1-1.5M | 10.9% | 7.5% | 2.5% | -1.5% | 65.3% | 80.7% |
| $1.5-2M | 11.0% | 6.9% | 2.8% | 0.5% | 65.9% | 77.5% |
| $2M+ | 12.9% | 8.1% | 3.6% | 0.9% | 65.6% | 76.4% |

## Top features (share of total gain)
- area: 42.4%
- sqft_living: 25.7%
- bldg_grade: 14.1%
- area_sub: 6.8%
- zip_code: 3.7%
- sqft_lot: 1.5%
- years_since_update: 1.0%
- is_waterfront: 0.9%
- baths: 0.7%
- view_score: 0.7%
