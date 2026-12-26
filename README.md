# Zippto NightOwl Analytics

Can late-night grocery deliveries cover their costs? Phase 1 measures contribution in four cities, checks repeat ordering and compares night orders per assigned user in the free-delivery experiment.

## Reproduce in Windows PowerShell

Use the existing Python 3.13 environment. Pandas and NumPy handle validation, PyArrow stores typed Parquet data and DuckDB runs the SQL in memory. The standard library supplies unittest.

```powershell
Set-Location E:\Zippto_Owl_Analytics
# Only if the existing environment needs dependencies
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe run_pipeline.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

With the environment active, the entry point is `python run_pipeline.py`. Running it refreshes the processed files and reports. Run it before the tests because the integration checks read those outputs. The optional `python analysis/data_exploration.py` prints the raw profiles.

## Inputs and scope

Keep the supplied v1.1 files under `data/raw/`. The data directory is ignored by Git. The 16 weeks cover 3 August through 22 November 2026 IST. Launch was midnight on 28 September. Night runs from midnight up to but excluding 04:00. All other hours are Day.

- `orders.csv` contains deliveries, cancellations and separate refund events.
- `stores.csv`, `customers.csv` and `riders.csv` supply dimension keys and cities. Stores also identify night eligibility.
- `experiment_assignment.csv` supplies the full user population and group labels.
- `cost_sheet.json` and `cost_rider_by_hour.csv` supply costs and the revenue rule.
- The raw README describes coverage and `questions.md` supplies the wording used in the answer table.

## Walkthrough

1. [Cleaning](analysis/data_cleaning.py) checks required fields, keys, amounts and statuses. Convert only legacy timestamps ending in Z to Kolkata time. App timestamps are already local. Store both as local wall time. Map cities through stores and cross-check customers and riders. Missing customer IDs are allowed only on test rows.
2. Compare all normalized event fields except the source label. Count exact repeats separately. Conflicting IDs stop the run. Remove test traffic, keep delivered orders and link negative refunds by stripping only the last `-R`. Reject unmatched and excessive refunds. Report refunds against the original delivery date and band.
3. Keep blank promo codes because the discount is recorded separately. Missing delivery minutes occur only on cancellations and refunds. Derive local date, hour, Monday week start, band, launch flag, on-time flag (actual minutes <= promise), refund amount, net GMV and experiment group. Write `data/processed/cleaned_orders.csv` and `cleaned_orders.parquet`.
4. [Setup](sql/setup.sql) reads Parquet and the supplied rates. [Unit economics](sql/unit_economics.sql) builds a calendar from the documented window. Refunds that arrive after the final Sunday do not add an operating night.
5. [Business queries](sql/business_questions.sql) use all weeks for Q1, raw rows for Q10 and Q11 and post-launch deliveries for the remaining questions. Q12 starts with every assignment and left joins night deliveries. Counting matched order IDs gives inactive users zero orders. Lift equals 100 times the difference in group rates divided by the control rate.

To inspect SQL manually, run setup.sql and unit_economics.sql in that order from the project root in one DuckDB session, then execute any numbered query. The Python runner executes the same query strings that it exports.

## Contribution calculation

All money is INR. The supplied configuration gives the following rules.

- Net GMV = gross GMV minus linked refunds.
- Net revenue = 0.22 times (gross GMV minus discount) plus delivery fee. Refunds affect net GMV only under the supplied rule.
- Variable contribution = net revenue minus rider cost for the IST hour minus 7 for packaging.
- Each enabled store costs 2,300 per night. Split that amount equally across its own night deliveries on that date. Daytime orders receive zero. Empty nights keep the full amount in the ledger.
- City contribution = total variable contribution minus the city's ledger cost for the band. Summing the ledger once avoids duplicating charges. Divide by total deliveries for contribution per order.
- Break-even orders per store-night = 2,300 divided by average city night variable contribution per order, rounded up. This assumes the observed mix holds and requires a positive variable contribution.

## Findings from the supplied dataset

Night contribution was negative in every city. Bengaluru was closest to break-even. Hyderabad lost the most per delivery and Gurugram lost the most in total. Most night buyers ordered again. Free-delivery users placed more night orders per assigned user. These descriptive measures alone cannot establish incremental lifetime value or statistical significance.

- [Data quality and reconciliation](reports/data_quality_report.md)
- [City and band economics](reports/unit_economics.md) and [store-night ledger](reports/store_night_ledger.csv)
- [All 12 answers and SQL](reports/business_answers.md)

CSV exports accompany each report. SQL aggregates use decimal amounts and unrounded ratios. The Markdown tables round for reading.

## Validation

The tests independently regroup orders in Pandas, recompute revenues and costs using the raw configuration, verify experiment denominators and check exported answers against DuckDB. Boundary cases cover midnight, 04:00 and launch. A synthetic store with two deliveries on one night and zero the next checks that both nights are charged exactly once. The pipeline also verifies that allocated and empty-night costs reconcile to the eligible calendar.
