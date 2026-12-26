# Data quality

## Reconciliation

340249 raw - 3702 duplicates = 336547 unique events.
After removing 900 tests, 335647 remain. Excluding 8661 cancellations and folding 10005 refunds into deliveries leaves **316981 orders**.

Issue counts overlap. Only the steps above reduce the row count.

Issue | Rows | Cause or check | Decision and validation | Risk
---|---:|---|---|---
UTC rows | 102224 | legacy_pos uses Z | Convert once to IST and verify app is local | Wrong night share and rider cost
City changes | 102359 | Aliases and case | Use store city and check customer and rider | Split rankings
Missing customer and assignment | 917 | Test IDs | Verify all flagged as tests | Lost or multiplied orders
Store or rider mismatches | 0 | Dimension mismatch check | Reject missing or inconsistent keys | Wrong city costs
Customer city conflicts | 0 | Dimension mismatch check | Reject conflicting cities | Misattributed sales
Optional promo blanks | 280899 | No code supplied | Keep blanks and use recorded discount | Understated volume
Missing delivery time | 18921 | Cancelled or refund event | Require times on deliveries only | Biased on-time rate
Negative GMV | 10128 | Raw refund events | Check sign against status | Double counted refunds
Exact repeats | 1133 | Identical rows | Count within duplicate total | Inflated sales
Other repeats | 2569 | Different representation | Compare all normalized event fields | Inflated sales
Duplicate rows removed | 3702 | Repeated IDs | Reject any conflicting ID | Inflated orders
Raw tests | 917 | Test traffic | Count before deduplication | Inflated traffic
Unique tests removed | 900 | Test traffic | Exclude flagged events | Invalid demand
Cancelled removed | 8661 | No delivery | Exclude | Overstated revenue
Refund rows folded in | 10005 | Separate negative events | Strip final -R and sum by original ID | Incorrect net GMV
Unmatched or excess refunds | 0 | Link and amount checks passed | Reject on failure and reconcile sum | Lost refunds

## Raw variations

- `BLR` to Bengaluru (11501)
- `Bangalore` to Bengaluru (11578)
- `Bombay` to Mumbai (15687)
- `Gurgaon` to Gurugram (9228)
- `Hyd` to Hyderabad (9035)
- `bengaluru ` to Bengaluru (11624)
- `gurugram` to Gurugram (9088)
- `hyderabad ` to Hyderabad (9041)
- `mumbai` to Mumbai (15577)

Blank promos with positive discount 0.
Linked refunds total INR 3,374,553.45.
All dimension keys unique. No conflicting normalized IDs or missing delivery times on deliveries.

## Raw status counts

~~~
            count
status           
DELIVERED  321328
REFUNDED    10128
CANCELLED    8793
~~~

## Source profiles

### cost_rider_by_hour (24 rows, 0 exact repeats)

Column | Type | Missing
---|---|---:
hour | int64 | 0
rider_cost_per_order | float64 | 0

### customers (42000 rows, 0 exact repeats)

Column | Type | Missing
---|---|---:
customer_id | str | 0
city | str | 0
signup_date | str | 0

### experiment_assignment (42000 rows, 0 exact repeats)

Column | Type | Missing
---|---|---:
customer_id | str | 0
experiment_group | str | 0
assigned_at | str | 0

### orders (340249 rows, 1133 exact repeats)

Column | Type | Missing
---|---|---:
order_id | str | 0
customer_id | str | 0
store_id | str | 0
rider_id | str | 0
city | str | 0
created_at | str | 0
source_system | str | 0
status | str | 0
gmv | float64 | 0
discount | float64 | 0
delivery_fee | float64 | 0
promo_code | str | 280899
promised_minutes | int64 | 0
delivered_minutes | float64 | 18921
is_test | bool | 0

### riders (240 rows, 0 exact repeats)

Column | Type | Missing
---|---|---:
rider_id | str | 0
city | str | 0

### stores (28 rows, 0 exact repeats)

Column | Type | Missing
---|---|---:
store_id | str | 0
city | str | 0
night_enabled | bool | 0
