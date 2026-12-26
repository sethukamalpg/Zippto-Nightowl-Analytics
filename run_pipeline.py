"""Run Phase 1 from raw CSVs through all six reports and the ledger."""
import duckdb

from analysis import data_cleaning, run_business_queries, unit_economics


def main():
    data_cleaning.main()
    with duckdb.connect() as db:
        unit_economics.setup(db)
        unit_economics.report(db)
        run_business_queries.report(db)


if __name__ == "__main__":
    main()
