# Offer policy simulation (SIMULATED seller behaviour and costs on REAL valuation errors)

Eligible offers: 8,117 holdout homes (Apr-Sep 2026) valued by both GBM and comps.
Valuation errors are real; acceptance, holding, renovation and resale are synthetic and illustrative.

## Assumptions
- service_fee: 0.05
- seller_alt_cost: 0.09
- seller_noise_sd: 0.04
- accept_alpha: 0.0
- accept_beta: 25.0
- hold_days_median: 90
- hold_days_sigma: 0.5
- hold_cost_annual: 0.08
- reno_mean: 0.02
- reno_cv: 0.8
- resale_noise_sd: 0.03
- resale_shock: 0.0
- sell_cost: 0.04

## Does the uncertainty score predict valuation error?
| uncertainty quintile | n | median_abs_err | share_overvalued_5pct |
|---|---|---|---|
| Q1 (most certain) | 1,624 | 5.3% | 24.4% |
| Q2 | 1,623 | 6.0% | 27.4% |
| Q3 | 1,623 | 6.4% | 28.0% |
| Q4 | 1,623 | 6.6% | 26.1% |
| Q5 (least certain) | 1,624 | 9.2% | 33.1% |

## Operating points (base case)
| operating point | d0 | acceptance_rate | contribution_per_offer | contribution_per_purchase | margin_on_purchase | loss_share | capital_per_1000_offers_musd |
|---|---|---|---|---|---|---|---|
| Baseline (best d) | 0.205 | 8.5% | $2,543 | $29,848 | 2.90% | 35.5% | $90M |
| Uncertainty-adjusted (best d, lambda=0.5) | 0.205 | 9.6% | $2,819 | $29,488 | 3.12% | 37.1% | $92M |
| Uncertainty-adjusted, most competitive at >= baseline contribution | 0.185 | 12.6% | $2,549 | $20,193 | 2.09% | 40.5% | $125M |

Uplift in contribution per eligible offer (adjusted - baseline): **$276** (95% bootstrap CI $-76 to $653).

## Stress tests (policies fixed at base-case settings)
| scenario | contribution_per_offer (Baseline) | contribution_per_offer (Uncertainty-adjusted) | loss_share (Baseline) | loss_share (Uncertainty-adjusted) | acceptance_rate (Baseline) | acceptance_rate (Uncertainty-adjusted) |
|---|---|---|---|---|---|---|
| Base case | $2,543 | $2,819 | 35.5% | 37.1% | 8.5% | 9.6% |
| Resale values 5% lower | $-2,159 | $-2,037 | 57.2% | 58.8% | 8.5% | 9.6% |
| Holding time doubled | $607 | $808 | 44.5% | 45.7% | 8.5% | 9.6% |
| Price-sensitive sellers | $-1,006 | $-826 | 50.7% | 53.2% | 6.2% | 7.0% |
| Better-informed sellers | $1,379 | $1,707 | 39.6% | 40.9% | 7.7% | 8.6% |
| Downturn: -5% resale + 2x holding | $-4,094 | $-4,047 | 65.5% | 66.9% | 8.5% | 9.6% |
