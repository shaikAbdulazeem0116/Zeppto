-- Run from the repository root after scripts/download_data.py and run_analysis.py.
-- DuckDB Python package is in requirements.txt.

CREATE OR REPLACE VIEW raw_orders AS
SELECT *,
       CASE WHEN source_system = 'app' THEN 0 ELSE 1 END AS source_priority,
       ROW_NUMBER() OVER () AS raw_row_number
FROM read_csv_auto('data/raw/source/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW cleaned_delivered_orders AS
SELECT * FROM read_parquet('data/processed/cleaned_delivered_orders.parquet');

CREATE OR REPLACE VIEW launch_delivered_orders AS
SELECT * FROM read_parquet('data/processed/launch_delivered_orders.parquet');

CREATE OR REPLACE VIEW city_night_margin AS
SELECT city,
       orders AS night_orders,
       total_contribution_margin
FROM read_csv_auto('data/processed/contribution_margin_by_city_band.csv', header = true)
WHERE hour_band = 'night';

CREATE OR REPLACE VIEW assigned_user_night_orders AS
SELECT a.customer_id,
       a.experiment_group,
       COUNT(o.order_id) FILTER (WHERE o.night) AS night_orders
FROM read_csv_auto('data/raw/source/experiment_assignment.csv', header = true) AS a
LEFT JOIN launch_delivered_orders AS o USING (customer_id)
GROUP BY a.customer_id, a.experiment_group;
