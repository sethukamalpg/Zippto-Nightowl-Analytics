import unittest

import duckdb
import numpy as np
import pandas as pd

from analysis.data_exploration import PROCESSED, RAW, REPORTS
from analysis.run_business_queries import queries, setup


class QueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orders = pd.read_parquet(PROCESSED / "cleaned_orders.parquet")
        cls.launched = cls.orders[cls.orders.since_launch]
        cls.night = cls.launched[cls.launched.hour_band.eq("Night")]
        with duckdb.connect() as db:
            setup(db)
            cls.results = {q: db.execute(sql).fetchall() for q, sql in queries().items()}

    def test_sql_and_report(self):
        report = pd.read_csv(REPORTS / "business_answers.csv")
        self.assertEqual(report["Exact SQL"].tolist(), list(queries().values()))
        self.assertEqual(len(report), 12)
        for q, rows in self.results.items():
            for row in rows:
                for value in row:
                    formatted = str(value) if isinstance(value, (str, int)) else format(value, ",.6f" if q == 12 else ",.2f")
                    self.assertIn(formatted, report["Calculated answer"].iloc[q-1])

    def test_orders_and_customers(self):
        result = self.results
        self.assertEqual(result[1][0][0], len(self.orders))
        ranked = self.launched.groupby("city").net_gmv.sum().sort_values(ascending=False)
        self.assertEqual(list(dict(result[2])), ranked.index.tolist())
        np.testing.assert_allclose([float(v) for _, v in result[2]], ranked, rtol=0, atol=1e-6)
        self.assertAlmostEqual(result[3][0][0], 100 * len(self.night) / len(self.launched))
        self.assertAlmostEqual(result[8][0][0], 100 * self.night.customer_id.value_counts().ge(2).mean())
        for band, group in self.launched.groupby("hour_band"):
            self.assertAlmostEqual(dict(result[4])[band], group.gmv.mean())
            self.assertAlmostEqual(dict(result[5])[band], 100 * group.on_time.mean())
            self.assertAlmostEqual(dict(result[9])[band], 100 * group.refund_amount.sum() / group.gmv.sum())

    def test_margins(self):
        data = pd.read_csv(REPORTS / "unit_economics.csv")
        for band, group in data.groupby("hour_band"):
            self.assertAlmostEqual(dict(self.results[6])[band], group.contribution.sum() / group.orders.sum())
        lowest = data[data.hour_band.eq("Night")].nsmallest(1, "cm_per_order").iloc[0]
        self.assertEqual(self.results[7][0][0], lowest.city)
        self.assertAlmostEqual(self.results[7][0][1], lowest.cm_per_order)

    def test_raw_counts(self):
        raw = pd.read_csv(RAW / "orders.csv", usecols=["order_id", "source_system"])
        self.assertEqual(self.results[10][0][0], raw.order_id.duplicated().sum())
        self.assertEqual(self.results[11][0][0], raw.source_system.eq("legacy_pos").sum())

    def test_all_assigned_users_and_lift(self):
        users = pd.read_csv(RAW / "experiment_assignment.csv")
        self.assertTrue(users.customer_id.is_unique)
        counts = users.customer_id.map(self.night.customer_id.value_counts()).fillna(0)
        self.assertTrue(counts.eq(0).any())
        self.assertEqual(counts.sum(), len(self.night))
        rates = counts.groupby(users.experiment_group).mean()
        lift = 100 * (rates.free_delivery / rates.control - 1)
        np.testing.assert_allclose(self.results[12][0], [rates.free_delivery, rates.control, lift])
