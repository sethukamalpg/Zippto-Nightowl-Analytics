import unittest

import pandas as pd

from analysis.data_cleaning import (PROCESSED, deduplicate, derive_orders,
                                    link_refunds, load_sources, normalize_time, validate_sources)


class CleaningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_sources()
        cls.raw = cls.tables["orders"]
        cls.orders = pd.read_parquet(PROCESSED / "cleaned_orders.parquet")

    def test_boundaries_and_conversion(self):
        sample = pd.DataFrame({
            "created_at": ["2026-09-27T18:29:59Z", "2026-09-27T18:30:00Z",
                           "2026-09-28 03:59:59", "2026-09-28 04:00:00"],
            "source_system": ["legacy_pos", "legacy_pos", "app", "app"],
            "delivered_minutes": [10, 11, 9, 10], "promised_minutes": 10})
        sample["created_at"] = normalize_time(sample)
        result = derive_orders(sample)
        self.assertEqual(result.hour_band.tolist(), ["Day", "Night", "Night", "Day"])
        self.assertEqual(result.since_launch.tolist(), [False, True, True, True])
        self.assertEqual(result.order_hour.tolist(), [23, 0, 3, 4])
        self.assertEqual(result.on_time.tolist(), [True, False, True, True])
        self.assertEqual(str(result.week_start.iloc[0]), "2026-09-21")

    def test_duplicate_conflicts(self):
        pair = pd.concat([self.raw.head(1)] * 2, ignore_index=True)
        self.assertEqual(len(deduplicate(pair)), 1)
        pair.loc[1, "gmv"] += 1
        with self.assertRaisesRegex(ValueError, "conflicting"):
            deduplicate(pair)

    def test_population(self):
        unique = self.raw.drop_duplicates("order_id")
        expected = unique[~unique.is_test & unique.status.eq("DELIVERED")]
        self.assertTrue(self.orders.order_id.is_unique)
        self.assertEqual(set(self.orders.order_id), set(expected.order_id))
        self.assertTrue(self.orders.status.eq("DELIVERED").all())
        self.assertFalse(self.orders.is_test.any())
        self.assertEqual(self.orders.promo_code.isna().sum(), expected.promo_code.isna().sum())
        self.assertTrue(self.orders.on_time.equals(self.orders.delivered_minutes <= self.orders.promised_minutes))

    def test_cities(self):
        stores = self.tables["stores"].set_index("store_id")
        self.assertTrue(self.orders.city.eq(self.orders.store_id.map(stores.city)).all())

    def test_refunds(self):
        raw = self.raw.drop_duplicates("order_id")
        refunds = raw.loc[~raw.is_test & raw.status.eq("REFUNDED")]
        amounts = -refunds.groupby(refunds.order_id.str[:-2]).gmv.sum()
        actual = self.orders.set_index("order_id").refund_amount
        pd.testing.assert_series_equal(actual[actual.gt(0)].sort_index(), amounts.sort_index(), check_names=False)
        self.assertTrue(self.orders.net_gmv.eq(self.orders.gmv - self.orders.refund_amount).all())

    def test_suffix_and_invalid_refunds(self):
        events = pd.DataFrame({"order_id": ["A-R-B", "A-R-B-R"], "gmv": [10, -6],
                               "status": ["DELIVERED", "REFUNDED"]})
        self.assertEqual(link_refunds(events).net_gmv.iloc[0], 4)
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            link_refunds(events.tail(1))
        events.loc[1, "gmv"] = -11
        with self.assertRaisesRegex(ValueError, "Excess"):
            link_refunds(events)

    def test_assignment_duplicates_fail(self):
        groups = self.tables["experiment_assignment"]
        with self.assertRaisesRegex(ValueError, "experiment_assignment"):
            validate_sources(dict(self.tables, experiment_assignment=pd.concat([groups, groups.head(1)])))
