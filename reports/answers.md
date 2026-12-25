# Zippto Night Owl — answer table

Definitions: Night is 00:00–03:59 IST; launch starts 2026-09-28 00:00 IST; counts use cleaned, deduplicated, non-test delivered orders. Refunds are linked separately.

| # | Business question | Answer | Query |
|---:|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | 316,981 | `SELECT COUNT(*) FROM cleaned_delivered_orders;` |
| 2 | Net GMV by city since launch, ranked | Bengaluru: ₹32,123,771.74; Mumbai: ₹29,164,027.49; Gurugram: ₹17,017,372.66; Hyderabad: ₹16,815,852.52 | `SELECT city, SUM(gmv - refunded_gmv) AS net_gmv FROM launch_delivered_orders GROUP BY city ORDER BY net_gmv DESC;` |
| 3 | Night orders as share of launch-period orders | 16.89% (29,343/173,726) | `SELECT 100.0 * SUM(CASE WHEN hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*) FROM launch_delivered_orders;` |
| 4 | Average GMV per night/day order since launch | Night ₹475.08; Day ₹575.30 | `SELECT hour_band, AVG(gmv) AS aov FROM launch_delivered_orders GROUP BY hour_band;` |
| 5 | On-time delivery rate since launch | Night 80.31%; Day 66.58% | `SELECT hour_band, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) FROM launch_delivered_orders GROUP BY hour_band;` |
| 6 | Contribution margin per order since launch | Night −₹22.78; Day ₹97.17 | `SELECT hour_band, (SUM(net_revenue-rider_cost-packaging_cost)-SUM(night_store_cost_allocated))/COUNT(*) FROM launch_delivered_orders GROUP BY hour_band;` |
| 7 | City with most negative night CM per order | Hyderabad (−₹53.96/order) | `SELECT city, total_contribution_margin / night_orders AS cm_per_order FROM city_night_margin ORDER BY cm_per_order ASC LIMIT 1;` |
| 8 | Night repeat rate since launch | 85.72% (7,687/8,968 night customers) | `SELECT 100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*) FROM (SELECT customer_id, COUNT(*) AS night_orders FROM launch_delivered_orders WHERE hour BETWEEN 0 AND 3 GROUP BY customer_id);` |
| 9 | Refunded GMV as share of GMV | Night 2.72%; Day 1.81% | `SELECT hour_band, 100.0 * SUM(refunded_gmv) / SUM(gmv) FROM launch_delivered_orders GROUP BY hour_band;` |
| 10 | Duplicate order rows removed | 3,702 (including 1,133 literal exact duplicates) | `SELECT COUNT(*) FROM (SELECT ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_priority, raw_row_number) AS row_rank FROM raw_orders) ranked WHERE row_rank > 1;` |
| 11 | Raw rows with UTC-stamped timestamps | 102,224 | `SELECT COUNT(*) FROM raw_orders WHERE RIGHT(created_at, 1) = 'Z';` |
| 12 | Night orders per assigned user; free-delivery vs control | Free 0.7467; Control 0.6501; lift 14.85% | `SELECT experiment_group, SUM(night_orders) / COUNT(DISTINCT customer_id) AS night_orders_per_assigned_user FROM assigned_user_night_orders GROUP BY experiment_group;` |
