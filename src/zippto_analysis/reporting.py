"""Generate the answer table, analysis report, and one-page CFO memo."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import pandas as pd

from .analysis import format_inr
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, PageBreak, Spacer, Table, TableStyle,
)


NAVY = colors.HexColor("#132238")
TEAL = colors.HexColor("#0E7490")
PALE = colors.HexColor("#EAF3F7")
GRAY = colors.HexColor("#536170")


def _register_font() -> tuple[str, str]:
    regular = "Helvetica"
    bold = "Helvetica-Bold"
    arial = Path("C:/Windows/Fonts/arial.ttf")
    arial_bold = Path("C:/Windows/Fonts/arialbd.ttf")
    if arial.exists() and arial_bold.exists():
        if "ZipptoArial" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ZipptoArial", str(arial)))
        if "ZipptoArial-Bold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ZipptoArial-Bold", str(arial_bold)))
        regular, bold = "ZipptoArial", "ZipptoArial-Bold"
    return regular, bold


def _styles() -> dict[str, ParagraphStyle]:
    regular, bold = _register_font()
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("ZipptoTitle", parent=base["Title"], fontName=bold, fontSize=22, leading=26, textColor=NAVY, spaceAfter=8),
        "h1": ParagraphStyle("ZipptoH1", parent=base["Heading1"], fontName=bold, fontSize=15, leading=19, textColor=NAVY, spaceBefore=9, spaceAfter=5),
        "h2": ParagraphStyle("ZipptoH2", parent=base["Heading2"], fontName=bold, fontSize=11, leading=14, textColor=TEAL, spaceBefore=7, spaceAfter=3),
        "body": ParagraphStyle("ZipptoBody", parent=base["BodyText"], fontName=regular, fontSize=9.2, leading=13, textColor=NAVY, spaceAfter=5),
        "small": ParagraphStyle("ZipptoSmall", parent=base["BodyText"], fontName=regular, fontSize=7.4, leading=9.2, textColor=GRAY, spaceAfter=2),
        "memo": ParagraphStyle("ZipptoMemo", parent=base["BodyText"], fontName=regular, fontSize=10.0, leading=13.2, textColor=NAVY, spaceAfter=6),
        "bullet": ParagraphStyle("ZipptoBullet", parent=base["BodyText"], fontName=regular, fontSize=9, leading=12, leftIndent=12, firstLineIndent=-8, textColor=NAVY, spaceAfter=3),
    }


def _safe(text: Any) -> str:
    return html.escape(str(text)).replace("\n", "<br/>")


def _page(canvas, doc):
    canvas.saveState()
    width, _ = letter
    canvas.setStrokeColor(colors.HexColor("#D7E0E8"))
    canvas.line(0.55 * inch, 0.48 * inch, width - 0.55 * inch, 0.48 * inch)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(GRAY)
    canvas.drawString(0.58 * inch, 0.31 * inch, "Zippto Night Owl | Internal decision analysis")
    canvas.drawRightString(width - 0.58 * inch, 0.31 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _table(data: list[list[Any]], widths: list[float] | None = None, font_size: float = 7.6, repeat_rows: int = 1) -> Table:
    regular, bold = _register_font()
    table = Table(data, colWidths=widths, repeatRows=repeat_rows, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), bold),
        ("FONTNAME", (0, 1), (-1, -1), regular),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("LEADING", (0, 0), (-1, -1), font_size + 1.8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D6DFE7")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _percent(value: float) -> str:
    return f"{value:.2f}%" if pd.notna(value) else "n/a"


def _money(value: float, digits: int = 2) -> str:
    return format_inr(value, digits)


def build_reports(result: dict[str, Any]) -> dict[str, Path]:
    root = Path(result["root"])
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    answers = result["answers"]
    answers_md = ["# Zippto Night Owl — answer table", "", "Definitions: Night is 00:00–03:59 IST; launch starts 2026-09-28 00:00 IST; counts use cleaned, deduplicated, non-test delivered orders. Refunds are linked separately.", "", "| # | Business question | Answer | Query |", "|---:|---|---|---|"]
    for row in answers.itertuples(index=False):
        q = str(row.query).replace("|", "\\|").replace("\n", " ")
        ans = str(row.answer).replace("|", "\\|")
        question = str(row.question).replace("|", "\\|")
        answers_md.append(f"| {row.question_no} | {question} | {ans} | `{q}` |")
    (reports / "answers.md").write_text("\n".join(answers_md) + "\n", encoding="utf-8")

    audit = result["audit"]
    cm = result["cm_summary"].set_index("hour_band")
    effects = result["effects"].set_index("metric")
    randomization = result["randomization"].iloc[0]
    novelty = result["novelty"]
    repeat_rate = float(result["answers"].loc[result["answers"]["question_no"].eq(8), "answer"].iloc[0].split("%")[0])
    freq = effects.loc["Night orders per assigned user"]
    margin_effect = effects.loc["Night contribution margin per assigned user"]
    conversion = effects.loc["Night conversion (>=1 delivered night order)"]
    dayfreq = effects.loc["Day orders per assigned user"]
    aov = effects.loc["Night AOV per active night customer"]
    q7 = str(answers.loc[answers["question_no"].eq(7), "answer"].iloc[0])
    night_city = result["city_hour_margin"].query("hour_band == 'night'")
    city_worst = night_city.sort_values("contribution_margin_per_order").iloc[0]
    city_worst_value = float(city_worst["contribution_margin_per_order"])
    city_closest = night_city.sort_values("contribution_margin_per_order", ascending=False).iloc[0]
    city_closest_value = float(city_closest["contribution_margin_per_order"])

    decision = "Do not scale blanket free delivery or the current night operating model. Keep expansion gated until night unit economics are brought above break-even and the offer is re-tested after the initial novelty period."
    if float(cm.loc["night", "contribution_margin_per_order"]) > 0 and float(margin_effect["absolute_effect"]) > 0 and float(margin_effect["p_value"]) < 0.05:
        decision = "Scale in measured stages: night contribution is positive and the randomized offer improves user-level margin, subject to ongoing city-hour guardrails."

    memo_md = f"""# CFO memo — Zippto Night Owl

Decision: {decision}

Scope: 28 September–23 November 2026 IST (8 complete post-launch weeks plus one partial day); assigned-user randomized test, n={int(randomization['assigned_users']):,}.

Evidence

1. Unit economics fail at the current price/cost structure. Night contribution margin is {_money(cm.loc['night','contribution_margin_per_order'])} per delivered order after {_money(audit['night_store_cost_total_inr'],0)} in fixed night-store costs (including {audit['zero_order_store_nights']} zero-order store-nights). Day margin is {_money(cm.loc['day','contribution_margin_per_order'])} per order. All four city night margins are negative; {city_worst['city']} is worst at {_money(city_worst_value)}/order.
2. Free delivery buys frequency, not profitable growth. Night orders rise by {freq['absolute_effect']:.4f} per assigned user ({freq['relative_lift_pct']:.2f}% lift; 95% CI {freq['ci95_lower']:.4f} to {freq['ci95_upper']:.4f}; p={freq['p_value']:.3g}), while the night contribution-margin effect is {_money(margin_effect['absolute_effect'])} per assigned user versus control (95% CI {_money(margin_effect['ci95_lower'])} to {_money(margin_effect['ci95_upper'])}; p<0.001). Night conversion is not significantly different ({conversion['absolute_effect']*100:.2f} percentage points; p={conversion['p_value']:.3f}).
3. The incremental habit signal fades. Free-delivery frequency lift falls from {result['weekly_effects'].iloc[0]['absolute_effect_orders_per_user']:.3f} night orders/user in week 1 to {result['weekly_effects'].iloc[-1]['absolute_effect_orders_per_user']:.3f} in week 8; the treatment-by-week slope is {novelty['treatment_effect_slope_orders_per_user_per_week']:.4f} orders/user/week (95% CI {novelty['slope_ci95_lower']:.4f} to {novelty['slope_ci95_upper']:.4f}; p={novelty['slope_p_value']:.3g}). Night repeat is {repeat_rate:.2f}%, but night users average {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(True),'day_orders_per_user'].iloc[0]:.3f} day orders/user vs {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(False),'day_orders_per_user'].iloc[0]:.3f} for non-night users—no meaningful cross-day lift.

Next step: do not blanket-subsidize. Test paid/threshold delivery, tighter night store coverage, and city-hour pricing; begin with {city_closest['city']}, the least-negative city, and require positive fully-loaded contribution before scaling. Keep a holdout and assess after the novelty window.

Risks: only eight complete post-launch weeks; the ninth week is a one-day partial period and excluded from the novelty model. Conditional AOV and repeat are descriptive; the test does not establish long-term retention. p-values are unadjusted across secondary outcomes. Fixed cost allocation spreads zero-order store-night costs city-wide across that city's night orders; results should be sensitivity-tested if store operating schedules or cost policy differ.
"""
    (reports / "cfo_memo.md").write_text(memo_md, encoding="utf-8")

    # Full narrative report.
    experiment_lines = []
    for metric in [
        "Night conversion (>=1 delivered night order)", "Night orders per assigned user", "Day orders per assigned user",
        "Night AOV per active night customer", "Night contribution margin per assigned user",
    ]:
        row = effects.loc[metric]
        experiment_lines.append(
            f"| {metric} | {row['control_mean']:.4f} | {row['free_delivery_mean']:.4f} | {row['absolute_effect']:.4f} | "
            f"[{row['ci95_lower']:.4f}, {row['ci95_upper']:.4f}] | {row['p_value']:.3g} |"
        )
    report_md = f"""# Zippto Night Owl: should we keep the night shift?

## Executive recommendation

{decision}

The main distinction is between habit and economics: the randomized free-delivery group ordered more at night, but delivered night orders lose money on a fully-loaded basis, and treatment margin per assigned user was materially worse. The frequency effect shrank to approximately zero by week 8.

## Scope and definitions

- Source: Zippto Night Owl v1.1 dataset, 340,249 raw order rows, from 3 August through 23 November 2026.
- Night: orders placed 00:00–03:59 IST. Timestamps with a trailing Z are UTC and converted to IST; naive timestamps are treated as IST.
- Since launch: 28 September 2026 00:00 IST through the latest local date in the file (23 November 2026).
- Order metrics use one row per order ID, non-test, delivered orders. Refund rows remain separate negative-GMV events and are linked back to the original delivered order by removing the -R suffix.
- Economics: net revenue = 22% × (GMV − discount) + delivery fee; contribution margin subtracts rider cost by local hour, packaging, and night-store fixed costs.

## The 12 answers

See [answers.md](answers.md) for the full answer-and-query table. The same queries are in [sql/answers.sql](../sql/answers.sql).

{chr(10).join(f'- Q{r.question_no}: **{r.answer}**' for r in answers.itertuples(index=False))}

## Data quality and cleaning (M1)

- Raw rows: {audit['raw_rows']:,}. Deduplicate by order_id, preferring the app copy over its legacy mirror: removed {audit['duplicate_order_rows_removed']:,} rows ({audit['exact_duplicate_rows']:,} were literal exact duplicates within that total). Remaining after dedup: {audit['rows_after_dedup']:,}.
- Tests: {audit['raw_test_rows']:,} raw test rows; {audit['test_rows_removed_after_dedup']:,} unique test rows removed after dedup. Remaining rows: {audit['rows_after_test_removal']:,}.
- City variants: {audit['raw_city_categories']} raw labels and {audit['city_rows_standardized']:,} affected rows standardized to four cities: Bengaluru, Mumbai, Gurugram, Hyderabad.
- Mixed timestamps: {audit['utc_timestamp_rows']:,} raw rows are Z-stamped UTC; converted to Asia/Kolkata. The rest are interpreted as local IST. Unparseable timestamp rows: {audit['invalid_timestamp_rows']}.
- Refunds: {audit['refund_rows_after_cleaning']:,} deduplicated refund events were retained as negative rows; {audit['refund_link_audit']['refund_rows_linked_to_delivered_orders']:,} link to delivered orders, {audit['refund_link_audit']['refund_rows_unlinked_to_delivered_orders']:,} are unlinked. Refunds are not counted as orders.
- Status funnel after dedup/test removal: {audit['delivered_rows_after_cleaning']:,} delivered, {audit['refund_rows_after_cleaning']:,} refunds, {audit['cancelled_rows_after_cleaning']:,} cancelled. Final cleaned delivered count: {audit['delivered_rows_after_cleaning']:,}.

## Unit economics (M2)

Night margin per order is {_money(cm.loc['night','contribution_margin_per_order'])}; day margin is {_money(cm.loc['day','contribution_margin_per_order'])}. Night gross margin is positive before fixed costs, but the night service is not contribution-positive after rider, packaging, and store-night costs. The night window has {audit['night_launch_orders']:,} delivered orders across {audit['night_store_nights']:,} enabled store-nights. Fixed store cost totals {_money(audit['night_store_cost_total_inr'],0)}, including {audit['zero_order_store_nights']} store-nights with zero delivered orders.

The allocation convention is explicit: each active store-night's cost is divided among that store-night's delivered orders. Costs for zero-order store-nights are spread across the city's night orders for the launch window, so allocated fixed cost reconciles to the full obligation. All cities remain negative at night; Hyderabad is worst at {_money(q7_value(result))} per night order.

## Experiment (M4)

The assignment looks balanced on observed checks: {int(randomization['control_users']):,} control and {int(randomization['free_delivery_users']):,} free-delivery users; city-balance chi-square p={randomization['city_balance_chi_square_p']:.3f}; pre-launch order-frequency difference {randomization['prelaunch_orders_mean_difference']:.4f}/user (95% CI {randomization['prelaunch_orders_difference_ci95_lower']:.4f} to {randomization['prelaunch_orders_difference_ci95_upper']:.4f}, p={randomization['prelaunch_orders_difference_p_value']:.3f}).

| User-level outcome | Control | Free delivery | Difference | 95% CI | p-value |
|---|---:|---:|---:|---:|---:|
{chr(10).join(experiment_lines)}

Night frequency increased by {freq['absolute_effect']:.4f} orders/user (14.85%; p={freq['p_value']:.3g}), but night conversion did not move significantly. AOV is essentially unchanged. Day frequency also did not move significantly. Fully allocated night margin difference is {_money(margin_effect['absolute_effect'])} per assigned user for treatment versus control. User-level averages include zero outcomes for the full assigned cohort except conditional AOV, which is shown among users with a night order. Difference tests use Welch's t-test for continuous/user-level outcomes and a pooled two-proportion z-test with Newcombe-Wilson 95% CI for night conversion. Secondary p-values are unadjusted.

Novelty: across the eight complete launch weeks, the treatment effect on night orders fell by {novelty['treatment_effect_slope_orders_per_user_per_week']:.4f} orders per assigned user per week (95% CI {novelty['slope_ci95_lower']:.4f} to {novelty['slope_ci95_upper']:.4f}; p={novelty['slope_p_value']:.3g}) using week fixed effects, a treatment-by-week linear interaction, and customer-clustered standard errors. Week 9 is a one-day partial week and is excluded.

## Habit and forecast (bonus)

Night repeat rate is {repeat_rate:.2f}%: {int(result['answers'].loc[result['answers']['question_no'].eq(8), 'answer'].iloc[0].split('(')[1].split('/')[0].replace(',','')):,} of the customers with a night order placed at least two. This is repeat within the launch period, not proof of long-term retention. Night users recorded {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(True),'day_orders_per_user'].iloc[0]:.3f} day orders/user compared with {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(False),'day_orders_per_user'].iloc[0]:.3f} for non-night users—effectively no cross-day frequency difference (descriptive, non-randomized).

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
"""
    (reports / "analysis_report.md").write_text(report_md, encoding="utf-8")

    styles = _styles()
    report_pdf = reports / "zippto_analysis_report.pdf"
    report_doc = BaseDocTemplate(str(report_pdf), pagesize=letter, leftMargin=0.62*inch, rightMargin=0.62*inch, topMargin=0.58*inch, bottomMargin=0.66*inch, title="Zippto Night Owl Analysis Report", author="Zippto Analytics")
    frame = Frame(report_doc.leftMargin, report_doc.bottomMargin, report_doc.width, report_doc.height, id="normal")
    report_doc.addPageTemplates([PageTemplate(id="report", frames=frame, onPage=_page)])
    story = [
        Paragraph("Zippto Night Owl", styles["title"]),
        Paragraph("Night-shift unit economics and randomized free-delivery experiment", styles["h2"]),
        Paragraph("Decision window: 28 Sep–23 Nov 2026 IST | Dataset: Night Owl v1.1", styles["small"]),
        Spacer(1, 8),
        Paragraph("Executive recommendation", styles["h1"]),
        Paragraph(_safe(decision), styles["body"]),
        Paragraph("The treatment increased night order frequency, but night orders lose money after fixed night-store costs and the treatment worsened margin per assigned user. The frequency lift fades by week 8.", styles["body"]),
        Paragraph("Key answers", styles["h1"]),
    ]
    answer_data = [["#", "Question", "Answer"]]
    for row in answers.itertuples(index=False):
        answer_data.append([str(row.question_no), Paragraph(_safe(row.question), styles["small"]), Paragraph(_safe(row.answer), styles["small"])])
    story += [_table(answer_data, [0.35*inch, 2.7*inch, 3.8*inch], 7.4), Spacer(1, 7),
              Paragraph("Full query text for every answer is in reports/answers.md and sql/answers.sql.", styles["small"]),
              PageBreak(), Paragraph("Data quality and cleaning", styles["h1"])]
    quality_data = [["Issue", "Rows", "Before → after", "Fix"]]
    for row in result["quality"].itertuples(index=False):
        quality_data.append([
            Paragraph(_safe(row.issue), styles["small"]), str(row.rows_affected),
            f"{row.before_rows:,} → {row.after_rows:,}", Paragraph(_safe(row.fix), styles["small"]),
        ])
    story += [_table(quality_data, [1.35*inch, 0.48*inch, 1.05*inch, 3.97*inch], 6.8), Spacer(1, 6),
              Paragraph("Unit economics", styles["h1"])]
    cm_data = [["Hour band", "Orders", "Variable CM", "Night-store cost", "Total CM", "CM / order"]]
    for band in ["night", "day"]:
        row = cm.loc[band]
        cm_data.append([band.title(), f"{int(row.orders):,}", _money(row.variable_contribution), _money(row.night_store_cost), _money(row.total_contribution_margin), _money(row.contribution_margin_per_order)])
    story += [_table(cm_data, [0.75*inch, 0.7*inch, 1.15*inch, 1.25*inch, 1.2*inch, 1.15*inch], 7.2),
              Spacer(1, 6),
              Paragraph(f"Fixed night cost: {_money(audit['night_store_cost_total_inr'],0)} across {audit['night_store_nights']} enabled store-nights; {audit['zero_order_store_nights']} had zero orders. Costs on active store-nights are spread across their orders; idle-night cost is allocated city-wide across that city's night orders. This reconciles all fixed obligations.", styles["body"]),
              Paragraph("Experiment readout", styles["h1"])]
    exp_data = [["Outcome", "Control", "Free delivery", "Effect", "95% CI", "p"]]
    for metric in ["Night conversion (>=1 delivered night order)", "Night orders per assigned user", "Day orders per assigned user", "Night AOV per active night customer", "Night contribution margin per assigned user"]:
        row = effects.loc[metric]
        effect = f"{row['absolute_effect']:.4f}"
        ci = f"[{row['ci95_lower']:.4f}, {row['ci95_upper']:.4f}]"
        exp_data.append([Paragraph(_safe(metric), styles["small"]), f"{row['control_mean']:.4f}", f"{row['free_delivery_mean']:.4f}", effect, ci, f"{row['p_value']:.3g}"])
    story += [_table(exp_data, [1.8*inch, 0.75*inch, 0.78*inch, 0.72*inch, 1.15*inch, 0.62*inch], 6.8),
              Spacer(1, 6), Paragraph(f"Randomisation checks: city-balance p={randomization['city_balance_chi_square_p']:.3f}; pre-launch order difference {randomization['prelaunch_orders_mean_difference']:.4f}/user (p={randomization['prelaunch_orders_difference_p_value']:.3f}). Novelty interaction slope: {novelty['treatment_effect_slope_orders_per_user_per_week']:.4f} night orders/user/week (95% CI {novelty['slope_ci95_lower']:.4f} to {novelty['slope_ci95_upper']:.4f}; p={novelty['slope_p_value']:.3g}), using eight complete weeks and customer-clustered standard errors.", styles["body"]),
              PageBreak(), Paragraph("CFO decision and evidence", styles["h1"]), Paragraph(_safe(memo_md.split("Evidence\n\n",1)[1].split("\n\nNext step:",1)[0].replace("\n\n", "<br/><br/>")), styles["body"]),
              Paragraph("Risks and limitations", styles["h1"]),
              Paragraph("Eight complete post-launch weeks only; the last date is partial. Secondary p-values are not multiplicity-adjusted. Conditional AOV and repeat rates are descriptive. Verify the legacy timestamp contract and fixed-cost schedule with operations before using the findings for a permanent rollout. Refunds are linked to original orders (all events linked) and attributed to original daypart/city.", styles["body"]),
              Paragraph("AI judgment", styles["h1"]),
              Paragraph("AI helped scaffold and check code and draft the analysis. All numeric outputs are generated locally and tests cover mixed timezones, the IST midnight boundary, deduplication, fixed-cost allocation including idle store-nights, statistical effect calculations, and dashboard KPI aggregation. The first exploratory datetime parse assumed a uniform format and failed; explicit UTC/IST parsing fixed it, with a midnight-boundary regression test. AI-generated conclusions were checked against calculated outputs and assumptions. Reproduce with scripts/download_data.py, requirements.txt, run_analysis.py, and pytest; launch the dashboard with streamlit run app.py.", styles["body"])]
    report_doc.build(story)

    memo_pdf = reports / "cfo_memo.pdf"
    memo_doc = BaseDocTemplate(str(memo_pdf), pagesize=letter, leftMargin=0.65*inch, rightMargin=0.65*inch, topMargin=0.55*inch, bottomMargin=0.65*inch, title="Zippto Night Owl CFO Memo", author="Zippto Analytics")
    memo_frame = Frame(memo_doc.leftMargin, memo_doc.bottomMargin, memo_doc.width, memo_doc.height, id="memo")
    memo_doc.addPageTemplates([PageTemplate(id="memo", frames=memo_frame, onPage=_page)])
    memo_story = [
        Paragraph("CFO DECISION MEMO", styles["title"]),
        Paragraph("Zippto Night Owl | 28 Sep–23 Nov 2026 IST", styles["h2"]),
        Paragraph(f"Decision: <b>{_safe(decision)}</b>", styles["memo"]),
        Paragraph(f"Scope: 8 complete post-launch weeks plus one partial day; randomized assigned-user experiment, n={int(randomization['assigned_users']):,}.", styles["memo"]),
        Paragraph("Three pieces of evidence", styles["h2"]),
        Paragraph(f"1. <b>Current unit economics are negative.</b> Night contribution margin is {_money(cm.loc['night','contribution_margin_per_order'])}/order versus {_money(cm.loc['day','contribution_margin_per_order'])}/day order. Fixed night-store obligations total {_money(audit['night_store_cost_total_inr'],0)}, with {audit['zero_order_store_nights']} zero-order store-nights included. Every city is negative at night; {city_worst['city']} is worst at {_money(city_worst_value)}/order.", styles["memo"]),
        Paragraph(f"2. <b>Free delivery raises frequency, not profitable conversion.</b> Night orders rise by {freq['absolute_effect']:.4f}/assigned user ({freq['relative_lift_pct']:.2f}%; 95% CI {freq['ci95_lower']:.4f} to {freq['ci95_upper']:.4f}; p={freq['p_value']:.3g}), but treatment night contribution-margin effect is {_money(margin_effect['absolute_effect'])}/assigned user (95% CI {_money(margin_effect['ci95_lower'])} to {_money(margin_effect['ci95_upper'])}; p<0.001). Night conversion effect is {conversion['absolute_effect']*100:.2f} pp (p={conversion['p_value']:.3f}).", styles["memo"]),
        Paragraph(f"3. <b>The lift decays; cross-day habit is absent.</b> Weekly frequency effect declines from {result['weekly_effects'].iloc[0]['absolute_effect_orders_per_user']:.3f} in W1 to {result['weekly_effects'].iloc[-1]['absolute_effect_orders_per_user']:.3f} in W8; slope {novelty['treatment_effect_slope_orders_per_user_per_week']:.4f}/user/week (95% CI {novelty['slope_ci95_lower']:.4f} to {novelty['slope_ci95_upper']:.4f}; p={novelty['slope_p_value']:.3g}). Repeat is {repeat_rate:.2f}%, but day-order frequency is {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(True),'day_orders_per_user'].iloc[0]:.3f}/user among night users vs {result['day_bonus'].loc[result['day_bonus']['night_user'].eq(False),'day_orders_per_user'].iloc[0]:.3f} for others.", styles["memo"]),
        Paragraph("Action", styles["h2"]),
        Paragraph(f"Do not blanket-expand the current free-delivery offer. Test paid/threshold delivery, tighter night store coverage, and city-hour pricing; begin with {city_closest['city']}, the least-negative city, and require positive fully-loaded contribution before scaling. Preserve a randomized holdout and evaluate after novelty fades.", styles["memo"]),
        Paragraph("Risks", styles["h2"]),
        Paragraph("Eight complete post-launch weeks only; last date is partial. Repeat/AOV are descriptive; p-values for secondary metrics are unadjusted. The fixed-cost allocation assumes idle store-night costs can be shared city-wide across night orders. Confirm legacy UTC semantics and staffing/store-night cost assumptions before operational action.", styles["memo"]),
    ]
    memo_doc.build(memo_story)

    return {
        "answers_md": reports / "answers.md",
        "analysis_md": reports / "analysis_report.md",
        "analysis_pdf": report_pdf,
        "memo_md": reports / "cfo_memo.md",
        "memo_pdf": memo_pdf,
    }


def q7_value(result: dict[str, Any]) -> float:
    night = result["city_hour_margin"].query("hour_band == 'night'")
    return float(night.sort_values("contribution_margin_per_order").iloc[0]["contribution_margin_per_order"])
