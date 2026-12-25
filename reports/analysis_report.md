# Zippto Night Owl: should we keep the night shift?

## Executive recommendation

Do not scale blanket free delivery or the current night operating model. Keep expansion gated until night unit economics are brought above break-even and the offer is re-tested after the initial novelty period.

The main distinction is between habit and economics: the randomized free-delivery group ordered more at night, but delivered night orders lose money on a fully-loaded basis, and treatment margin per assigned user was materially worse. The frequency effect shrank to approximately zero by week 8.

## Scope and definitions

- Source: Zippto Night Owl v1.1 dataset, 340,249 raw order rows, from 3 August through 23 November 2026.
- Night: orders placed 00:00–03:59 IST. Timestamps with a trailing Z are UTC and converted to IST; naive timestamps are treated as IST.
- Since launch: 28 September 2026 00:00 IST through the latest local date in the file (23 November 2026).
- Order metrics use one row per order ID, non-test, delivered orders. Refund rows remain separate negative-GMV events and are linked back to the original delivered order by removing the -R suffix.
- Economics: net revenue = 22% × (GMV − discount) + delivery fee; contribution margin subtracts rider cost by local hour, packaging, and night-store fixed costs.

## The 12 answers

See [answers.md](answers.md) for the full answer-and-query table. The same queries are in [sql/answers.sql](../sql/answers.sql).

- Q1: **316,981**
- Q2: **Bengaluru: ₹32,123,771.74; Mumbai: ₹29,164,027.49; Gurugram: ₹17,017,372.66; Hyderabad: ₹16,815,852.52**
- Q3: **16.89% (29,343/173,726)**
- Q4: **Night ₹475.08; Day ₹575.30**
- Q5: **Night 80.31%; Day 66.58%**
- Q6: **Night −₹22.78; Day ₹97.17**
- Q7: **Hyderabad (−₹53.96/order)**
- Q8: **85.72% (7,687/8,968 night customers)**
- Q9: **Night 2.72%; Day 1.81%**
- Q10: **3,702 (including 1,133 literal exact duplicates)**
- Q11: **102,224**
- Q12: **Free 0.7467; Control 0.6501; lift 14.85%**

## Data quality and cleaning (M1)

- Raw rows: 340,249. Deduplicate by order_id, preferring the app copy over its legacy mirror: removed 3,702 rows (1,133 were literal exact duplicates within that total). Remaining after dedup: 336,547.
- Tests: 917 raw test rows; 900 unique test rows removed after dedup. Remaining rows: 335,647.
- City variants: 13 raw labels and 102,359 affected rows standardized to four cities: Bengaluru, Mumbai, Gurugram, Hyderabad.
- Mixed timestamps: 102,224 raw rows are Z-stamped UTC; converted to Asia/Kolkata. The rest are interpreted as local IST. Unparseable timestamp rows: 0.
- Refunds: 10,005 deduplicated refund events were retained as negative rows; 10,005 link to delivered orders, 0 are unlinked. Refunds are not counted as orders.
- Status funnel after dedup/test removal: 316,981 delivered, 10,005 refunds, 8,661 cancelled. Final cleaned delivered count: 316,981.

## Unit economics (M2)

Night margin per order is −₹22.78; day margin is ₹97.17. Night gross margin is positive before fixed costs, but the night service is not contribution-positive after rider, packaging, and store-night costs. The night window has 29,343 delivered orders across 912 enabled store-nights. Fixed store cost totals ₹2,097,600, including 16 store-nights with zero delivered orders.

The allocation convention is explicit: each active store-night's cost is divided among that store-night's delivered orders. Costs for zero-order store-nights are spread across the city's night orders for the launch window, so allocated fixed cost reconciles to the full obligation. All cities remain negative at night; Hyderabad is worst at −₹53.96 per night order.

## Experiment (M4)

The assignment looks balanced on observed checks: 20,902 control and 21,098 free-delivery users; city-balance chi-square p=0.492; pre-launch order-frequency difference -0.0065/user (95% CI -0.0648 to 0.0517, p=0.826).

| User-level outcome | Control | Free delivery | Difference | 95% CI | p-value |
|---|---:|---:|---:|---:|---:|
| Night conversion (>=1 delivered night order) | 0.2118 | 0.2153 | 0.0035 | [-0.0043, 0.0114] | 0.377 |
| Night orders per assigned user | 0.6501 | 0.7467 | 0.0966 | [0.0670, 0.1262] | 1.66e-10 |
| Day orders per assigned user | 3.4213 | 3.4539 | 0.0326 | [-0.0260, 0.0912] | 0.275 |
| Night AOV per active night customer | 474.3380 | 473.8930 | -0.4450 | [-6.4480, 5.5579] | 0.884 |
| Night contribution margin per assigned user | -6.2217 | -25.5127 | -19.2911 | [-20.6455, -17.9366] | 9.97e-170 |

Night frequency increased by 0.0966 orders/user (14.85%; p=1.66e-10), but night conversion did not move significantly. AOV is essentially unchanged. Day frequency also did not move significantly. Fully allocated night margin difference is −₹19.29 per assigned user for treatment versus control. User-level averages include zero outcomes for the full assigned cohort except conditional AOV, which is shown among users with a night order. Difference tests use Welch's t-test for continuous/user-level outcomes and a pooled two-proportion z-test with Newcombe-Wilson 95% CI for night conversion. Secondary p-values are unadjusted.

Novelty: across the eight complete launch weeks, the treatment effect on night orders fell by -0.0034 orders per assigned user per week (95% CI -0.0043 to -0.0025; p=5.37e-14) using week fixed effects, a treatment-by-week linear interaction, and customer-clustered standard errors. Week 9 is a one-day partial week and is excluded.

## Habit and forecast (bonus)

Night repeat rate is 85.72%: 7,687 of the customers with a night order placed at least two. This is repeat within the launch period, not proof of long-term retention. Night users recorded 3.439 day orders/user compared with 3.437 for non-night users—effectively no cross-day frequency difference (descriptive, non-randomized).

The four-week directional forecast is in `data/processed/night_demand_forecast.csv`: an OLS linear trend on the eight complete post-launch weeks, with prediction intervals. It is a baseline scenario, not a causal or seasonal forecast; do not plan capacity from it without covariates and out-of-sample validation.

## Dashboard and reproducibility

- Streamlit dashboard: run `streamlit run app.py`; filters cover city, day/night, launch week, and experiment group, with drill-down tables.
- Re-run: `python scripts/download_data.py`, `python -m pip install -r requirements.txt`, `python run_analysis.py`.
- Tests: `python -m pytest -q`.
- Derived dashboard facts omit customer/order identifiers. Raw and identifier-bearing cleaned files are excluded from version control.

## AI judgment

AI assisted with the code scaffold, QA checks, query/report drafting, and interpretation. Every reported figure is computed by the reproducible local pipeline; cleaning and economics have unit tests, and fixed costs are reconciled to the entire store-night obligation. The initial exploratory timestamp attempt assumed a single string format and failed on the mixed naive/UTC values. I replaced it with explicit per-row timezone handling (Z = UTC to IST; no suffix = IST) and tested the midnight boundary so a UTC order that becomes 00:00 IST is classified as night. The model is not treated as authority for the CFO decision: the decision follows the observed randomized effects and fully-loaded costs, with limitations stated above.

## Limitations and risks

- Only eight complete weeks follow launch; no inference about long-run retention or later seasonality.
- Timestamp semantics are inferred from the source_system pattern and Z suffix; confirm the legacy system contract with data engineering.
- Refunds are assigned to the original order's city/daypart, not refund-event timestamp; all 10,005 events link in this file.
- Night fixed-cost allocation is fully reconciled but assumes zero-order store-night overhead can be shared across the city's night orders. Compare with store closure or staffing alternatives before operational changes.
- Randomized offer assignment is balanced on city and observed pre-launch order counts; unobserved imbalance remains possible. Only customers in the assignment file enter experiment analyses.
- Experiment p-values across secondary outcomes are not multiplicity-adjusted; conditional AOV and repeat rate are descriptive.
