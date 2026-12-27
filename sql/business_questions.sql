-- Q1
SELECT count(*) AS delivered_orders FROM cleaned;

-- Q2
SELECT city, sum(gmv - refund_amount) AS net_gmv
FROM launched GROUP BY city ORDER BY net_gmv DESC;

-- Q3
SELECT 100.0 * count(*) FILTER (WHERE hour_band = 'Night') / count(*) AS night_pct
FROM launched;

-- Q4
SELECT hour_band, avg(gmv) AS gross_aov
FROM launched GROUP BY hour_band ORDER BY hour_band DESC;

-- Q5
SELECT hour_band, 100.0 * avg(on_time::INT) AS on_time_pct
FROM launched GROUP BY hour_band ORDER BY hour_band DESC;

-- Q6
SELECT hour_band, sum(contribution) / nullif(sum(orders), 0) AS cm_per_order
FROM economics GROUP BY hour_band ORDER BY hour_band DESC;

-- Q7
SELECT city, cm_per_order FROM economics
WHERE hour_band = 'Night' AND orders > 0
ORDER BY cm_per_order, city LIMIT 1;

-- Q8
WITH customers AS (
    SELECT customer_id, count(*) AS n FROM launched
    WHERE hour_band = 'Night' GROUP BY customer_id
)
SELECT 100.0 * avg((n >= 2)::INT) AS repeat_pct FROM customers;

-- Q9
SELECT hour_band, 100.0 * sum(refund_amount) / nullif(sum(gmv), 0) AS refund_pct
FROM launched GROUP BY hour_band ORDER BY hour_band DESC;

-- Q10
SELECT count(*) - count(DISTINCT order_id) AS removed FROM raw_events;

-- Q11
SELECT count(*) AS utc_rows FROM raw_events WHERE ends_with(created_at, 'Z');

-- Q12
WITH users AS (
    SELECT a.customer_id, a.experiment_group, count(o.order_id) AS n
    FROM assignments a LEFT JOIN launched o
      ON a.customer_id = o.customer_id AND o.hour_band = 'Night'
    GROUP BY a.customer_id, a.experiment_group
), rates AS (
    SELECT avg(n) FILTER (WHERE experiment_group = 'free_delivery') AS free_delivery,
           avg(n) FILTER (WHERE experiment_group = 'control') AS control
    FROM users
)
SELECT *, 100.0 * (free_delivery - control) / nullif(control, 0) AS lift_pct FROM rates;
