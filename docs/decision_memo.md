# Decision memo: uncertainty-adjusted home offers

**Question:** Can we make more competitive offers to home sellers while protecting resale margin and limiting downside risk?
**Prepared by:** Ekow Ashun · December 2026 · Evidence: King County sales (real) and an offer simulator (seller behaviour and costs simulated)

## Recommendation: run a limited pilot, not a rollout
Run a **randomised, capital-capped pilot** of the uncertainty-adjusted offer policy in five markets (King County areas **39, 32, 77, 29, 62**). Sellers are randomised between the current and new policy within each market. Expand only if the pilot meets the pre-registered decision rules below.

## Why
- **We can value homes well enough to try.** The valuation model's median error is **6.6%** on held-out 2026 sales (comparable sales: 9.8%), its bias is **−1.0%**, and its 80% price ranges cover **78%** of sales. It also identifies the homes it values poorly: error is 9.2% in the least-certain fifth vs 5.3% in the most certain.
- **The new policy can win more deals for the same profit per offer, but not for free.** In simulation it raises acceptance from **8.5% to 12.6%** at equal contribution per offer. The cost is thinner margins on purchases (**2.90% → 2.09%**) and **39% more capital** tied up.
- **The profit gain is not proven.** The best-case uplift is **+$276 per offer (+11%)**, but the 95% interval runs from −$76 to +$653. It also varies widely by market (from −$2,153 to +$1,607 per offer among eligible markets).

## How much downside to tolerate
- **Break-even:** the policy loses money if resale prices fall more than **2.9%** while we hold homes. A 5% fall turns +$2,819 per offer into **−$2,037**.
- **Seller price sensitivity is the biggest unknown.** If sellers respond more strongly to price than assumed, the policy loses money because adverse selection sharpens. The pilot must measure this.
- About **one in three purchases loses money** even in the base case. That is acceptable only at portfolio level, and only with capital limits.

## Where to pilot, and why not elsewhere
17 of 88 markets pass four screens: enough sales, valuation error ≤ 8%, |bias| ≤ 3%, and local prices not falling faster than break-even. The markets ranked highest by simulated profit were **excluded**: the model overvalues one by 4.5%, and several are falling 7–15% a year, which the simulation cannot see. Because pilot markets were chosen for favourable conditions, plan a **second wave in harder markets** before any full rollout.

## Pilot design (see `docs/pre_analysis_plan.md`)
- Randomise by property, stratified by market × value band.
- **Month 6:** acceptance must rise significantly (powered for 8.5% → 9.6%).
- **Month ~16, plus resale follow-up:** profit per offer must not fall by more than $500 (non-inferiority).
- **Volume constraint:** these five markets had ~93 sales/month, far below the ~4,000 eligible offers/month the timeline assumes. Run the same protocol in eligible markets across several metros, or accept a longer pilot.
- If the policy is later rolled out market by market, **randomise the launch order** and keep holdout markets. Simulation shows market-level before/after analysis can be badly wrong (+69% or −66% bias) when launches are not random or a local shock coincides.

## Stop if
- The share of loss-making purchases in the new arm exceeds control by more than 5 percentage points.
- Local resale prices in a pilot market fall more than 2.9%.
- Valuation bias in a pilot market moves outside ±3%.
- Acceptance among the least-certain homes rises (the policy should be more cautious there).
- Capital exceeds the approved cap.

## What would change this recommendation
- **Hold off** if pilot markets or the county price index turn down before launch, or if model bias drifts past ±3%.
- **Redesign** if acceptance rises but profit fails non-inferiority: deeper discounts on uncertain homes, or excluding the least-certain fifth.
- **Expand** if both tests pass with no stop rule triggered, starting with a second wave in harder markets.

*Limitations: seller acceptance, holding, renovation and resale outcomes are simulated assumptions; real seller response and business impact require company data or the pilot itself.*
