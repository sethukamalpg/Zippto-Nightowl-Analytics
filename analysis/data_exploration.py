"""Profile every source CSV, preserving empty optional fields."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
PROCESSED = ROOT / "data/processed"
REPORTS = ROOT / "reports"


def load_sources():
    return {path.stem: pd.read_csv(path) for path in sorted(RAW.glob("*.csv"))}


def profile(tables):
    lines = []
    for name, frame in tables.items():
        lines.append(f"### {name} ({len(frame)} rows, {frame.duplicated().sum()} exact repeats)")
        lines.extend(["", "Column | Type | Missing", "---|---|---:"])
        for column, missing in frame.isna().sum().items():
            lines.append(f"{column} | {frame[column].dtype} | {missing}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sources = load_sources()
    print(profile(sources))
    orders = sources["orders"]
    print(orders.head(), orders.describe(), sep="\n")
    for key in ["city", "status", "is_test", "source_system"]:
        print(orders[key].value_counts())
    print("Repeated IDs", orders.order_id.duplicated().sum())
    print("UTC", orders.created_at.str.endswith("Z").sum())
    print("Negative GMV", orders.gmv.lt(0).sum())
