# M4 independent experiment readout (review draft)

Computed from original Zippto v1.1, not from the unavailable local Phase 1 files. Review before integration. AI-assisted calculations; do not claim that you personally ran or verified them until you do.

Raw rows 340,249; duplicate IDs 3,702; raw UTC rows 102,224; valid deliveries 316,981; assigned 42,000.

Assignment: control 20,902, free 21,098; 50:50 exact binomial p=0.341349. No duplicate assignments; every assignment begins on launch date.

City balance chi-square p=0.492489.

| Baseline | Control mean | Free mean | Standardized difference (free-control) |
|---|---:|---:|---:|
| pre_count | 3.41412 | 3.40757 | -0.00215 |
| pre_gmv | 1972.91063 | 1961.77944 | -0.00607 |
| tenure | 256.56880 | 253.61717 | -0.02555 |

## Effects (free minus control)

| Metric | Control | Free | Difference | 95% CI low | 95% CI high | Two-sided p |
|---|---:|---:|---:|---:|---:|---:|
| Night orders per assigned user (primary) | 0.650129 | 0.746706 | 0.0965767 | 0.0669603 | 0.126193 | 1.64359e-10 |
| Night conversion (fraction) | 0.21175 | 0.215281 | 0.003531 | -0.00430738 | 0.0113694 | 0.377273 |
| Night orders per buyer | 3.07027 | 3.46852 | 0.398249 | 0.329154 | 0.467345 | 1.3587e-29 |
| Night AOV INR | 474.543 | 475.536 | 0.993219 | -4.20656 | 6.19299 | 0.708119 |
| Night GMV per assigned user INR | 308.514 | 355.085 | 46.5714 | 32.0307 | 61.1121 | 3.43937e-10 |
| Night repeat among buyers (fraction) | 0.83258 | 0.88111 | 0.0485294 | 0.034052 | 0.0630069 | 5.02988e-11 |
| Night refund rate (fraction) | 0.0273491 | 0.0270485 | -0.000300636 | -0.00384101 | 0.00323974 | 0.867814 |
| Night on-time rate (fraction) | 0.802561 | 0.803605 | 0.00104454 | -0.00809394 | 0.010183 | 0.822734 |
| Variable CM per order INR | 61.9853 | 37.2584 | -24.7269 | -25.8681 | -23.5857 | <1e-300 |
| Variable CM per assigned user INR | 40.2984 | 27.8211 | -12.4774 | -14.1554 | -10.7993 | 4.11388e-48 |
| Refund-adjusted variable CM per assigned user (sensitivity) INR | 38.4422 | 25.7081 | -12.7341 | -14.3469 | -11.1214 | 5.04799e-54 |
| Allocated CM per order, active nights INR | -8.31492 | -32.9137 | -24.5987 | -26.1694 | -23.0281 | 6.34178e-207 |
| Allocated CM per assigned user, full-cost scenario INR | -5.40577 | -24.5768 | -19.1711 | -20.5 | -17.8422 | 6.92128e-176 |
| Day orders per assigned user | 3.4213 | 3.45393 | 0.0326299 | -0.0259769 | 0.0912367 | 0.275164 |

Primary totals: control 13,589, free 15,754. Relative lift 14.8550% (95% CI 10.09% to 19.83%).

Observed fees: control: INR 339,725.00, free_delivery: INR 0.00.
Fee compliance: control: 100.00%, free_delivery: 100.00%.
All-night contribution per order (cost-sheet definition): INR -21.52.
Nonempty store-nights 896, empty 0; unused fixed cost INR 0.00. Active-night cost allocated once by order; unused cost in illustrative full-cost scenario allocated equally per assigned user; not a causal cost change.

## Novelty: weekly orders per assigned user

| Week | Control | Free | Difference | 95% CI low | 95% CI high | p |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.0793704 | 0.108399 | 0.0290285 | 0.0222365 | 0.0358205 | 5.43637e-17 |
| 2 | 0.078892 | 0.100341 | 0.0214493 | 0.0149091 | 0.0279895 | 1.29292e-10 |
| 3 | 0.0851115 | 0.0953645 | 0.010253 | 0.00365191 | 0.0168541 | 0.00233203 |
| 4 | 0.0790355 | 0.0904351 | 0.0113996 | 0.00511404 | 0.0176852 | 0.000378427 |
| 5 | 0.0801359 | 0.0883022 | 0.00816634 | 0.00185355 | 0.0144791 | 0.0112289 |
| 6 | 0.0814755 | 0.0916675 | 0.010192 | 0.00381118 | 0.0165728 | 0.00174401 |
| 7 | 0.0818582 | 0.0879704 | 0.00611223 | -0.000305592 | 0.01253 | 0.0619474 |
| 8 | 0.0842503 | 0.084226 | -2.4318e-05 | -0.00631668 | 0.00626804 | 0.993956 |

Weekly conversion by assigned user (descriptive):

| Week | Control | Free | Difference | 95% CI low | 95% CI high | p |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.0661181 | 0.0857427 | 0.0196246 | 0.0145627 | 0.0246866 | 2.99097e-14 |
| 2 | 0.0674577 | 0.0814295 | 0.0139719 | 0.00895363 | 0.0189901 | 4.84036e-08 |
| 3 | 0.0708545 | 0.0766897 | 0.00583527 | 0.000835874 | 0.0108347 | 0.0221549 |
| 4 | 0.0674577 | 0.0748412 | 0.00738356 | 0.00246722 | 0.0122999 | 0.00324411 |
| 5 | 0.0678404 | 0.0731349 | 0.0052945 | 0.000398939 | 0.0101901 | 0.0340296 |
| 6 | 0.0688929 | 0.07541 | 0.00651706 | 0.00156871 | 0.0114654 | 0.00984145 |
| 7 | 0.0676969 | 0.0719026 | 0.00420568 | -0.000667906 | 0.00907926 | 0.0907624 |
| 8 | 0.0716678 | 0.0692483 | -0.00241951 | -0.0073149 | 0.00247588 | 0.332687 |

Late minus early weekly frequency per user, compared between groups (customer-level interaction):

| Metric | Control | Free | Difference | 95% CI low | 95% CI high | p |
|---|---:|---:|---:|---:|---:|---:|
| Weeks 5–8 minus weeks 1–4 | 0.00132762 | -0.0105934 | -0.011921 | -0.0159264 | -0.00791567 | 5.42836e-09 |

Draft recommendation: the waiver raises order frequency but not clearly conversion or AOV, and reduces variable contribution per assigned user. The late-vs-early effect change supports a fading demand effect. Consider a smaller or targeted fee discount and a longer randomized experiment; do not equate volume with profit.

## AI verification log (draft for review)
An AI-assisted intermediate script reused the weekly-conversion arrays for the late-vs-early frequency test after adding a conversion table. Inspection of the output exposed week 8 conversion values in the interaction row. The variables were renamed to separate the two outcomes, the script rerun twice, and the corrected difference, about -0.01192 orders per assigned user per week, was checked. Counts, primary lift and all-night contribution were also matched against the reported Phase 1 results. The entrant should reproduce these checks before claiming personal verification.

Method: ITT includes all randomized users including zeros. Ratios use customer-level delta method; intervals are approximate normal 95% CIs. Secondary p-values are exploratory and unadjusted; randomization balance tests cannot prove no confounding. Compare fee-waiver variable margin separately from opening-night profitability. Margin uses the cost-sheet definition; a separate refund-adjusted variable-margin sensitivity subtracts 22% of the linked refund amount. Reconcile both with Phase 1 before final use. No raw or customer-level output published.
