# Zippto NightOwl Analytics | India AI Open, Round 2

[Live dashboard](https://zippto-nightowl-sethukamal.streamlit.app/) · [Final report and one-page CFO memo](nightowl/Zippto-Night-Owl.pdf) · [12 answers with SQL](nightowl/results/answers.csv)

**Pause expansion and end the blanket ₹25 fee waiver.** Night deliveries lost ₹631,513.43 over eight weeks. Free delivery raised orders per assigned customer by 14.85% but reduced variable contribution by ₹12.48 per customer.

Can night delivery cover its costs? Do customers return? Does waiving the fee pay for itself? The first two questions use operating data. The third uses a randomized trial.

## Findings and recommended action

After launch, 29,343 night deliveries generated ₹1,429,286.57 before store costs. The fixed bill was ₹2,060,800 across 896 store-nights. Stores averaged 32.75 deliveries a night and needed about 48 at the network's observed mix. All four cities lost money overnight.

| City | Night orders | Contribution per order | Next step |
| --- | ---: | ---: | --- |
| Bengaluru | 10,070 | −₹1.77 | Pilot paid service. The city averaged 45 orders per shift against 47 needed. |
| Mumbai | 8,973 | −₹9.41 | Test a smaller overnight footprint. |
| Gurugram | 5,239 | −₹50.65 | Prioritize shifts with avoidable costs. This city had the largest total loss. |
| Hyderabad | 5,061 | −₹52.14 | Test consolidation where staffing costs can be saved. |

Compare matched store clusters over four weeks. Expand only where actual shift costs are covered and on-time delivery stays near 80.31%. Monitor refunds and daytime demand. Closing a shift may leave staffing costs in place or drive buyers away.

## Project structure

| Path | Role |
| --- | --- |
| [nightowl/](nightowl/README.md) | Primary submission. DuckDB SQL and Python build the dashboard data and statistical results. Streamlit and Plotly render [the app](nightowl/app.py). The PDF is a static v1.1 snapshot. |
| [run_pipeline.py](run_pipeline.py), [analysis/](analysis/), [sql/](sql/) | Original Phase 1 implementation. pandas, NumPy and PyArrow clean and store orders locally. DuckDB independently calculates the ledger and all 12 answers. |
| [reports/](reports/) | Phase 1 Markdown and CSV reports for [quality](reports/data_quality_report.md), [economics](reports/unit_economics.md), [store-nights](reports/store_night_ledger.csv) and [business questions](reports/business_answers.md). |
| [review/](review/m4_readout.md) | Historical independent M4 review. [The script](review/m4_independent.py) reads the original extract and uses pandas and SciPy. |
| [tests/](tests/), [verify.py](nightowl/verify.py), [check_experiment.py](nightowl/check_experiment.py) | Phase 1 unit tests, cross-pipeline comparisons and separate source-based checks. |

## Inputs and scope

Keep the nine supplied v1.1 files in the Git-ignored `data/raw/` folder. Coverage runs from 3 August through 22 November 2026. Launch was 28 September at 00:00 IST. Night is 00:00 to 03:59 IST. Day begins at 04:00.

- `orders.csv` contains deliveries, cancellations and separate refund events.
- `stores.csv`, `customers.csv` and `riders.csv` supply dimension keys and cities. Stores also identify night eligibility.
- `experiment_assignment.csv` supplies the full user population and group labels.
- `cost_sheet.json` and `cost_rider_by_hour.csv` supply costs and the revenue rule.
- The raw README describes coverage and `questions.md` supplies the wording used in the answer table.

## Cleaning and reconciliation

1. [Release SQL](nightowl/sql/clean.sql) adds 330 minutes to UTC stamps ending in `Z`. [Phase 1](analysis/data_cleaning.py) uses `Asia/Kolkata`. App timestamps already use IST. Both use store city, correcting 102,359 labels. Phase 1 cross-checks riders, customers, keys, amounts and statuses.
2. Of 340,249 rows, 1,133 repeat exactly and 2,569 match after normalization and removal of the source label. Conflicting IDs stop the build. Removing 3,702 duplicates, 900 unique tests and 8,661 cancellations leaves 326,986 events.
3. Strip the final `-R` and attach 10,005 refunds to the original deliveries. All match and none exceed the original GMV. This leaves **316,981 delivered orders**, including **173,726 since launch**. Blank promo codes are valid because discounts are separate. Only cancellations and refunds lack delivery times.
4. Phase 1 saves local dates, Monday week starts, bands, launch and on-time flags, refunds, net GMV and assignment in CSV and Parquet under `data/processed/`. The release reads raw files independently.

## Contribution per delivery

- **Net GMV** = gross GMV − linked refunds.
- **Net revenue** = 0.22 × (gross GMV − discount) + delivery fee, following the cost sheet.
- **Variable contribution** = net revenue − hourly rider rate (₹58 overnight, ₹34 or ₹42 by day) − ₹7 packaging.
- **Contribution per order** = (total variable contribution − store cost) / deliveries. Each of 16 enabled stores costs ₹2,300 per night for 56 nights. Day orders receive no charge.
- **Break-even orders per shift** = ₹2,300 divided by positive average night variable contribution per order, rounded up at the observed city mix.

Phase 1 deducts the fixed ledger once per city. The release splits each shift equally among its deliveries and adds a cost-only row for an empty night. Late refunds never extend the operating calendar.

## Twelve business questions

The [release queries](nightowl/sql/answers.sql) and [Phase 1 queries](sql/business_questions.sql) use the same question numbers. Q1 covers all 16 weeks, Q10–11 use raw events and the others cover deliveries since launch. Paired figures list night first, then day.

| Q | Question | Answer |
| ---: | --- | --- |
| 1 | How many clean deliveries? | 316,981 |
| 2 | Which cities lead on net GMV? | Bengaluru ₹32,123,771.74, Mumbai ₹29,164,027.49, Gurugram ₹17,017,372.66, Hyderabad ₹16,815,852.52 |
| 3 | What share of deliveries were at night? | 16.89% (29,343 night and 144,383 day) |
| 4 | What was gross average order value? | ₹475.08 / ₹575.30 |
| 5 | What share arrived within the promise? | 80.31% / 66.58% |
| 6 | What was contribution per order including idle shifts? | −₹21.52 / +₹97.17 |
| 7 | Which city had the lowest night contribution per order? | Hyderabad, −₹52.14 |
| 8 | How many night buyers ordered at night at least twice? | 7,687 of 8,968 (85.72%) |
| 9 | What share of gross GMV was refunded? | 2.72% / 1.81% |
| 10 | How many duplicate rows were removed? | 3,702 |
| 11 | How many raw timestamps were UTC? | 102,224 |
| 12 | How many night orders per assigned customer and what lift? | Free 0.746706, control 0.650129, lift +14.85% |

## Free-delivery experiment

The intention-to-treat comparison keeps all 42,000 assigned customers, including non-buyers. The 20,902 control users placed 13,589 night orders. The 21,098 free-delivery users placed 15,754. Relative lift is 100 × (free rate / control rate − 1), using unrounded rates.

The [estimates](nightowl/results/effects.csv) use customer-level standard errors, a log ratio for lift and the delta method for ratios. The lift's 95% interval was **10.09% to 19.83%** (two-sided p < 0.001). Variable contribution fell **₹12.48 per assigned user** (95% interval −₹14.16 to −₹10.80). Shifts were shared across arms. Both groups could order at night, so the test isolates the waiver at unchanged capacity.

Assignment counts and city mix were consistent with randomization. Adjusting for a small account-age imbalance, city and prior activity gave a similar increase of 0.0968 orders per user. The weekly order gap fell from 18.03 to 6.11 per 1,000 users between the first and last four weeks. Conversion and basket size changes were inconclusive. Secondary comparisons are exploratory.

## Dashboard and bonus analyses

- **Performance** filters by city, hour band, Monday week start and assignment. Select Night, Hyderabad, Free Delivery and 28 Sep to see 392 orders. Choose SHYD01 for 104 across seven daily rows. Repeat counts use distinct buyers within each selection. Experiment, Demand and SQL retain their stated populations.
- **Daytime behaviour** compares equal eight-week periods. After launch, night buyers averaged 3.439 day orders and other customers 3.437. The cohorts are self-selected. [Cohort data](nightowl/results/daytime.csv)
- **Four-week forecast** from 22 November projects 3,538 night orders a week, 14,152 total. Repeating the last week beat a four-week moving average on four rolling one-step checks (mean absolute error 55 vs 89.125). Only eight weeks of history are available. Fees and coverage are assumed unchanged. [Forecast](nightowl/results/forecast.csv) · [Backtest](nightowl/results/backtest.csv)
- **Ask the data** uses [rule-based lookup](nightowl/questions.py) for supported metrics. Try “Night orders in Mumbai in week 2” or “Lowest night margin by city”.

## Run on Windows

From the repository root, use Python 3.13. Create the environment only if missing. The [pinned requirements](requirements.txt) cover both pipelines and the dashboard.

```powershell
Set-Location E:\Zippto_Owl_Analytics
if (!(Test-Path .\.venv\Scripts\python.exe)) { py -3.13 -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -m pip check
```

**Dashboard only.** The tracked [aggregate data](nightowl/results/views.parquet), CSVs and PDF are sufficient. A dashboard-only installation can use [nightowl/requirements.txt](nightowl/requirements.txt). The live entry point is `nightowl/app.py` on `release/nightowl-dec26`.

```powershell
& $py -m streamlit run nightowl/app.py
```

**Rebuild and test.** Keep the v1.1 inputs together under `data/raw/`, including `questions.md`. The release build prefers `nightowl/data/` when an earlier ZIP extraction exists. Use one consistent extract. Stop Streamlit with Ctrl+C before rebuilding.

```powershell
& $py run_pipeline.py
& $py nightowl/build.py
& $py -m unittest discover -s tests -v
& $py nightowl/verify.py
& $py nightowl/check_experiment.py
& $py nightowl/test_app.py
```

Phase 1 refreshes processed data and reports. The optional `& $py analysis/data_exploration.py` profiles the sources. Rebuilding can change ledger row order and Parquet bytes through floating-point aggregation. Compare values before committing regenerated files.

For interactive DuckDB use, run [setup](sql/setup.sql), then [unit economics](sql/unit_economics.sql) in one session from the root after Phase 1. For the release, run [clean.sql](nightowl/sql/clean.sql) before [answers.sql](nightowl/sql/answers.sql) in a separate session. With root-level inputs, replace the `'data/` prefix in the cleaning SQL with `'data/raw/` in memory as the [integration tests](tests/test_integration.py) do.

## AI assistance and verification

AI assisted with SQL, statistical analysis, app code, documentation, integration and tests. The release notes record a chart failure caused by using `.dt` on Python dates. The app now converts week labels with `pandas.Timestamp`. The independent review records a draft that reused conversion data for frequency. The M4 check compares the corrected early/late estimate with the weekly order differences.

SQL and Python compute the figures. The dashboard uses precomputed aggregates and rules with no model calls. The 14 Phase 1 tests cover cleaning boundaries, refunds, empty shifts, economics and answers. Four integration tests compare both query sets, every dashboard row, daytime cohorts and the forecast. Separate scripts check all 405 top-level filter combinations, trial statistics and Streamlit interactions. These automated checks make no claim of personal verification.
