# Home Offer Pricing & Experimentation Lab

## Data cleaning: key findings
- 2.45M recorded sales reduced to **240,150 arm's-length single-family sales (Jan 2015 - Dec 2026)**. Full step-by-step funnel: `reports/cleaning_funnel.md`.
- **Deed-coding change in 2020:** King County shifted market sales from *Statutory Warranty Deed* (code 3) to *Warranty Deed* (code 2). Filtering on code 3 alone silently dropped ~95% of 2021-2026 sales. Both codes are now included.
- **Point-in-time features:** building data reflects today's home. Sales where the home was built or renovated after the sale date, or flagged "characteristics changed since sale", are excluded to prevent leakage.
- **Recording lag:** Oct-Nov 2026 volumes are ~30% below the prior year vs ~6% for Aug-Sep, so they are incomplete. **Holdout = Apr 1 - Sep 30, 2026; training = sales through Mar 31, 2026.**
