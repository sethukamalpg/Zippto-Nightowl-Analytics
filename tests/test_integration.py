"""Compare the published Night Owl outputs with the original Phase 1 pipeline."""
from itertools import product
import re
import unittest

import duckdb
import numpy as np
import pandas as pd

from analysis.run_business_queries import queries
from analysis.unit_economics import ROOT, setup


NIGHTOWL = ROOT / "nightowl"
RESULTS = NIGHTOWL / "results"


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase = duckdb.connect(config={"threads": 4})
        cls.addClassCleanup(cls.phase.close)
        setup(cls.phase)

    def test_published_queries_and_both_sets_of_answers(self):
        sql = NIGHTOWL / "sql"
        source = (sql / "answers.sql").read_text(encoding="utf-8")
        statements = re.findall(r"^-- Q(\d+) [^\n]+\n([^;]+;)", source, re.M)
        published = pd.read_csv(RESULTS / "answers.csv").set_index("Q")
        phase_queries = queries()
        self.assertEqual([int(q) for q, _ in statements], list(phase_queries))
        self.assertEqual(list(published.index), list(phase_queries))
        with duckdb.connect(config={"threads": 4}) as release:
            release.execute("SET file_search_path = ?", [ROOT.as_posix()])
            clean = (sql / "clean.sql").read_text(encoding="utf-8")
            release.execute(clean.replace("'data/", "'data/raw/"))
            for number, statement in statements:
                q = int(number)
                with self.subTest(question=q):
                    self.assertEqual(statement.splitlines(), published.at[q, "SQL"].splitlines())
                    result = release.execute(statement).df()
                    rows = result.values.tolist()
                    answer = " | ".join(", ".join(map(str, row)) for row in rows)
                    self.assertEqual(answer, published.at[q, "answer"])
                    expected = self.phase.execute(phase_queries[q]).fetchall()
                    # Release SQL rounds for display. Phase 1 retains full precision.
                    places = {3: 4, 4: 2, 5: 4, 6: 2, 7: 2, 8: 4, 9: 4}
                    for row, original in zip(rows, expected, strict=True):
                        for i, (value, ref) in enumerate(zip(row, original, strict=True)):
                            if q == 12:
                                self.assertAlmostEqual(value, ref, places=6 if i < 2 else 4)
                            elif q in places and isinstance(value, float):
                                self.assertAlmostEqual(value, ref, places=places[q])
                            else:
                                self.assertEqual(str(value), str(ref))

    def test_every_dashboard_row_against_phase_one(self):
        # This extract has no idle shifts. Empty-shift accounting is tested separately.
        self.assertEqual(self.phase.execute("SELECT sum(empty_cost) FROM ledger").fetchone()[0], 0)
        dims = ["city", "store", "wk", "dt", "band", "arm"]
        views = pd.read_parquet(RESULTS / "views.parquet")
        self.assertFalse(views.duplicated(dims).any())
        frames = []
        for geo, time, band, arm in product(range(3), range(3), range(2), range(2)):
            if time == 2 and geo != 2:
                continue
            keys = [("city" if geo else "'All'"), ("store_id" if geo == 2 else "'All'"),
                    ("week_start::VARCHAR" if time else "'All'"),
                    ("order_date::VARCHAR" if time == 2 else "'All'"),
                    ("hour_band" if band else "'All'"), ("experiment_group" if arm else "'All'")]
            select = ", ".join(f"{expr} AS {name}" for expr, name in zip(keys, dims))
            # Count distinct buyers within each slice, including within a single day.
            frames.append(self.phase.execute(f"""
                WITH purchases AS (
                    SELECT {select}, customer_id, count(*) AS n, sum(on_time) AS punctual,
                        sum(gmv) AS gross, sum(refund_amount) AS refunds,
                        sum(order_contribution) AS margin, sum(net_revenue) AS rev,
                        sum(rider_cost) AS rides, sum(packaging_cost) AS packaging,
                        sum(allocated_cost) AS shifts
                    FROM priced GROUP BY ALL
                )
                SELECT city, store, wk, dt, band, arm, sum(n) AS orders, count(*) AS buyers,
                       countif(n >= 2) AS repeats, sum(punctual) AS ontime, sum(gross) AS gmv,
                       sum(refunds) AS refund, sum(margin) AS cm, sum(rev) AS revenue,
                       sum(rides) AS rider, sum(packaging) AS pack, sum(shifts) AS fixed
                FROM purchases GROUP BY ALL
            """).df())
        expected = pd.concat(frames, ignore_index=True)
        pd.testing.assert_frame_equal(views.sort_values(dims, ignore_index=True),
                                      expected.sort_values(dims, ignore_index=True),
                                      check_dtype=False, atol=1e-6, rtol=0)

    def test_daytime_cohorts(self):
        expected = self.phase.execute("""
            WITH activity AS (
                SELECT a.customer_id,
                       count(*) FILTER (WHERE since_launch AND hour_band='Night') > 0 AS converted,
                       count(*) FILTER (WHERE NOT since_launch AND hour_band='Day') AS prior_day,
                       count(*) FILTER (WHERE since_launch AND hour_band='Day') AS later_day
                FROM assignments a LEFT JOIN cleaned USING (customer_id) GROUP BY a.customer_id
            )
            SELECT converted::INT, count(*), avg(prior_day), avg(later_day),
                   avg(later_day - prior_day) FROM activity GROUP BY converted ORDER BY 1
        """).df()
        cohorts = pd.read_csv(RESULTS / "daytime.csv").sort_values("converted")
        np.testing.assert_allclose(cohorts, expected, atol=1e-8, rtol=0)

    def test_forecast_from_observed_weeks(self):
        series = self.phase.execute("""
            SELECT week_start, count(*) AS n FROM launched WHERE hour_band='Night'
            GROUP BY week_start ORDER BY week_start
        """).df().set_index("week_start").n
        backtest = pd.read_csv(RESULTS / "backtest.csv")
        np.testing.assert_array_equal(backtest.actual, series.iloc[4:])
        np.testing.assert_array_equal(backtest.naive, series.iloc[3:-1])
        np.testing.assert_allclose(backtest.mean4, series.rolling(4).mean().iloc[3:-1])
        errors = backtest[["naive", "mean4"]].sub(backtest.actual, axis=0).abs().mean()
        forecast = pd.read_csv(RESULTS / "forecast.csv", parse_dates=["week"])
        dates = pd.date_range(series.index[-1], periods=5, freq="7D")[1:]
        self.assertEqual(forecast.week.tolist(), dates.tolist())
        baseline = series.iloc[-1] if errors.naive < errors.mean4 else series.tail(4).mean()
        np.testing.assert_allclose(forecast.night_orders, baseline)
        np.testing.assert_allclose(forecast.mean4_scenario, series.tail(4).mean())
