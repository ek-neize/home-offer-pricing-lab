# Power analysis for the offer-policy pilot (inputs SIMULATED)

Assumptions: alpha = 0.05, power = 80%, 4,000 eligible offers/month split 50/50,
non-inferiority margin $500/offer. Outcome per offer = contribution if accepted, else $0.

## Per-offer outcome
| Arm | Mean contribution / offer | SD / offer | Acceptance |
|---|---|---|---|
| Baseline | $2,543 | $41,164 | 8.5% |
| Uncertainty-adjusted | $2,819 | $37,906 | 9.6% |

Simulated uplift: **$276/offer**. The SD is about 16x the mean: most offers earn $0
(declined), a few earn or lose tens of thousands. That makes profit a very noisy metric.

Regression adjustment on the pre-assignment estimate explains 0.0% of outcome variance
(SD x 1.000).

## Offers needed per arm (80% power)
| Question | Offers per arm | Months at 4,000/month |
|---|---|---|
| Profit uplift of $276 (superiority) | 323,353 | 162 |
| Same, with regression adjustment | 323,274 | 162 |
| Acceptance 8.5% -> 9.6% (superiority) | 11,953 | 6.0 |
| Profit not worse by more than $500 (non-inferiority, adjusted) | 32,167 | 16.1 |

## Minimum detectable effect by pilot length
| Months | Offers per arm | MDE profit/offer | MDE profit/offer (adjusted) | MDE acceptance (pp) |
|---|---|---|---|---|
| 3 | 6,000 | $2,024 | $2,024 | 1.47 |
| 6 | 12,000 | $1,431 | $1,431 | 1.04 |
| 9 | 18,000 | $1,169 | $1,168 | 0.85 |
| 12 | 24,000 | $1,012 | $1,012 | 0.73 |

## When outcomes arrive
Purchase closes ~30 days after acceptance; resale median 90 days, 90th percentile 171 days.
Realised contribution is known ~120 days after the offer for half of purchases, ~201 days for 90%.
