-- Q01 Clean deliveries over all 16 weeks
SELECT count(*) AS delivered FROM deliveries;
-- Q02 Ranked net GMV in INR
SELECT city, sum(gmv-refund) AS net_gmv
FROM orders GROUP BY city ORDER BY net_gmv DESC;
-- Q03 Night share of deliveries
SELECT round(100*avg((band='Night')::INT),4) AS night_pct FROM orders;
-- Q04 Gross average order value in INR
SELECT band, round(avg(gmv),2) AS aov
FROM orders GROUP BY band ORDER BY band DESC;
-- Q05 On-time delivery rate
SELECT band, round(100*avg(on_time),4) AS on_time_pct
FROM orders GROUP BY band ORDER BY band DESC;
-- Q06 Contribution per delivery including empty nights
SELECT band, round(sum(cm)/count(order_id),2) AS cm_per_order
FROM ledger GROUP BY band ORDER BY band DESC;
-- Q07 Lowest night contribution per delivery
SELECT city, round(sum(cm)/count(order_id),2) AS night_cm
FROM ledger WHERE band='Night' GROUP BY city
ORDER BY sum(cm)/count(order_id) LIMIT 1;
-- Q08 Repeat rate among night buyers
WITH buyers AS (SELECT customer_id, count(*) AS n FROM orders
 WHERE band='Night' GROUP BY customer_id)
SELECT round(100*avg((n>=2)::INT),4) AS repeat_pct FROM buyers;
-- Q09 Refunded share of gross GMV
SELECT band, round(100*sum(refund)/sum(gmv),4) AS refund_pct
FROM orders GROUP BY band ORDER BY band DESC;
-- Q10 Excess rows across all raw event IDs
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;
-- Q11 Raw UTC timestamps
SELECT count(*) AS utc_rows FROM raw WHERE ends_with(created_at,'Z');
-- Q12 Night orders per assigned user and relative lift
WITH rates AS (SELECT experiment_group AS arm,
 count(o.order_id)::DOUBLE/count(DISTINCT a.customer_id) AS rate
 FROM arms a LEFT JOIN orders o ON a.customer_id=o.customer_id
 AND o.band='Night' GROUP BY experiment_group)
SELECT round(f.rate,6) AS free, round(c.rate,6) AS control,
 round(100*(f.rate/c.rate-1),4) AS lift_pct
FROM rates f, rates c
WHERE f.arm='free_delivery' AND c.arm='control';
