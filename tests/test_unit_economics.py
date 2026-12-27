import json
import unittest

import duckdb
import numpy as np
import pandas as pd

from analysis.data_exploration import RAW, PROCESSED
from analysis.unit_economics import SQL, setup, validate


class CostTests(unittest.TestCase):
    def test_empty_night_and_split(self):
        with duckdb.connect() as db:
            setup(db)
            # Two deliveries on one date, one daytime order, then a completely empty date.
            db.execute("""
                DELETE FROM launched;
                INSERT INTO launched
                SELECT * FROM cleaned WHERE since_launch AND hour_band='Night' LIMIT 2;
                INSERT INTO launched
                SELECT * FROM cleaned WHERE since_launch AND hour_band='Day' LIMIT 1;
                UPDATE launched SET store_id='S', city='A', order_date=DATE '2026-09-28';
                CREATE OR REPLACE VIEW stores AS SELECT * FROM
                    (VALUES ('S','A',true),('X','A',false)) t(store_id,city,night_enabled);
                CREATE OR REPLACE VIEW calendar AS SELECT * FROM
                    (VALUES (DATE '2026-09-28'), (DATE '2026-09-29')) t(order_date);
            """)
            db.execute((SQL / "unit_economics.sql").read_text())
            validate(db)
            fixed = float(db.sql("SELECT fixed_cost FROM costs").fetchall()[0][0])
            self.assertEqual(db.sql("SELECT allocated_cost FROM priced ORDER BY 1").fetchall(),
                             [(0,), (fixed/2,), (fixed/2,)])
            self.assertEqual(db.sql("SELECT count(*),sum(empty_cost) FROM ledger").fetchall()[0], (2, fixed))
            night = db.sql("FROM economics WHERE hour_band='Night'").df().iloc[0]
            self.assertAlmostEqual(night.contribution, night.variable_contribution - 2 * fixed)

    def test_pandas_costs_by_city_and_band(self):
        orders = pd.read_parquet(PROCESSED / "cleaned_orders.parquet")
        orders = orders[orders.created_at >= "2026-09-28"].copy()
        rates = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour")
        costs = json.loads((RAW / "cost_sheet.json").read_text())
        enabled = pd.read_csv(RAW / "stores.csv").groupby("city").night_enabled.sum()
        days = len(pd.date_range("2026-09-28", "2026-11-22"))
        orders["variable"] = ((orders.gmv - orders.discount) * costs["gross_margin_on_goods"]
                              + orders.delivery_fee - costs["packaging_cost_per_order"]
                              - orders.created_at.dt.hour.map(rates.rider_cost_per_order))
        expected = orders.groupby(["city", "hour_band"]).variable.sum()
        with duckdb.connect() as db:
            setup(db)
            validate(db)
            results = db.sql("FROM economics").df().set_index(["city", "hour_band"])
            for (city, band), value in expected.items():
                fixed = enabled[city] * days * costs["night_store_cost_per_store_per_night_inr"]
                row = results.loc[(city, band)]
                self.assertAlmostEqual(row.contribution, value - (fixed if band == "Night" else 0), places=6)
                if band == "Night":
                    self.assertEqual(row.break_even_orders, np.ceil(fixed / (enabled[city]*days) * row.orders / value))
            allocation = db.sql("""
                SELECT store_id, order_date, sum(allocated_cost) AS amount
                FROM priced WHERE hour_band='Night' GROUP BY store_id, order_date
            """).df()
            np.testing.assert_allclose(allocation.amount, costs["night_store_cost_per_store_per_night_inr"])

