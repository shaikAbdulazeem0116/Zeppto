<<<<<<< HEAD
# Zippto Night Owl — night-shift economics and experiment

A reproducible analysis of Zippto's 00:00–04:00 IST delivery launch and randomized free-delivery offer. The analysis uses the supplied v1.1 challenge dataset, cleans mixed-source order records, measures fully loaded contribution margin, and evaluates the treatment at the assigned-user level.

## Decision in one line

Do not blanket-scale free delivery or the current night operating model yet: night CM is −₹22.78 per delivered order, and free delivery increases night frequency but the treatment effect on contribution margin is −₹19.29 per assigned user versus control. The order-frequency advantage fades to approximately zero by week 8.

## Verified headline results

- Cleaned delivered orders, all 16 weeks: 316,981.
- Launch period: 28 Sep–23 Nov 2026 IST; 173,726 delivered orders, of which 29,343 (16.89%) are night orders.
- Night/day AOV: ₹475.08 / ₹575.30.
- Night/day on-time rate: 80.31% / 66.58%.
- Night/day contribution margin: −₹22.78 / ₹97.17 per order, including ₹2,097,600 of fixed night-store costs and 16 zero-order store-nights.
- Worst night CM/order city: Hyderabad at −₹53.96.
- Night repeat: 85.72% (7,687 of 8,968 night customers placed at least two night orders).
- Refund rate: night 2.72%; day 1.81% of original GMV.
- Removed 3,702 duplicate order rows; 102,224 raw rows carried UTC timestamps.
- Free-delivery versus control: 0.7467 vs 0.6501 night orders per assigned user (+14.85%; 95% CI for difference +0.0670 to +0.1262; p<0.001). Night conversion is not significantly different. Treatment margin is ₹19.29 lower per assigned user (95% CI -₹20.65 to -₹17.94; p<0.001).

The exact twelve answer/query pairs are in [reports/answers.md](reports/answers.md), [sql/answers.sql](sql/answers.sql), and run against the views in [sql/prepare_views.sql](sql/prepare_views.sql). To execute all twelve with DuckDB after rebuilding the outputs, run `python scripts/run_sql_answers.py`. The full written report and one-page memo are in `reports/` as Markdown and PDF.

## Run locally

Requirements: Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_data.py
python run_analysis.py
python -m pytest -q
streamlit run app.py
```

`run_analysis.py` rebuilds all outputs from the original source files. The dashboard opens locally in your browser and supports city, hour-band, launch-week, and experiment-group filters plus a city/hour drill-down.

## Project contents

- `src/zippto_analysis/pipeline.py` — mixed UTC/IST parsing, city normalization, de-duplication, test-order removal, store-night cost allocation.
- `src/zippto_analysis/analysis.py` — the 12 answers, margin build-up, user-level experiment, balance checks, novelty analysis, repeat and forecast.
- `src/zippto_analysis/reporting.py` — answer table, narrative report, PDF report, one-page CFO memo.
- `app.py` — Streamlit dashboard.
- `sql/answers.sql` — SQL answer queries against documented derived views.
- `tests/` — tests for timezone boundaries, duplicate handling, fixed costs including zero-order store-nights, experiment statistics, and dashboard KPI aggregation.
- `data/processed/` — regenerated aggregate outputs; `dashboard_facts.parquet` contains no customer or order identifiers.

## Cleaning and accounting decisions

1. Deduplicate on `order_id` after inspecting mirrored records. When an order appears in both `app` and `legacy_pos`, retain the `app` copy; the repeated timestamps resolve to the same instant after UTC-to-IST conversion. Literal exact duplicates are reported as a subset, not double-counted.
2. Convert trailing-Z timestamps from UTC to Asia/Kolkata. Interpret naive timestamps as already IST. Night means local hours 0–3, inclusive of 00:00 and exclusive of 04:00.
3. Standardize 13 raw city labels to Bengaluru, Mumbai, Gurugram, and Hyderabad. Remove test orders after deduplication. Keep refund rows separate, link their `-R` order IDs back to delivered orders, and exclude cancelled/refund rows from delivered-order counts.
4. Net revenue = 22% × (GMV − discounts) + delivery fee. Subtract rider costs by IST hour, packaging, and night store costs.
5. The night-store cost sheet charges ₹2,300 per night-enabled store per night. All 16 enabled stores accrue costs for each launch-period calendar night, including store-nights with no orders. Active store-night cost is divided across its orders; zero-order store-night costs are spread across that city's night orders over the launch window so the full fixed obligation is in CM.
6. Experiment outcomes are calculated per assigned user, including zero orders. Conversion and frequency use the entire randomized cohort; AOV is conditional on users with at least one delivered night order. Continuous-outcome confidence intervals use Welch's method; conversion uses Newcombe-Wilson intervals and a two-proportion z-test. Standard errors for week-over-week novelty are clustered by user.

## Interpretation and limitations

The assignment is balanced on city mix and observed pre-launch order frequency. The offer increases night-order frequency but not conversion, AOV, or day frequency; treatment contribution margin is worse. Its incremental order lift shrinks over the eight complete weeks. Night customers repeat within the observed window, but their day-order frequency is essentially the same as customers without night orders, so the data do not establish a daytime habit or long-term retention.

The final date contributes only one partial day and is excluded from novelty modeling. Secondary p-values are not multiplicity-adjusted. Verify the legacy timestamp contract and store staffing/cost policy with operations. The four-week OLS forecast is directional only and not a seasonal capacity plan.

## Data availability and publication

The source archive is downloaded from the challenge URL by `scripts/download_data.py`. Raw input files and identifier-bearing cleaned event-level Parquet files are git-ignored. Only identifier-free dashboard facts and aggregate report outputs are intended for publication. To host the dashboard, push this repository to GitHub and deploy `app.py` through Streamlit Community Cloud.
=======
# Zeppto
>>>>>>> 595e9410982cb0ab0d1e3914739ce31c016e5e66
