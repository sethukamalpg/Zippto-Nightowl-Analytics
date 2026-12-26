-- One row per eligible store and date, even without a delivery.
CREATE OR REPLACE TABLE ledger AS
WITH volume AS (
    SELECT store_id, order_date, count(*) AS n
    FROM launched WHERE hour_band = 'Night'
    GROUP BY store_id, order_date
)
SELECT s.city, s.store_id, c.order_date, coalesce(v.n, 0) AS orders,
       fixed_cost, coalesce(fixed_cost / nullif(v.n, 0), 0) AS per_order,
       CASE WHEN v.n IS NULL THEN fixed_cost ELSE 0 END AS empty_cost
FROM stores s CROSS JOIN calendar c CROSS JOIN costs
LEFT JOIN volume v ON s.store_id = v.store_id AND c.order_date = v.order_date
WHERE s.night_enabled;

CREATE OR REPLACE TABLE priced AS
SELECT o.*, margin * (gmv - discount) + delivery_fee AS net_revenue,
       rider_cost_per_order::DECIMAL(10,2) AS rider_cost, packaging AS packaging_cost,
       net_revenue - rider_cost - packaging_cost AS variable_contribution,
       coalesce(l.per_order, 0) AS allocated_cost,
       variable_contribution - allocated_cost AS order_contribution
FROM launched o JOIN rates r ON o.order_hour = r.hour
CROSS JOIN costs
LEFT JOIN ledger l ON o.store_id = l.store_id AND o.order_date = l.order_date
                  AND o.hour_band = 'Night';

-- Aggregate the ledger separately to avoid repeating fixed costs or rounding splits.
CREATE OR REPLACE TABLE economics AS
WITH sales AS (
    SELECT city, hour_band, count(*) AS orders, sum(gmv) AS gross_gmv,
           sum(discount) AS discounts, sum(refund_amount) AS refunds,
           sum(gmv - refund_amount) AS net_gmv, sum(delivery_fee) AS delivery_fee,
           sum(net_revenue) AS net_revenue, sum(rider_cost) AS rider_cost,
           sum(packaging_cost) AS packaging_cost, sum(variable_contribution) AS variable_contribution
    FROM priced GROUP BY city, hour_band
), nights AS (
    SELECT city, 'Night' AS hour_band, count(*) AS store_nights,
           sum(fixed_cost) AS night_store_cost, sum(empty_cost) AS empty_cost
    FROM ledger GROUP BY city
)
SELECT city, hour_band, coalesce(s.orders, 0) AS orders,
       coalesce(gross_gmv,0) AS gross_gmv, coalesce(discounts,0) AS discounts,
       coalesce(refunds,0) AS refunds, coalesce(net_gmv,0) AS net_gmv,
       coalesce(delivery_fee,0) AS delivery_fee, coalesce(net_revenue,0) AS net_revenue,
       coalesce(rider_cost,0) AS rider_cost, coalesce(packaging_cost,0) AS packaging_cost,
       coalesce(n.store_nights,0) AS store_nights, coalesce(n.empty_cost,0) AS empty_cost,
       coalesce(n.night_store_cost,0) AS night_store_cost,
       coalesce(s.variable_contribution,0) AS variable_contribution,
       coalesce(s.variable_contribution,0) - coalesce(n.night_store_cost,0) AS contribution,
       contribution / nullif(s.orders,0) AS cm_per_order,
       CASE WHEN n.store_nights > 0 AND s.variable_contribution > 0
            THEN ceil(n.night_store_cost * s.orders / (n.store_nights * s.variable_contribution))
       END AS break_even_orders
FROM sales s FULL JOIN nights n USING (city, hour_band)
ORDER BY city, hour_band;
