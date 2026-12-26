-- Run from the project root with DuckDB. Keep timestamps as text on import.
CREATE TABLE raw AS SELECT * FROM read_csv('data/orders.csv',
 types={'created_at':'VARCHAR','gmv':'DECIMAL(12,2)','discount':'DECIMAL(12,2)','delivery_fee':'DECIMAL(12,2)'});
CREATE TABLE stores AS FROM 'data/stores.csv';
CREATE TABLE people AS FROM 'data/customers.csv';
CREATE TABLE arms AS FROM 'data/experiment_assignment.csv';
CREATE TABLE rates AS FROM 'data/cost_rider_by_hour.csv';
CREATE TABLE costs AS FROM read_json_auto('data/cost_sheet.json');

CREATE TABLE normalized AS
SELECT r.* EXCLUDE(city,created_at,source_system), s.city, s.night_enabled,
 CASE WHEN ends_with(created_at,'Z') THEN
     strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL '330 minutes'
 ELSE created_at::TIMESTAMP END AS ist
FROM raw r LEFT JOIN stores s USING(store_id);

-- DISTINCT is safe only AFTER normalization. build.py checks uniqueness.
CREATE TABLE events AS SELECT DISTINCT * FROM normalized;
CREATE VIEW live AS FROM events WHERE NOT is_test;
CREATE VIEW refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, sum(-gmv) AS refunded
FROM live WHERE status='REFUNDED' GROUP BY 1;

CREATE TABLE deliveries AS
SELECT d.*, coalesce(f.refunded,0) AS refund, d.ist::DATE AS dt,
 date_trunc('week',d.ist)::DATE AS wk,
 CASE WHEN hour(ist)<4 THEN 'Night' ELSE 'Day' END AS band,
 (delivered_minutes<=promised_minutes)::INT AS on_time,
 a.experiment_group AS arm,
 gross_margin_on_goods*(gmv-discount)+delivery_fee AS revenue,
 rider_cost_per_order AS rider, packaging_cost_per_order AS pack
FROM live d LEFT JOIN refunds f USING(order_id)
LEFT JOIN arms a USING(customer_id)
LEFT JOIN rates h ON h.hour=hour(ist)
CROSS JOIN costs WHERE status='DELIVERED';

CREATE VIEW post AS FROM deliveries WHERE dt>=DATE '2026-09-28';
-- One row for each enabled store and calendar night, even when sales are zero.
CREATE TABLE calendar AS
SELECT s.store_id,s.city,t::DATE AS dt, night_store_cost_per_store_per_night_inr AS fixed_cost,
 count(p.order_id) AS n
FROM stores s CROSS JOIN generate_series(DATE '2026-09-28',DATE '2026-11-22',INTERVAL '1 day') g(t)
CROSS JOIN costs LEFT JOIN post p ON s.store_id=p.store_id AND t::DATE=p.dt AND p.band='Night'
WHERE s.night_enabled GROUP BY ALL;

CREATE TABLE orders AS
SELECT p.*, coalesce(c.fixed_cost/c.n,0) AS store_charge,
 revenue-rider-pack AS variable_cm, revenue-rider-pack-store_charge AS cm
FROM post p LEFT JOIN calendar c ON p.store_id=c.store_id AND p.dt=c.dt AND p.band='Night';

-- Keep empty nights as cost-only rows. Count order_id, never count(*), on this view.
CREATE VIEW ledger AS
SELECT city,band,wk,dt,store_id,order_id,customer_id,arm,gmv,discount,delivery_fee,
 refund,on_time,revenue,rider,pack,store_charge,cm FROM orders
UNION ALL
SELECT city,'Night',date_trunc('week',dt)::DATE,dt,store_id,NULL,NULL,NULL,
 0,0,0,0,NULL,0,0,0,fixed_cost,-fixed_cost FROM calendar WHERE n=0;
