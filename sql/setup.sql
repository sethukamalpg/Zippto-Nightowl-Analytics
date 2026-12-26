-- Run from repository root after cleaning.
CREATE OR REPLACE VIEW raw_events AS
SELECT * FROM read_csv('data/raw/orders.csv', all_varchar=true);

CREATE OR REPLACE TABLE assignments AS
SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
ALTER TABLE assignments ADD PRIMARY KEY (customer_id);

CREATE OR REPLACE VIEW cleaned AS
SELECT * FROM read_parquet('data/processed/cleaned_orders.parquet');

CREATE OR REPLACE TABLE launched AS
SELECT * REPLACE (gmv::DECIMAL(15,2) AS gmv, discount::DECIMAL(15,2) AS discount,
    delivery_fee::DECIMAL(15,2) AS delivery_fee, refund_amount::DECIMAL(15,2) AS refund_amount)
FROM cleaned WHERE since_launch;

CREATE OR REPLACE VIEW stores AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE VIEW rates AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE VIEW costs AS
SELECT gross_margin_on_goods::DECIMAL(8,6) AS margin,
       packaging_cost_per_order::DECIMAL(10,2) AS packaging,
       night_store_cost_per_store_per_night_inr::DECIMAL(10,2) AS fixed_cost
FROM read_json_auto('data/raw/cost_sheet.json');

-- The dataset covers 16 weeks starting on 3 August, including the last Sunday.
CREATE OR REPLACE VIEW calendar AS
SELECT d::DATE AS order_date
FROM range(DATE '2026-09-28', DATE '2026-08-03' + INTERVAL 16 WEEK, INTERVAL 1 DAY) t(d);
