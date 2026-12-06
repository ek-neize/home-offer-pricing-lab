# Staggered rollout: does difference-in-differences recover the known effect? (SIMULATED)

40 markets x 30 months. Launch cohorts (month: markets): {8: 8, 12: 8, 16: 8, 20: 8}; 8 never treated. True effect ramps to $800/offer over 6 months. Cell noise SD $1,063 (1,500 offers/market-month, per-offer SD $41,164).

Staggered DiD = each launch cohort compared with not-yet-treated and never-treated markets, differenced from the month before launch, then averaged. Naive TWFE = one regression with market and month fixed effects.

## Across 300 simulated rollouts per scenario
| scenario | true ATT | staggered DiD (mean) | staggered DiD bias | staggered DiD RMSE | naive TWFE (mean) | naive TWFE bias | pre-trend flagged |
|---|---|---|---|---|---|---|---|
| 1. Parallel trends hold | $675 | $670 | -$5 | $265 | $525 | -$150 | 5% |
| 2. Early adopters were already improving | $675 | $1,144 | $469 | $535 | $592 | -$83 | 8% |
| 3. Local downturn hits a cohort at launch | $675 | $230 | -$445 | $525 | $143 | -$532 | 5% |

Pre-trend flag: for any launch cohort, the average pre-launch estimate (months -6 to -2) is beyond $880, the 95th percentile under parallel trends (so ~5% false alarms in scenario 1 by construction).

## Median rollout per scenario (shown in the chart)
| scenario | estimate | 95% CI | true ATT | naive TWFE |
|---|---|---|---|---|
| 1. Parallel trends hold | $663 | $204 to $1,222 | $675 | $503 |
| 2. Early adopters were already improving | $1,140 | $711 to $1,551 | $675 | $537 |
| 3. Local downturn hits a cohort at launch | $222 | -$463 to $764 | $675 | $315 |
