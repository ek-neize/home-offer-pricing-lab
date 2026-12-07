# DuckDB vs Snowflake reconciliation

**Result: ALL CHECKS MATCH**

| Check | DuckDB | Snowflake | Match |
|---|---:|---:|:---:|
| Clean sales (rows) | 240,150 | 240,150 | yes |
| Clean sales (sum of prices) | 224,895,392,981 | 224,895,392,981 | yes |
| Clean sales (first date) | 2015-01-01 | 2015-01-01 | yes |
| Clean sales (last date) | 2026-12-02 | 2026-12-02 | yes |
| Holdout sales (rows) | 8,326 | 8,326 | yes |
| Valued by comps (>= 3 comps) | 8,120 | 8,120 | yes |
| Comps median abs error | 0.0979 | 0.0979 | yes |
| Comps median bias | 0.0197 | 0.0197 | yes |
| Funnel step 0 | 2,453,461 | 2,453,461 | yes |
| Funnel step 1 | 715,760 | 715,760 | yes |
| Funnel step 2 | 545,271 | 545,271 | yes |
| Funnel step 3 | 355,671 | 355,671 | yes |
| Funnel step 4 | 323,518 | 323,518 | yes |
| Funnel step 5 | 259,735 | 259,735 | yes |
| Funnel step 6 | 256,081 | 256,081 | yes |
| Funnel step 7 | 255,505 | 255,505 | yes |
| Funnel step 8 | 248,987 | 248,987 | yes |
| Funnel step 9 | 243,882 | 243,882 | yes |
| Funnel step 10 | 243,882 | 243,882 | yes |
| Funnel step 11 | 240,150 | 240,150 | yes |
