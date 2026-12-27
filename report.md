ZIPPTO NIGHT OWL
Are Late-Night Grocery Deliveries Making or Losing Money?

Business Analytics & Data Science Report

Project: Zippto Night Owl
Domain: Quick Commerce / Grocery Delivery
Analysis: Unit Economics, Customer Behaviour and Experimentation
Reporting period: 28 September – 23 November 2026
Technology: Python, Pandas, DuckDB, SQL, Streamlit and Statistical Analysis

1. Executive Summary

Zippto, a 10-minute grocery delivery platform, introduced midnight-to-4 AM delivery across four cities. Alongside this launch, the company introduced a free-delivery offer for a randomly assigned group of customers.

The primary objective of this project is to determine whether late-night delivery creates sustainable business value or increases operating losses.

The analysis evaluates delivery performance, customer behaviour, contribution margin, refunds and the impact of free delivery.

Key findings

The existing analysis produced the following headline findings:

316,981 cleaned delivered orders across the complete 16-week dataset.
173,726 delivered orders during the launch period.
29,343 launch-period night orders, representing approximately 16.89% of delivered orders.
Night average order value: ₹475.08.
Day average order value: ₹575.30.
Night on-time delivery rate: 80.31%.
Day on-time delivery rate: 66.58%.
Night contribution margin: –₹22.78 per delivered order.
Day contribution margin: ₹97.17 per delivered order.
Hyderabad recorded the weakest night contribution margin at –₹53.96 per order.

The free-delivery experiment increased night-order frequency, but the additional order volume did not translate into improved contribution margin.

Overall business conclusion

The analysis indicates that Zippto's existing night delivery model is not yet economically sustainable.

Rather than expanding free delivery across all cities, the business should focus on improving operating efficiency, reducing delivery costs and testing targeted night-time offers.

2. Business Problem

Quick-commerce companies operate in a highly competitive environment where delivery speed, customer retention and operating costs directly influence profitability.

Late-night delivery introduces additional operational challenges:

Lower order density.
Rider availability constraints.
Additional staffing requirements.
Increased fixed operating costs.
Potentially different customer purchasing patterns.

Zippto's management team has two competing hypotheses:

Finance perspective: Night delivery increases operating losses and reduces profitability.

Growth perspective: Night delivery creates customer habits and increases long-term order frequency.

This project uses transaction-level data and randomized experimentation to evaluate both perspectives.

Project objectives
Measure night and day delivery performance.
Calculate contribution margin after operating costs.
Identify the most unprofitable city.
Evaluate repeat purchasing behaviour.
Measure refund rates.
Determine the impact of free delivery.
Investigate whether the promotional effect decreases over time.
Provide actionable recommendations to management.
3. Dataset Overview

The project uses the supplied Zippto Night Owl challenge dataset.

The dataset contains approximately 300,000 order records covering 16 weeks.

It includes operational and experimental information.

Main data categories
Dataset component	Purpose
Orders	Order transactions and delivery details
Customers	Customer-level purchasing behaviour
Stores	Store information and operating costs
Riders	Delivery operations
Experiment assignment	Randomized treatment and control groups
Refunds	Refund transactions
Cost sheets	Rider, packaging and night-store costs
Analysis definitions

Night orders: Orders placed between 00:00 and 04:00 IST.

Day orders: All other orders.

Launch period: Orders placed on or after 28 September 2026, 00:00 IST.

Delivered orders: Successfully delivered orders after cleaning and deduplication.

4. Data Cleaning and Quality Assurance

Data quality is essential because incorrect timestamps, duplicate orders and inconsistent city names can significantly distort business results.

The project implements a reproducible Python data-processing pipeline.

4.1 Duplicate removal

The raw dataset contains repeated order records.

The pipeline identifies duplicates using order identifiers and applies source-priority rules.

Where an order appears in both the application and legacy point-of-sale system, the application record is preferred.

Reported duplicate rows removed: 3,702.

4.2 Timestamp standardization

The dataset contains both UTC and IST timestamps.

UTC timestamps are converted into Asia/Kolkata time before calculating the night delivery window.

Naive timestamps are interpreted as IST according to the project cleaning rules.

This is particularly important because an incorrect timezone conversion could classify an order into the wrong hour band.

4.3 City standardization

Thirteen raw city labels are standardized into four canonical cities:

Bengaluru
Mumbai
Gurugram
Hyderabad
4.4 Test-order removal

Test transactions are excluded from the delivered-order analysis to avoid inflating business performance.

4.5 Refund handling

Refund transactions are handled separately and linked to their original delivered orders using order identifiers.

Refunded amounts are incorporated into the appropriate financial calculations.

Data quality summary
Quality issue	Treatment
Duplicate order records	Deduplicated using order ID and source priority
Mixed UTC and IST	Standardized to IST
Inconsistent city names	Mapped to four canonical cities
Test transactions	Removed from business analysis
Refund records	Linked to original orders
Cancelled transactions	Excluded from delivered-order analysis
5. Night Versus Day Performance

The analysis compares operating performance between the night and day periods.

5.1 Order volume

During the launch period:

Metric	Result
Total delivered orders	173,726
Night delivered orders	29,343
Night order share	16.89%

Night orders represent a meaningful portion of launch-period activity.

However, order volume alone does not establish profitability.

5.2 Average order value
Hour band	Average order value
Night	₹475.08
Day	₹575.30

Night orders have a lower average basket value.

This may limit revenue available to cover delivery and operating costs.

5.3 On-time delivery
Hour band	On-time rate
Night	80.31%
Day	66.58%

The reported night on-time rate is higher than the day rate.

This indicates that late-night operations can achieve strong delivery performance, although delivery speed must be evaluated alongside profitability.

6. Contribution Margin Analysis

Contribution margin measures the revenue remaining after variable and allocated operating costs.

The analysis includes:

Revenue after discounts.
Rider delivery costs.
Packaging costs.
Night-store operating costs.
Financial methodology

Net revenue:

Net Revenue = Commission Revenue + Delivery Fee

The project's commission calculation is:

Commission Revenue = 22% × (GMV − Discounts)

Contribution Margin:

Contribution Margin = Net Revenue − Rider Cost − Packaging Cost − Night Store Cost

The project allocates night-store costs across night orders and includes the financial burden of store-nights with zero orders.

This is important because ignoring idle-store costs would overstate night profitability.

6.1 Night versus day profitability
Hour band	Contribution margin per order
Night	–₹22.78
Day	₹97.17

The results show a substantial profitability difference.

Night orders generate a negative contribution margin, while day orders generate a positive contribution margin.

Business interpretation

The night delivery operation currently destroys contribution value at the order level.

Increasing night order volume without addressing the cost structure could increase total operating losses.

7. City-Level Profitability

The project evaluates night contribution margin across four cities.

The weakest-performing city is:

Hyderabad: –₹53.96 per night order.

This suggests that the city requires additional operational investigation.

Potential factors include:

Low order density.
Rider cost structure.
Store utilization.
Packaging costs.
Delivery distance.

These are possible explanations, not independently established causes.

Management should investigate city-level cost drivers before deciding whether to reduce or expand night operations.

8. Customer Retention and Repeat Behaviour

Repeat purchasing is an important indicator of customer engagement.

The night repeat-rate calculation considers customers with at least one delivered night order and measures the proportion who placed two or more night orders.

Reported result

Night repeat rate: 85.72%.

This indicates substantial repeat activity among customers who ordered during the night period.

However, repeat purchasing alone does not prove that night delivery creates incremental long-term customer loyalty.

The analysis also indicates that night customers' daytime ordering frequency is essentially similar to that of customers without night orders.

Therefore, additional research is needed to establish whether night ordering creates broader purchasing habits.

9. Refund Analysis

Refunds represent lost transaction value and can reduce effective revenue.

The reported refund rates are:

Hour band	Refund rate
Night	2.72%
Day	1.81%

Night orders have a higher refund rate.

This difference deserves investigation because refunds can further weaken an already negative night contribution margin.

Potential areas for operational review include product availability, picking accuracy and delivery quality.

These are hypotheses for further investigation rather than proven causes.

10. Free-Delivery Experiment

Zippto randomly assigned customers into two groups:

Free-delivery treatment group.
Control group.

The experiment measures whether waiving the delivery fee increases customer activity and whether the additional activity creates economic value.

10.1 Night-order frequency
Group	Night orders per assigned user
Free delivery	0.7467
Control	0.6501

The treatment group generated approximately 14.85% more night orders per assigned user.

10.2 Statistical significance

The reported difference is statistically significant.

Metric	Result
Relative frequency lift	+14.85%
95% confidence interval for absolute difference	+0.0670 to +0.1262
P-value	Below 0.001

The results provide evidence that free delivery increases night-order frequency.

However, an increase in order frequency does not automatically imply an increase in profitability.

10.3 Contribution margin impact

The reported treatment effect on contribution margin is:

–₹19.29 per assigned user.

95% confidence interval:

–₹20.65 to –₹17.94.

P-value: Below 0.001.

This indicates that the free-delivery treatment produced worse contribution margin despite increasing night-order frequency.

10.4 Novelty effect

The analysis examines the eight complete launch weeks.

The additional order-frequency advantage decreases over time and approaches approximately zero by week eight.

This suggests that the promotional effect may be temporary rather than a sustained increase in customer behaviour.

11. Answers to the 12 Business Questions
No.	Business question	Reported answer
1	Cleaned delivered orders	316,981
2	Net GMV by city	See city-level SQL output
3	Night order share	16.89%
4	Night/day AOV	₹475.08 / ₹575.30
5	Night/day on-time rate	80.31% / 66.58%
6	Night/day contribution margin	–₹22.78 / ₹97.17
7	Worst night-margin city	Hyderabad
8	Night repeat rate	85.72%
9	Night/day refund rate	2.72% / 1.81%
10	Duplicate rows removed	3,702
11	Raw UTC-stamped rows	102,224
12	Night orders per assigned user	0.7467 / 0.6501; 14.85% lift

The exact city-level net GMV ranking and supporting SQL results should be inserted from the final executed answer table before publication.

12. CFO Recommendations

Based on the current analytical findings, the following actions are recommended.

Recommendation 1: Avoid blanket night expansion

Night contribution margin is negative at –₹22.78 per order.

Management should avoid expanding the current operating model without improving its unit economics.

Recommendation 2: Review Hyderabad operations

Hyderabad has the weakest reported night contribution margin.

The company should investigate rider costs, order density and store utilization before making further investment decisions.

Recommendation 3: Redesign free-delivery promotions

Free delivery increases night-order frequency by approximately 14.85%, but reduces contribution margin per assigned user.

Promotional campaigns should be evaluated using incremental contribution margin rather than order growth alone.

Recommendation 4: Improve night operating efficiency

Potential improvement areas include:

Increasing order density.
Optimizing rider allocation.
Reviewing store staffing costs.
Improving basket value.
Reducing refund rates.
Recommendation 5: Continue controlled experimentation

Future experiments should measure profitability and customer retention over a longer period.

13. Risks and Limitations

The analysis has several limitations.

The launch-period dataset provides limited evidence about long-term customer retention.
The final observation date contributes only a partial day.
The novelty analysis uses eight complete weeks.
Secondary statistical tests are not adjusted for multiple comparisons.
The four-week demand forecast is directional rather than a seasonal capacity plan.
Cost allocation assumptions influence contribution-margin estimates.
Further operational investigation is required to establish the causes of city-level profitability differences.

The experiment's randomization and observed results should also be interpreted within the limits of the available observation period.

14. AI Judgment and Verification

AI tools were used as analytical assistance during project development.

Where AI helped
Understanding the project requirements.
Structuring Python and SQL workflows.
Reviewing analytical methodology.
Explaining statistical findings.
Improving report organization.
How results were checked

Analytical outputs were compared against SQL queries, Python processing outputs and automated tests.

AI limitations

AI-generated code and explanations can contain incorrect assumptions, especially around timezone conversion, refund treatment and cost allocation.

These calculations must be verified against the original source data and business definitions.

An actual documented example of an AI-generated error should be added from the project's development history before final publication. No specific AI mistake is claimed here without supporting evidence.

15. Conclusion

The Zippto Night Owl analysis demonstrates that night delivery can attract meaningful customer demand while remaining economically challenging.

Night customers show substantial repeat activity, and free delivery increases night-order frequency.

However, the financial results tell a different story.

Night contribution margin is negative, the free-delivery treatment reduces contribution margin per assigned user, and the incremental order advantage diminishes over time.

The appropriate management response is not to abandon night delivery immediately, nor to expand it aggressively.

Instead, Zippto should improve unit economics, investigate city-level cost drivers and use controlled experiments to determine whether a more efficient night delivery model can become profitable.

Final business position: Optimize before scaling.

End of Report

Zippto Night Owl – Business Analytics and Unit Economics Study.
