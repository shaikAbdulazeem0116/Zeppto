from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from zippto_analysis.analysis import format_inr
from zippto_analysis.dashboard_metrics import kpis

DATA = ROOT / "data" / "processed"

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
st.title("Zippto Night Owl | Unit economics & experiment readout")
st.caption("Launch cohort: 28 Sep–23 Nov 2026 IST. Order facts are identifier-free aggregates; all currency is INR.")


@st.cache_data
def load_data():
    facts = pd.read_parquet(DATA / "dashboard_facts.parquet")
    facts["order_date"] = pd.to_datetime(facts["order_date"])
    return (
        facts,
        pd.read_csv(DATA / "experiment_effects.csv"),
        pd.read_csv(DATA / "experiment_weekly_summary.csv"),
        pd.read_csv(DATA / "night_repeat_rate_by_city_group.csv"),
        pd.read_csv(DATA / "contribution_margin_by_band.csv"),
    )


try:
    facts, experiment_effects, experiment_weekly, repeat_metrics, overall_margin = load_data()
except FileNotFoundError:
    st.error("Dashboard data is missing. From the project folder, run: python scripts/download_data.py, then python run_analysis.py")
    st.stop()

with st.sidebar:
    st.header("Filters")
    cities = st.multiselect("City", sorted(facts["city"].dropna().unique()), default=sorted(facts["city"].dropna().unique()))
    hour_bands = st.multiselect("Hour band", ["night", "day"], default=["night", "day"])
    week_options = facts[["week_no", "week_label"]].drop_duplicates().sort_values("week_no")
    week_map = dict(zip(week_options["week_label"], week_options["week_no"]))
    selected_weeks = st.multiselect("Launch week", list(week_map), default=list(week_map))
    groups = sorted(facts["experiment_group"].dropna().unique())
    selected_groups = st.multiselect("Experiment group", groups, default=groups)

selected_week_numbers = [week_map[w] for w in selected_weeks]
selected = facts.loc[
    facts["city"].isin(cities)
    & facts["hour_band"].isin(hour_bands)
    & facts["week_no"].isin(selected_week_numbers)
    & facts["experiment_group"].isin(selected_groups)
].copy()
metrics = kpis(selected)

# Repeat rate is defined for the full post-launch window; it intentionally ignores week/hour-band filters.
repeat_slice = repeat_metrics.loc[
    repeat_metrics["city"].isin(cities) & repeat_metrics["experiment_group"].isin(selected_groups)
]
repeat_customers = int(repeat_slice["night_customers"].sum()) if len(repeat_slice) else 0
repeaters = int(repeat_slice["repeat_customers"].sum()) if len(repeat_slice) else 0
repeat_rate = repeaters / repeat_customers if repeat_customers else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Delivered orders", f"{metrics['orders']:,}")
c2.metric("GMV", f"₹{metrics['gmv']:,.0f}")
c3.metric("AOV", f"₹{metrics['aov']:,.0f}" if metrics["orders"] else "—")
c4.metric("Contribution / order", format_inr(metrics["margin_per_order"]) if metrics["orders"] else "—")
c5.metric("On-time", f"{metrics['on_time_rate']:.1%}" if metrics["orders"] else "—")
c6.metric("Night repeat rate", f"{repeat_rate:.1%}")
st.caption(f"Night repeat uses {repeat_customers:,} customers and 2+ night orders across the full launch window; week/hour filters do not change this KPI.")

if selected.empty:
    st.warning("No rows match the selected filters.")
    st.stop()

weekly = selected.groupby(["week_no", "week_label", "hour_band", "experiment_group"], as_index=False).agg(
    orders=("order_count", "sum"), gmv=("gmv", "sum"), contribution_margin=("contribution_margin", "sum"),
    on_time_rate=("on_time", "mean"),
)
weekly["margin_per_order"] = weekly["contribution_margin"] / weekly["orders"]
city_band = selected.groupby(["city", "hour_band"], as_index=False).agg(
    orders=("order_count", "sum"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum"),
    contribution_margin=("contribution_margin", "sum"), on_time_rate=("on_time", "mean"),
)
city_band["margin_per_order"] = city_band["contribution_margin"] / city_band["orders"]

left, right = st.columns((1.4, 1))
with left:
    st.subheader("Weekly demand and GMV")
    fig = px.line(
        weekly, x="week_no", y="orders", color="hour_band", line_dash="experiment_group",
        markers=True, hover_data={"week_label": True, "gmv": ":,.0f", "margin_per_order": ":.2f"},
        labels={"week_no": "Launch week", "orders": "Delivered orders", "hour_band": "Hour band", "experiment_group": "Experiment"},
    )
    fig.update_layout(legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)
with right:
    st.subheader("Contribution margin per order by city")
    fig = px.bar(
        city_band, x="city", y="margin_per_order", color="hour_band", barmode="group",
        hover_data={"orders": ":,", "contribution_margin": ":,.0f"},
        labels={"city": "City", "margin_per_order": "INR / order", "hour_band": "Hour band"},
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#555")
    fig.update_layout(legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Filtered city × hour-band drill-down")
city_table = city_band.copy()
for col in ["gmv", "net_gmv", "contribution_margin", "margin_per_order"]:
    city_table[col] = city_table[col].round(2)
city_table["on_time_rate"] = (100 * city_table["on_time_rate"]).round(2)
st.dataframe(city_table.rename(columns={"on_time_rate": "on_time_pct"}), use_container_width=True, hide_index=True)

st.subheader("Experiment readout (assigned-user analysis)")
show_metrics = [
    "Night conversion (>=1 delivered night order)",
    "Night orders per assigned user",
    "Day orders per assigned user",
    "Night AOV per active night customer",
    "Night contribution margin per assigned user",
]
exp_view = experiment_effects.loc[experiment_effects["metric"].isin(show_metrics), [
    "metric", "control_mean", "free_delivery_mean", "absolute_effect", "relative_lift_pct", "ci95_lower", "ci95_upper", "p_value"
]].copy()
for col in ["control_mean", "free_delivery_mean", "absolute_effect", "relative_lift_pct", "ci95_lower", "ci95_upper", "p_value"]:
    exp_view[col] = exp_view[col].round(4)
st.dataframe(exp_view, use_container_width=True, hide_index=True)

exp_week = experiment_weekly.loc[experiment_weekly["week_no"].le(8)].copy()
fig = px.line(
    exp_week, x="week_no", y="mean_night_orders_per_user", color="experiment_group", markers=True,
    labels={"week_no": "Full launch week", "mean_night_orders_per_user": "Night orders / assigned user", "experiment_group": "Group"},
)
st.plotly_chart(fig, use_container_width=True)
st.caption("Novelty view uses the 8 complete launch weeks only. Confidence intervals and randomisation checks are in reports/ and data/processed/.")

st.subheader("Rows in the current filtered view")
detail = selected.groupby(["order_date", "city", "hour_band", "experiment_group"], as_index=False).agg(
    orders=("order_count", "sum"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum"),
    contribution_margin=("contribution_margin", "sum"), on_time_rate=("on_time", "mean"),
)
detail["on_time_pct"] = (100 * detail.pop("on_time_rate")).round(2)
st.dataframe(detail, use_container_width=True, hide_index=True)
st.download_button("Download filtered aggregate rows (CSV)", selected.to_csv(index=False).encode("utf-8"), "zippto_filtered_facts.csv", "text/csv")
st.caption("Night store costs include every enabled store-night since launch, including zero-order store-nights; idle-night costs are allocated city-wide across that city's night orders.")
