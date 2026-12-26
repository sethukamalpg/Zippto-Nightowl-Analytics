"""Normalize events before choosing the population of delivered orders."""
import numpy as np
import pandas as pd

if __package__:
    from .data_exploration import PROCESSED, REPORTS, load_sources, profile
else:
    from data_exploration import PROCESSED, REPORTS, load_sources, profile

LAUNCH = pd.Timestamp("2026-09-28")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def normalize_time(events):
    stamp = events.created_at
    utc = stamp.str.endswith("Z")
    require(utc.equals(events.source_system.eq("legacy_pos")) and
            events.source_system.isin(["app", "legacy_pos"]).all(), "Timestamp/source disagreement")
    local = pd.to_datetime(stamp[~utc], format="%Y-%m-%d %H:%M:%S")
    foreign = pd.to_datetime(stamp[utc], format="%Y-%m-%dT%H:%M:%SZ", utc=True)
    converted = foreign.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    return pd.concat([local, converted]).reindex(events.index)


def deduplicate(events):
    normalized = events.drop(columns="source_system").drop_duplicates()
    conflicts = normalized.order_id.duplicated(keep=False)
    if conflicts.any():
        ids = normalized.loc[conflicts, "order_id"].unique()
        raise ValueError(f"{len(ids)} conflicting IDs after normalization, examples {ids[:10]}")
    return normalized


def link_refunds(events):
    refunds = events.loc[events.status == "REFUNDED"].copy()
    require(refunds.gmv.lt(0).all() and refunds.order_id.str.endswith("-R").all(),
            "Invalid refund amount or suffix")
    refunds["original"] = refunds.order_id.str.removesuffix("-R")
    amounts = -refunds.groupby("original").gmv.sum()
    delivered = events.loc[events.status == "DELIVERED"].copy()
    missing = ~amounts.index.isin(delivered.order_id)
    require(not missing.any(), f"Unmatched refunds {amounts.index[missing][:10]}")
    delivered["refund_amount"] = delivered.order_id.map(amounts).fillna(0)
    delivered["net_gmv"] = delivered.gmv - delivered.refund_amount
    excess = delivered.net_gmv.lt(0)
    require(not excess.any(), f"Excess refunds {delivered.order_id[excess].head().tolist()}")
    require(np.isclose(delivered.refund_amount.sum(), -refunds.gmv.sum(), rtol=0, atol=1e-6),
            "Refund total mismatch")
    return delivered


def derive_orders(orders):
    time = orders.created_at
    date = time.dt.normalize()
    orders["order_date"] = date.dt.date
    orders["order_hour"] = time.dt.hour
    orders["week_start"] = (date - pd.to_timedelta(time.dt.day_of_week, unit="D")).dt.date
    orders["hour_band"] = np.where(time.dt.hour < 4, "Night", "Day")
    orders["since_launch"] = time >= LAUNCH
    orders["on_time"] = orders.delivered_minutes <= orders.promised_minutes
    return orders


def validate_sources(tables):
    for name, key in [("stores", "store_id"), ("customers", "customer_id"),
                      ("riders", "rider_id"), ("experiment_assignment", "customer_id"),
                      ("cost_rider_by_hour", "hour")]:
        frame = tables[name]
        require(frame[key].is_unique and not frame.isna().any().any(), f"Invalid key or null in {name}")
    rates = tables["cost_rider_by_hour"]
    require(set(rates.hour) == set(range(24)) and rates.rider_cost_per_order.ge(0).all(),
            "Invalid hourly rates")
    assignment = tables["experiment_assignment"]
    require(set(assignment.customer_id) == set(tables["customers"].customer_id) and
            set(assignment.experiment_group) == {"control", "free_delivery"}, "Invalid assignment")
    raw = tables["orders"]
    require(not raw.drop(columns=["promo_code", "delivered_minutes"]).isna().any().any(),
            "Missing required order fields")
    require(raw.status.isin(["DELIVERED", "CANCELLED", "REFUNDED"]).all() and
            raw.delivered_minutes.notna().equals(raw.status.eq("DELIVERED")), "Invalid status/timing")
    numeric = raw[["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]].fillna(0)
    require(np.isfinite(numeric).all().all() and numeric.drop(columns="gmv").ge(0).all().all()
            and raw.promised_minutes.gt(0).all() and raw.gmv.lt(0).equals(raw.status.eq("REFUNDED"))
            and raw.is_test.dtype == bool, "Invalid amount, minutes or test flag")


def clean(tables):
    validate_sources(tables)
    raw = tables["orders"]
    events = raw.copy()
    events["created_at"] = normalize_time(raw)
    stores = tables["stores"].set_index("store_id")
    events["city"] = raw.store_id.map(stores.city)
    customers = raw.customer_id.map(tables["customers"].set_index("customer_id").city)
    riders = raw.rider_id.map(tables["riders"].set_index("rider_id").city)
    require(events.city.notna().all() and riders.eq(events.city).all(), "Store or rider mismatch")
    conflicts = customers.notna() & customers.ne(events.city)
    require(not conflicts.any() and not (customers.isna() & ~raw.is_test).any(),
            f"Customer conflicts {conflicts.sum()}, missing non-test customers {(customers.isna() & ~raw.is_test).sum()}")
    unique = deduplicate(events)
    real = unique.loc[~unique.is_test]
    delivered = derive_orders(link_refunds(real))
    delivered = delivered.merge(tables["experiment_assignment"][["customer_id", "experiment_group"]],
                                on="customer_id", how="left", validate="many_to_one")
    require(delivered.order_id.is_unique and delivered.experiment_group.notna().all()
            and not delivered.is_test.any() and delivered.status.eq("DELIVERED").all(),
            "Invalid final population")
    removed = len(raw) - len(unique)
    tests = unique.is_test.sum()
    cancelled = real.status.eq("CANCELLED").sum()
    refunds = real.status.eq("REFUNDED").sum()
    refund_ids = real.loc[real.status.eq("REFUNDED"), "order_id"].str.removesuffix("-R")
    invalid_refunds = (~refund_ids.isin(delivered.order_id)).sum() + delivered.net_gmv.lt(0).sum()
    require(len(raw) - removed - tests - cancelled - refunds == len(delivered), "Unbalanced counts")
    changed = raw.city.ne(events.city)
    exact = raw.duplicated().sum()
    issues = [
        ("UTC rows", raw.created_at.str.endswith("Z").sum(), "legacy_pos uses Z", "Convert once to IST and verify app is local", "Wrong night share and rider cost"),
        ("City changes", changed.sum(), "Aliases and case", "Use store city and check customer and rider", "Split rankings"),
        ("Missing customer and assignment", customers.isna().sum(), "Test IDs", "Verify all flagged as tests", "Lost or multiplied orders"),
        ("Store or rider mismatches", (~riders.eq(events.city)).sum(), "Dimension mismatch check", "Reject missing or inconsistent keys", "Wrong city costs"),
        ("Customer city conflicts", conflicts.sum(), "Dimension mismatch check", "Reject conflicting cities", "Misattributed sales"),
        ("Optional promo blanks", raw.promo_code.isna().sum(), "No code supplied", "Keep blanks and use recorded discount", "Understated volume"),
        ("Missing delivery time", raw.delivered_minutes.isna().sum(), "Cancelled or refund event", "Require times on deliveries only", "Biased on-time rate"),
        ("Negative GMV", raw.gmv.lt(0).sum(), "Raw refund events", "Check sign against status", "Double counted refunds"),
        ("Exact repeats", exact, "Identical rows", "Count within duplicate total", "Inflated sales"),
        ("Other repeats", removed-exact, "Different representation", "Compare all normalized event fields", "Inflated sales"),
        ("Duplicate rows removed", removed, "Repeated IDs", "Reject any conflicting ID", "Inflated orders"),
        ("Raw tests", raw.is_test.sum(), "Test traffic", "Count before deduplication", "Inflated traffic"),
        ("Unique tests removed", tests, "Test traffic", "Exclude flagged events", "Invalid demand"),
        ("Cancelled removed", cancelled, "No delivery", "Exclude", "Overstated revenue"),
        ("Refund rows folded in", refunds, "Separate negative events", "Strip final -R and sum by original ID", "Incorrect net GMV"),
        ("Unmatched or excess refunds", invalid_refunds, "Link and amount checks passed", "Reject on failure and reconcile sum", "Lost refunds"),
    ]
    summary = pd.DataFrame(issues, columns=["issue", "affected", "cause", "decision_and_validation", "impact"])
    summary["raw_rows"] = len(raw)
    summary["final_orders"] = len(delivered)
    aliases = raw.loc[changed, "city"].groupby([raw.city, events.city.rename("canonical")]).size()
    lines = ["# Data quality", "", "## Reconciliation", "",
             f"{len(raw)} raw - {removed} duplicates = {len(unique)} unique events.",
             f"After removing {tests} tests, {len(real)} remain. Excluding {cancelled} cancellations "
             f"and folding {refunds} refunds into deliveries leaves **{len(delivered)} orders**.",
             "", "Issue counts overlap. Only the steps above reduce the row count.", "",
             "Issue | Rows | Cause or check | Decision and validation | Risk",
             "---|---:|---|---|---"]
    lines.extend(" | ".join(map(str, row[:5])) for row in summary.itertuples(index=False))
    lines.extend(["", "## Raw variations", ""])
    lines.extend(f"- `{old}` to {new} ({n})" for (old, new), n in aliases.items())
    lines.extend(["", f"Blank promos with positive discount {(raw.promo_code.isna() & raw.discount.gt(0)).sum()}.",
                  f"Linked refunds total INR {delivered.refund_amount.sum():,.2f}.",
                  "All dimension keys unique. No conflicting normalized IDs or missing delivery times on deliveries.",
                  "", "## Raw status counts", "", "~~~", raw.status.value_counts().to_frame().to_string(), "~~~",
                  "", "## Source profiles", "", profile(tables)])
    return delivered, summary, "\n".join(lines)


def main():
    orders, summary, report = clean(load_sources())
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    orders.to_csv(PROCESSED / "cleaned_orders.csv", index=False)
    orders.to_parquet(PROCESSED / "cleaned_orders.parquet", index=False)
    summary.to_csv(REPORTS / "data_quality_summary.csv", index=False)
    (REPORTS / "data_quality_report.md").write_text(report, encoding="utf-8")
    print(report.split("## Source profiles")[0])


if __name__ == "__main__":
    main()

