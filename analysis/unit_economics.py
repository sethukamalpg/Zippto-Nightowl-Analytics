"""Build the DuckDB tables and export the store-night ledger and margins."""
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
REPORTS = ROOT / "reports"


def setup(db):
    # Resolve read_csv paths the same way as running the SQL from the project root.
    db.execute("SET file_search_path = ?", [ROOT.as_posix()])
    for name in ["setup", "unit_economics"]:
        db.execute((SQL / f"{name}.sql").read_text(encoding="utf-8"))


def validate(db):
    count, ids, allocated, day = db.execute("""
        SELECT count(*), count(DISTINCT order_id), sum(allocated_cost),
               sum(allocated_cost) FILTER (WHERE hour_band = 'Day') FROM priced
    """).fetchall()[0]
    if count != ids or count != db.execute("SELECT count(*) FROM launched").fetchall()[0][0] or day:
        raise ValueError("Order multiplication, missing rate or daytime allocation")
    expected = db.execute("""
        SELECT count(*) * max(fixed_cost) FROM stores CROSS JOIN calendar CROSS JOIN costs
        WHERE night_enabled
    """).fetchall()[0][0]
    empty, fixed = db.execute("SELECT sum(empty_cost), sum(fixed_cost) FROM ledger").fetchall()[0]
    if fixed != expected or not np.isclose(allocated + float(empty), float(expected), rtol=0, atol=1e-5):
        raise ValueError("Fixed costs do not reconcile")


def report(db):
    validate(db)
    db.execute("COPY ledger TO ? (HEADER, FORMAT CSV)", [str(REPORTS / "store_night_ledger.csv")])
    db.execute("COPY economics TO ? (HEADER, FORMAT CSV)", [str(REPORTS / "unit_economics.csv")])
    frame = db.sql("FROM economics ORDER BY city, hour_band").df()
    night = frame[frame.hour_band == "Night"].sort_values("cm_per_order")
    best, worst = night.iloc[-1], night.iloc[0]
    totals = night.sum(numeric_only=True)
    day = frame[frame.hour_band == "Day"].sum(numeric_only=True)
    result = "loss" if totals.contribution < 0 else "surplus"
    lines = ["# Contribution since launch", "",
             f"Night deliveries produced INR {totals.variable_contribution:,.2f} before store costs. "
             f"Operating {totals.store_nights:,.0f} store-nights cost INR {totals.night_store_cost:,.2f}, "
             f"leaving a {result} of INR {abs(totals.contribution):,.2f} "
             f"(INR {totals.contribution / totals.orders:,.2f} per order).",
             "", f"Daytime contribution was INR {day.contribution:,.2f} "
             f"(INR {day.contribution / day.orders:,.2f} per order). "
             f"{(night.contribution < 0).sum()} of {len(night)} cities lost money at night.",
             "", f"{best.city} had the highest night contribution per order and {worst.city} the lowest. "
             f"{best.city} averaged {best.orders / best.store_nights:.2f} orders per store-night "
             f"compared with {worst.orders / worst.store_nights:.2f} in {worst.city}.",
             "", "All monetary values are INR. Break-even rounds fixed cost divided by average "
             "variable contribution per order up to a whole order at the observed city mix. "
             "A dash means the threshold does not apply or cannot be reached.", ""]
    for columns in [
        ["orders", "gross_gmv", "discounts", "refunds", "net_gmv", "delivery_fee", "net_revenue"],
        ["rider_cost", "packaging_cost", "variable_contribution", "night_store_cost", "contribution", "cm_per_order"],
        ["store_nights", "empty_cost", "break_even_orders"]
    ]:
        labels = [c.replace("_", " ").title().replace("Gmv", "GMV").replace("Cm ", "CM ") for c in columns]
        lines.extend(["City | Band | " + " | ".join(labels),
                      "---|---" + "|---:" * len(columns)])
        for row in frame.itertuples():
            values = []
            for column in columns:
                value = getattr(row, column)
                digits = 0 if column in ("orders", "store_nights", "break_even_orders") else 2
                values.append("-" if np.isnan(value) else f"{value:,.{digits}f}")
            lines.append(f"{row.city} | {row.hour_band} | " + " | ".join(values))
        lines.append("")
    (REPORTS / "unit_economics.md").write_text("\n".join(lines), encoding="utf-8")
    print(lines[2])


if __name__ == "__main__":
    with duckdb.connect() as connection:
        setup(connection)
        report(connection)

