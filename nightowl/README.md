# Zippto Night Owl

**Pause expansion and end the blanket delivery-fee waiver.** Across eight weeks, 29,343 night deliveries generated a ₹631,513 contribution loss. Bengaluru was closest to break-even. Test paid service there and check whether reducing overnight coverage elsewhere can save real shift costs.

[Live Streamlit dashboard](https://zippto-nightowl-sethukamal.streamlit.app/) · [Report and one-page CFO memo](Zippto-Night-Owl.pdf) · [Answer table with SQL](results/answers.csv) · [Cleaning SQL](sql/clean.sql) · [Business queries](sql/answers.sql)

## What to check

1. In **Performance** choose Night, then Hyderabad. Confirm 5,061 orders and a ₹52.14 loss per delivery. Select a store to inspect dates and download its daily totals.
2. In **Experiment**, compare the 14.85% order lift with the ₹12.48 fall in variable contribution per assigned customer. The [independent trial check](../review/m4_independent.py) uses the original source data.
3. **Demand** covers daytime purchasing and the four-week forecast. **Ask the data** uses a fixed list of metrics. **SQL & report** contains each answer with its executable query.

## Run the dashboard

The Streamlit dashboard reads aggregate results only. From the repository root, after activating your environment, run

```powershell
python -m pip install -r nightowl/requirements.txt
python -m streamlit run nightowl/app.py
```

Deploy the same entry point on Streamlit Community Cloud with Python 3.12. No secrets or raw customer data are needed. Select a city, hour band, Monday week start or experiment group, then open a store's daily detail. The trend and store performance follow the filters. Experiment, Demand, SQL and Report use the fixed populations defined by the brief.

Buyer counts and repeat rates are recalculated at each supported grouping in make_views.py. The dashboard reads the resulting 405 overall filter combinations and store-level summaries. It never sums distinct buyers across overlapping time periods. The rule-based chat accepts one metric at a time, e.g. "Lowest night margin by city" or "Night orders in Mumbai in week 2".

## Reproduce the results

Download the [official v1.1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and save it as dataset.zip at the repository root. The raw extract is excluded from version control. The archive used for this analysis has SHA-256 `51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e`.

```powershell
python -m pip install -r nightowl/analysis-requirements.txt
python nightowl/build.py dataset.zip
python nightowl/verify.py
python nightowl/check_experiment.py dataset.zip
python nightowl/test_app.py
```

Alternatively, if the raw files already exist in data/raw, omit the ZIP argument for both build.py and check_experiment.py. The dashboard verification builds its own tables, so it can be checked independently of the main analysis. With a ZIP, the first build extracts the seven required input files under nightowl/data/. Later runs can omit the ZIP argument for both build.py and check_experiment.py. To inspect the SQL interactively, execute sql/clean.sql followed by sql/answers.sql in the same DuckDB session from the nightowl folder after extracting the ZIP. The PDF is a snapshot of v1.1. The build regenerates the CSVs and dashboard data. The independent checks use pandas, a second city lookup through customers, ID-based deduplication and one fixed-cost bill for the full network.

## Reading the evidence

- **Quality.** See results/audit.csv and results/cities.csv. A UTC timestamp ends in Z. Convert it before deciding the week, launch date or hour band. Night is [00:00, 04:00) IST. An order and its refund have different event IDs. The refund ID ends in -R.
- **Economics.** See results/economics.csv. Multiply GMV less discount by 0.22, then add the collected fee. Subtract hourly rider cost, ₹7 packaging and each order’s share of ₹2,300 for its store-night. The calendar retains empty shifts. Net GMV deducts refunds separately, following the provided revenue rule.
- **Experiment.** See results/randomisation.csv, balance.csv, effects.csv, adjusted.csv and weekly.csv. The main metric divides night orders by everyone assigned, including non-buyers. Conversion is any night delivery. Changes are free minus control. The percentage lift row uses a log-ratio standard error. Other rows use user-level standard errors in the units displayed. Intervals are pointwise. The early/late test takes each user’s change before comparing arms.
- **Secondary analyses.** See results/daytime.csv, backtest.csv and forecast.csv. Comparing night buyers with others is descriptive. The forecast repeats the last observed week, which beat the trailing four-week average on four rolling checks.
- **AI assistance.** AI helped write the queries, code and report. An early chart tried to use .dt on Python date objects and failed during the app test. The revised dashboard parses weekly labels with pandas.Timestamp. In the independent experiment review an earlier draft reused conversion rates in a frequency calculation. check_experiment.py checks that the late-minus-early result agrees with the weekly order differences. verify.py independently checks the twelve results and all 405 filter combinations against the source data. test_app.py covers interactive filters, store selection, reset and chat.

## Quick checks

| Selection | Orders | CM per delivery |
| --- | ---: | ---: |
| All since launch | 173,726 | ₹77.13 |
| Night | 29,343 | −₹21.52 |
| Night in Hyderabad | 5,061 | −₹52.14 |
| Day | 144,383 | ₹97.17 |
