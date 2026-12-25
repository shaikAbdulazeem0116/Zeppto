-- Zippto Night Owl: answer-table queries
-- These queries run against the cleaned/derived DuckDB views produced by
-- run_analysis.py. Refund rows are linked to base orders before this layer.

-- Q1: cleaned delivered orders, all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM cleaned_delivered_orders;

-- Q2: net GMV by city since launch, ranked
SELECT city, SUM(gmv - refunded_gmv) AS net_gmv
FROM launch_delivered_orders
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: share of launch-period orders in the 00:00–03:59 IST night window
SELECT 100.0 * SUM(CASE WHEN hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*) AS night_order_share_pct
FROM launch_delivered_orders;

-- Q4: GMV AOV, day and night
SELECT hour_band, AVG(gmv) AS aov
FROM launch_delivered_orders
GROUP BY hour_band;

-- Q5: on-time rate, delivered within promised_minutes
SELECT hour_band,
       100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM launch_delivered_orders
GROUP BY hour_band;

-- Q6: contribution margin per delivered order; store-night cost is fully allocated
SELECT hour_band,
       (SUM(net_revenue - rider_cost - packaging_cost) - SUM(night_store_cost_allocated)) / COUNT(*) AS cm_per_order
FROM launch_delivered_orders
GROUP BY hour_band;

-- Q7: city with the lowest night contribution margin per order
SELECT city, total_contribution_margin / night_orders AS cm_per_night_order
FROM city_night_margin
ORDER BY cm_per_night_order ASC
LIMIT 1;

-- Q8: share of night customers with at least two delivered night orders
SELECT 100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*) AS night_repeat_rate_pct
FROM (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM launch_delivered_orders
    WHERE hour BETWEEN 0 AND 3
    GROUP BY customer_id
) AS per_customer;

-- Q9: refunded GMV as a percentage of original GMV, by order's daypart
SELECT hour_band, 100.0 * SUM(refunded_gmv) / SUM(gmv) AS refund_rate_pct
FROM launch_delivered_orders
GROUP BY hour_band;

-- Q10: duplicate order rows removed; source_priority=0 for app, 1 for legacy_pos
SELECT COUNT(*) AS duplicate_rows_removed
FROM (
    SELECT ROW_NUMBER() OVER (
        PARTITION BY order_id ORDER BY source_priority, raw_row_number
    ) AS row_rank
    FROM raw_orders
) AS ranked
WHERE row_rank > 1;

-- Q11: raw rows explicitly stamped UTC with a trailing Z
SELECT COUNT(*) AS utc_stamped_rows
FROM raw_orders
WHERE RIGHT(created_at, 1) = 'Z';

-- Q12: night orders per randomized assigned user; include assigned users with zero orders
SELECT experiment_group,
       AVG(night_orders) AS night_orders_per_assigned_user
FROM assigned_user_night_orders
GROUP BY experiment_group;
