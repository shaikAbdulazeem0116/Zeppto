"""End-to-end Zippto Night Owl analysis and reproducible output generation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols

from .pipeline import (
    allocate_night_store_costs,
    build_store_nights,
    clean_source_rows,
    contribution_margin_summary,
)

LAUNCH_DATE = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def _as_float(value: Any) -> float:
    return float(value) if pd.notna(value) else float("nan")


def relative_lift_pct(effect: float, baseline: float) -> float:
    """Return percent lift only for a positive baseline; negative baselines mislead."""
    if not np.isfinite(baseline) or baseline <= 0 or not np.isfinite(effect):
        return math.nan
    return float(100 * effect / baseline)


def format_inr(value: float, digits: int = 2) -> str:
    """Format INR with a conventional minus sign before the currency symbol."""
    if not np.isfinite(value):
        return "n/a"
    if value < 0:
        return f"−₹{abs(value):,.{digits}f}"
    return f"₹{value:,.{digits}f}"


def mean_effect(treatment: Any, control: Any) -> dict[str, float]:
    """Welch treatment-minus-control difference, 95% CI, and two-sided p-value."""
    t = np.asarray(pd.Series(treatment).dropna(), dtype=float)
    c = np.asarray(pd.Series(control).dropna(), dtype=float)
    if not len(t) or not len(c):
        return {"difference": math.nan, "ci_lower": math.nan, "ci_upper": math.nan, "p_value": math.nan}
    difference = float(t.mean() - c.mean())
    se2_t = float(t.var(ddof=1) / len(t)) if len(t) > 1 else 0.0
    se2_c = float(c.var(ddof=1) / len(c)) if len(c) > 1 else 0.0
    se = math.sqrt(se2_t + se2_c)
    if se == 0:
        return {"difference": difference, "ci_lower": difference, "ci_upper": difference, "p_value": 1.0}
    denom = (se2_t**2 / max(len(t) - 1, 1)) + (se2_c**2 / max(len(c) - 1, 1))
    degrees_freedom = (se2_t + se2_c) ** 2 / denom if denom else max(len(t) + len(c) - 2, 1)
    critical = float(stats.t.ppf(0.975, degrees_freedom))
    test = stats.ttest_ind(t, c, equal_var=False, nan_policy="omit")
    return {
        "difference": difference,
        "ci_lower": difference - critical * se,
        "ci_upper": difference + critical * se,
        "p_value": float(test.pvalue),
    }


def _wilson(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total <= 0:
        return (math.nan, math.nan)
    p = successes / total
    den = 1 + z * z / total
    center = (p + z * z / (2 * total)) / den
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / den
    return center - half, center + half


def proportion_effect(
    treatment_successes: int,
    treatment_n: int,
    control_successes: int,
    control_n: int,
) -> dict[str, float]:
    """Difference in proportions with Newcombe-Wilson 95% CI and pooled z-test."""
    if treatment_n <= 0 or control_n <= 0:
        return {"difference": math.nan, "ci_lower": math.nan, "ci_upper": math.nan, "p_value": math.nan}
    p_t = treatment_successes / treatment_n
    p_c = control_successes / control_n
    diff = p_t - p_c
    lo_t, hi_t = _wilson(treatment_successes, treatment_n)
    lo_c, hi_c = _wilson(control_successes, control_n)
    lower = diff - math.sqrt((p_t - lo_t) ** 2 + (hi_c - p_c) ** 2)
    upper = diff + math.sqrt((hi_t - p_t) ** 2 + (p_c - lo_c) ** 2)
    pooled = (treatment_successes + control_successes) / (treatment_n + control_n)
    se = math.sqrt(pooled * (1 - pooled) * (1 / treatment_n + 1 / control_n))
    z_score = diff / se if se else 0.0
    p_value = float(2 * stats.norm.sf(abs(z_score))) if se else 1.0
    return {"difference": diff, "ci_lower": lower, "ci_upper": upper, "p_value": p_value}


def raw_quality_summary(raw: pd.DataFrame) -> dict[str, int]:
    """Capture raw-only counts before the cleaning function drops/normalizes rows."""
    test_rows = raw["is_test"].astype("string").str.strip().str.casefold().isin(["true", "1", "yes"])
    city_values = raw["city"].astype("string").str.strip()
    return {
        "raw_test_rows": int(test_rows.sum()),
        "raw_city_categories": int(city_values.nunique()),
    }


def _load_inputs(project_root: Path) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], dict[str, Any]]:
    source = project_root / "data" / "raw" / "source"
    raw = pd.read_csv(source / "orders.csv", keep_default_na=False, low_memory=False)
    cleaned_all, audit = clean_source_rows(raw)
    audit.update(raw_quality_summary(raw))
    dimensions = {
        "customers": pd.read_csv(source / "customers.csv", keep_default_na=False),
        "stores": pd.read_csv(source / "stores.csv", keep_default_na=False),
        "riders": pd.read_csv(source / "riders.csv", keep_default_na=False),
        "assignments": pd.read_csv(source / "experiment_assignment.csv", keep_default_na=False),
        "rider_costs": pd.read_csv(source / "cost_rider_by_hour.csv"),
    }
    with (source / "cost_sheet.json").open(encoding="utf-8") as f:
        dimensions["costs"] = json.load(f)
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        cleaned_all[col] = pd.to_numeric(cleaned_all[col], errors="coerce")
    dimensions["customers"]["city"] = dimensions["customers"]["city"].map(lambda x: x.strip())
    dimensions["customers"]["signup_date"] = pd.to_datetime(dimensions["customers"]["signup_date"], errors="coerce")
    dimensions["assignments"]["assigned_at"] = pd.to_datetime(dimensions["assignments"]["assigned_at"], errors="coerce")
    dimensions["stores"]["night_enabled"] = dimensions["stores"]["night_enabled"].astype(str).str.casefold().isin(["true", "1", "yes"])
    dimensions["rider_costs"]["hour"] = pd.to_numeric(dimensions["rider_costs"]["hour"], errors="coerce").astype(int)
    dimensions["rider_costs"]["rider_cost_per_order"] = pd.to_numeric(dimensions["rider_costs"]["rider_cost_per_order"], errors="coerce")
    return cleaned_all, dimensions, audit


def _mean_row(name: str, unit: str, treatment: pd.Series, control: pd.Series) -> dict[str, Any]:
    eff = mean_effect(treatment, control)
    control_mean = float(control.mean()) if len(control) else math.nan
    treatment_mean = float(treatment.mean()) if len(treatment) else math.nan
    return {
        "metric": name,
        "unit": unit,
        "control_mean": control_mean,
        "free_delivery_mean": treatment_mean,
        "absolute_effect": eff["difference"],
        "relative_lift_pct": relative_lift_pct(eff["difference"], control_mean),
        "ci95_lower": eff["ci_lower"],
        "ci95_upper": eff["ci_upper"],
        "p_value": eff["p_value"],
        "n_control": len(control),
        "n_free_delivery": len(treatment),
    }


def _proportion_row(name: str, unit: str, t_success: int, t_n: int, c_success: int, c_n: int) -> dict[str, Any]:
    eff = proportion_effect(t_success, t_n, c_success, c_n)
    c_mean = c_success / c_n if c_n else math.nan
    t_mean = t_success / t_n if t_n else math.nan
    return {
        "metric": name,
        "unit": unit,
        "control_mean": c_mean,
        "free_delivery_mean": t_mean,
        "absolute_effect": eff["difference"],
        "relative_lift_pct": relative_lift_pct(eff["difference"], c_mean),
        "ci95_lower": eff["ci_lower"],
        "ci95_upper": eff["ci_upper"],
        "p_value": eff["p_value"],
        "n_control": c_n,
        "n_free_delivery": t_n,
    }


def _user_level_outcomes(
    assignments: pd.DataFrame, customers: pd.DataFrame, launch_orders: pd.DataFrame, prelaunch_orders: pd.DataFrame
) -> pd.DataFrame:
    users = assignments[["customer_id", "experiment_group"]].drop_duplicates("customer_id").merge(
        customers[["customer_id", "city"]], on="customer_id", how="left"
    )
    users["city"] = users["city"].fillna("Unknown")
    launch = launch_orders.loc[launch_orders["experiment_group"].isin(["free_delivery", "control"])].copy()
    if launch.empty:
        by_user = pd.DataFrame(columns=["customer_id", "night_orders", "day_orders", "night_gmv", "night_margin", "day_gmv", "any_order"])
    else:
        launch["night_gmv_order"] = np.where(launch["night"], launch["gmv"], 0.0)
        launch["day_gmv_order"] = np.where(~launch["night"], launch["gmv"], 0.0)
        launch["night_order"] = launch["night"].astype(int)
        launch["day_order"] = (~launch["night"]).astype(int)
        launch["night_margin_order"] = np.where(launch["night"], launch["contribution_margin"], 0.0)
        launch["day_margin_order"] = np.where(~launch["night"], launch["contribution_margin"], 0.0)
        by_user = launch.groupby("customer_id", as_index=False).agg(
            night_orders=("night_order", "sum"), day_orders=("day_order", "sum"),
            night_gmv=("night_gmv_order", "sum"), day_gmv=("day_gmv_order", "sum"),
            night_margin=("night_margin_order", "sum"), day_margin=("day_margin_order", "sum"),
            all_orders=("order_id", "size"),
        )
    users = users.merge(by_user, on="customer_id", how="left")
    for col in ["night_orders", "day_orders", "night_gmv", "day_gmv", "night_margin", "day_margin", "all_orders"]:
        users[col] = users[col].fillna(0)
    users["night_conversion"] = users["night_orders"].gt(0)
    users["any_postlaunch_conversion"] = users["all_orders"].gt(0)
    users["night_aov_user"] = users["night_gmv"].div(users["night_orders"].replace(0, np.nan))
    pre = prelaunch_orders.groupby("customer_id").size().rename("prelaunch_delivered_orders")
    users = users.merge(pre, left_on="customer_id", right_index=True, how="left")
    users["prelaunch_delivered_orders"] = users["prelaunch_delivered_orders"].fillna(0)
    return users


def _experiment_analysis(
    users: pd.DataFrame, launch_orders: pd.DataFrame, launch_date: pd.Timestamp
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any], pd.DataFrame, pd.DataFrame]:
    control = users.loc[users["experiment_group"].eq("control")]
    treatment = users.loc[users["experiment_group"].eq("free_delivery")]
    metrics = [
        _proportion_row(
            "Night conversion (>=1 delivered night order)", "share of assigned users",
            int(treatment["night_conversion"].sum()), len(treatment),
            int(control["night_conversion"].sum()), len(control),
        ),
        _mean_row("Night orders per assigned user", "orders/user", treatment["night_orders"], control["night_orders"]),
        _mean_row("Day orders per assigned user", "orders/user", treatment["day_orders"], control["day_orders"]),
        _mean_row("Night AOV per active night customer", "INR/customer", treatment["night_aov_user"].dropna(), control["night_aov_user"].dropna()),
        _mean_row("Night contribution margin per assigned user", "INR/user", treatment["night_margin"], control["night_margin"]),
        _mean_row("Any delivered-order conversion", "share of assigned users", treatment["any_postlaunch_conversion"].astype(float), control["any_postlaunch_conversion"].astype(float)),
    ]
    effects = pd.DataFrame(metrics)

    launch_orders = launch_orders.copy()
    launch_orders["week_no"] = ((launch_orders["created_at_ist"].dt.date - launch_date.date()).map(lambda d: d.days) // 7 + 1).astype(int)
    full_weeks = 8
    week_grid = users[["customer_id", "experiment_group"]].merge(
        pd.DataFrame({"week_no": range(1, full_weeks + 1)}), how="cross"
    )
    weekly_orders = launch_orders.loc[launch_orders["week_no"].between(1, full_weeks) & launch_orders["night"]].groupby(
        ["customer_id", "week_no"]
    ).size().rename("night_orders")
    weekly = week_grid.merge(weekly_orders, left_on=["customer_id", "week_no"], right_index=True, how="left")
    weekly["night_orders"] = weekly["night_orders"].fillna(0)
    weekly_summary = weekly.groupby(["week_no", "experiment_group"], as_index=False).agg(
        assigned_users=("customer_id", "nunique"), mean_night_orders_per_user=("night_orders", "mean"),
        total_night_orders=("night_orders", "sum"),
    )
    weekly_effects = []
    for week_no in range(1, full_weeks + 1):
        w = weekly.loc[weekly["week_no"].eq(week_no)]
        t = w.loc[w["experiment_group"].eq("free_delivery"), "night_orders"]
        c = w.loc[w["experiment_group"].eq("control"), "night_orders"]
        effect = mean_effect(t, c)
        weekly_effects.append({
            "week_no": week_no,
            "control_mean_orders_per_user": float(c.mean()),
            "free_delivery_mean_orders_per_user": float(t.mean()),
            "absolute_effect_orders_per_user": effect["difference"],
            "ci95_lower": effect["ci_lower"], "ci95_upper": effect["ci_upper"],
            "p_value": effect["p_value"],
        })
    weekly_effects_df = pd.DataFrame(weekly_effects)
    weekly_for_model = weekly.copy()
    weekly_for_model["treatment"] = weekly_for_model["experiment_group"].eq("free_delivery").astype(int)
    novelty = ols("night_orders ~ C(week_no) + treatment + treatment:week_no", data=weekly_for_model).fit(
        cov_type="cluster", cov_kwds={"groups": weekly_for_model["customer_id"]}
    )
    slope_key = "treatment:week_no"
    novelty_summary = {
        "full_weeks_modeled": full_weeks,
        "treatment_effect_slope_orders_per_user_per_week": float(novelty.params.get(slope_key, math.nan)),
        "slope_ci95_lower": float(novelty.conf_int().loc[slope_key, 0]),
        "slope_ci95_upper": float(novelty.conf_int().loc[slope_key, 1]),
        "slope_p_value": float(novelty.pvalues.get(slope_key, math.nan)),
        "method": "OLS on assigned-user x full-week panel; week fixed effects; treatment-by-week linear interaction; customer-clustered standard errors.",
    }

    # Randomisation diagnostics at the assigned-user level.
    city_table = pd.crosstab(users["city"], users["experiment_group"])
    chi2, city_p, _, _ = stats.chi2_contingency(city_table)
    pre_t = treatment["prelaunch_delivered_orders"].astype(float)
    pre_c = control["prelaunch_delivered_orders"].astype(float)
    pre_effect = mean_effect(pre_t, pre_c)
    pooled_sd = math.sqrt((pre_t.var(ddof=1) + pre_c.var(ddof=1)) / 2) if len(pre_t) > 1 and len(pre_c) > 1 else math.nan
    randomization = {
        "assigned_users": int(len(users)),
        "control_users": int(len(control)),
        "free_delivery_users": int(len(treatment)),
        "city_balance_chi_square_p": float(city_p),
        "max_city_share_gap_percentage_points": float((city_table.div(city_table.sum(axis=0), axis=1).diff(axis=1).iloc[:, -1].abs().max()) * 100) if city_table.shape[1] > 1 else math.nan,
        "prelaunch_orders_per_user_control": float(pre_c.mean()),
        "prelaunch_orders_per_user_free_delivery": float(pre_t.mean()),
        "prelaunch_orders_mean_difference": pre_effect["difference"],
        "prelaunch_orders_difference_ci95_lower": pre_effect["ci_lower"],
        "prelaunch_orders_difference_ci95_upper": pre_effect["ci_upper"],
        "prelaunch_orders_difference_p_value": pre_effect["p_value"],
        "prelaunch_orders_standardized_mean_difference": float((pre_t.mean() - pre_c.mean()) / pooled_sd) if pooled_sd else math.nan,
    }
    randomization_df = pd.DataFrame([randomization])
    return effects, weekly_effects_df, novelty_summary, randomization_df, weekly_summary


def run_analysis(project_root: str | Path) -> dict[str, Any]:
    """Run the complete analysis and write shareable aggregate outputs."""
    root = Path(project_root).resolve()
    processed_dir = root / "data" / "processed"
    reports_dir = root / "reports"
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    all_rows, dims, audit = _load_inputs(root)
    costs = dims["costs"]
    delivered = all_rows.loc[all_rows["status"].eq("DELIVERED")].copy().reset_index(drop=True)
    refunds = all_rows.loc[all_rows["status"].eq("REFUNDED")].copy()
    refunds["base_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    refund_by_order = (-refunds.groupby("base_order_id")["gmv"].sum()).clip(lower=0).rename("refunded_gmv")
    delivered = delivered.merge(refund_by_order, left_on="order_id", right_index=True, how="left")
    delivered["refunded_gmv"] = delivered["refunded_gmv"].fillna(0.0)
    linked_refund_ids = set(delivered.loc[delivered["refunded_gmv"].gt(0), "order_id"])
    refund_link_audit = {
        "refund_rows_retained": int(len(refunds)),
        "refund_rows_negative_gmv": int(refunds["gmv"].lt(0).sum()),
        "refund_rows_linked_to_delivered_orders": int(refunds["base_order_id"].isin(set(delivered["order_id"])).sum()),
        "refund_rows_unlinked_to_delivered_orders": int((~refunds["base_order_id"].isin(set(delivered["order_id"]))).sum()),
        "delivered_orders_with_refund": int(len(linked_refund_ids)),
    }
    delivered["net_gmv"] = delivered["gmv"] - delivered["refunded_gmv"]
    delivered["net_revenue"] = costs["gross_margin_on_goods"] * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    rider_cost_map = dims["rider_costs"].set_index("hour")["rider_cost_per_order"]
    delivered["rider_cost"] = delivered["hour"].astype("Int64").map(rider_cost_map).astype(float)
    delivered["packaging_cost"] = float(costs["packaging_cost_per_order"])
    delivered["on_time"] = delivered["delivered_minutes"].le(delivered["promised_minutes"])
    assignments = dims["assignments"].copy()
    group_map = assignments.drop_duplicates("customer_id").set_index("customer_id")["experiment_group"]
    delivered["experiment_group"] = delivered["customer_id"].map(group_map).fillna("unassigned")

    end_date = all_rows["created_at_ist"].max().date()
    store_nights = build_store_nights(dims["stores"], LAUNCH_DATE, end_date, costs["night_store_cost_per_store_per_night_inr"])
    launch_mask = delivered["created_at_ist"].ge(LAUNCH_DATE)
    launch_orders = delivered.loc[launch_mask].copy()
    launch_orders["week_no"] = ((launch_orders["created_at_ist"].dt.date - LAUNCH_DATE.date()).map(lambda d: d.days) // 7 + 1).astype(int)
    launch_orders["week_label"] = launch_orders["week_no"].map(lambda n: f"W{n}" + (" (partial)" if n > 8 else ""))
    launch_orders = allocate_night_store_costs(launch_orders, store_nights)
    total_allocated_store_cost = float(launch_orders.loc[launch_orders["night"], "night_store_cost_allocated"].sum())
    total_store_cost = float(store_nights["fixed_cost"].sum())
    if not np.isclose(total_allocated_store_cost, total_store_cost, rtol=1e-8, atol=0.01):
        raise AssertionError(f"Allocated night store cost {total_allocated_store_cost:.2f} != obligations {total_store_cost:.2f}")

    # Main twelve questions.
    cm_summary = contribution_margin_summary(launch_orders, store_nights)
    city_gmv = launch_orders.groupby("city", as_index=False).agg(
        gross_gmv=("gmv", "sum"), refunds=("refunded_gmv", "sum"), delivered_orders=("order_id", "size")
    )
    city_gmv["net_gmv"] = city_gmv["gross_gmv"] - city_gmv["refunds"]
    city_gmv = city_gmv.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    launch_count = len(launch_orders)
    night_orders = launch_orders.loc[launch_orders["night"]]
    day_orders = launch_orders.loc[~launch_orders["night"]]
    night_repeat_counts = night_orders.groupby("customer_id").size()
    repeat_rate = float(night_repeat_counts.ge(2).sum() / len(night_repeat_counts)) if len(night_repeat_counts) else math.nan
    refund_rates = launch_orders.groupby("hour_band").agg(gmv=("gmv", "sum"), refunded_gmv=("refunded_gmv", "sum"))
    refund_rates["refund_rate_pct"] = 100 * refund_rates["refunded_gmv"] / refund_rates["gmv"]

    city_cost = store_nights.groupby("city")["fixed_cost"].sum()
    city_rows = []
    for city, group in launch_orders.groupby("city"):
        n = int(len(group))
        band_rows = []
        for band in ["night", "day"]:
            subset = group.loc[group["hour_band"].eq(band)]
            n_band = len(subset)
            variable = float((subset["net_revenue"] - subset["rider_cost"] - subset["packaging_cost"]).sum())
            fixed = float(city_cost.get(city, 0.0)) if band == "night" else 0.0
            cm = variable - fixed
            band_rows.append({
                "city": city, "hour_band": band, "orders": int(n_band), "variable_contribution": variable,
                "night_store_cost": fixed, "total_contribution_margin": cm,
                "contribution_margin_per_order": cm / n_band if n_band else math.nan,
            })
        city_rows.extend(band_rows)
    city_hour_margin = pd.DataFrame(city_rows)
    city_night = city_hour_margin.loc[city_hour_margin["hour_band"].eq("night")].sort_values("contribution_margin_per_order")
    q7_city = str(city_night.iloc[0]["city"]) if len(city_night) else "No night orders"

    user_outcomes = _user_level_outcomes(
        assignments, dims["customers"], launch_orders,
        delivered.loc[delivered["created_at_ist"].lt(LAUNCH_DATE)],
    )
    effects, weekly_effects, novelty, randomization, weekly_summary = _experiment_analysis(user_outcomes, launch_orders, LAUNCH_DATE)
    exp_user_counts = user_outcomes.groupby("experiment_group")["customer_id"].nunique().to_dict()
    exp_freq = user_outcomes.groupby("experiment_group")["night_orders"].mean().to_dict()
    control_rate = float(exp_freq.get("control", 0))
    q12_lift = (float(exp_freq.get("free_delivery", 0)) / control_rate - 1) * 100 if control_rate else math.nan

    answers = [
        (1, "Delivered orders after cleaning (all 16 weeks)", f"{len(delivered):,}", "SELECT COUNT(*) FROM cleaned_delivered_orders;"),
        (2, "Net GMV by city since launch, ranked", "; ".join(f"{r.city}: ₹{r.net_gmv:,.2f}" for r in city_gmv.itertuples()), "SELECT city, SUM(gmv - refunded_gmv) AS net_gmv FROM launch_delivered_orders GROUP BY city ORDER BY net_gmv DESC;"),
        (3, "Night orders as share of launch-period orders", f"{(100 * len(night_orders) / launch_count):.2f}% ({len(night_orders):,}/{launch_count:,})", "SELECT 100.0 * SUM(CASE WHEN hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*) FROM launch_delivered_orders;"),
        (4, "Average GMV per night/day order since launch", f"Night ₹{night_orders['gmv'].mean():,.2f}; Day ₹{day_orders['gmv'].mean():,.2f}", "SELECT hour_band, AVG(gmv) AS aov FROM launch_delivered_orders GROUP BY hour_band;"),
        (5, "On-time delivery rate since launch", f"Night {100*night_orders['on_time'].mean():.2f}%; Day {100*day_orders['on_time'].mean():.2f}%", "SELECT hour_band, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) FROM launch_delivered_orders GROUP BY hour_band;"),
        (6, "Contribution margin per order since launch", f"Night {format_inr(cm_summary.loc[cm_summary.hour_band.eq('night'),'contribution_margin_per_order'].iloc[0])}; Day {format_inr(cm_summary.loc[cm_summary.hour_band.eq('day'),'contribution_margin_per_order'].iloc[0])}", "SELECT hour_band, (SUM(net_revenue-rider_cost-packaging_cost)-SUM(night_store_cost_allocated))/COUNT(*) FROM launch_delivered_orders GROUP BY hour_band;"),
        (7, "City with most negative night CM per order", f"{q7_city} ({format_inr(city_night.iloc[0]['contribution_margin_per_order'])}/order)", "SELECT city, total_contribution_margin / night_orders AS cm_per_order FROM city_night_margin ORDER BY cm_per_order ASC LIMIT 1;"),
        (8, "Night repeat rate since launch", f"{100*repeat_rate:.2f}% ({int(night_repeat_counts.ge(2).sum()):,}/{len(night_repeat_counts):,} night customers)", "SELECT 100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*) FROM (SELECT customer_id, COUNT(*) AS night_orders FROM launch_delivered_orders WHERE hour BETWEEN 0 AND 3 GROUP BY customer_id);"),
        (9, "Refunded GMV as share of GMV", f"Night {refund_rates.loc['night','refund_rate_pct']:.2f}%; Day {refund_rates.loc['day','refund_rate_pct']:.2f}%", "SELECT hour_band, 100.0 * SUM(refunded_gmv) / SUM(gmv) FROM launch_delivered_orders GROUP BY hour_band;"),
        (10, "Duplicate order rows removed", f"{audit['duplicate_order_rows_removed']:,} (including {audit['exact_duplicate_rows']:,} literal exact duplicates)", "SELECT COUNT(*) FROM (SELECT ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_priority, raw_row_number) AS row_rank FROM raw_orders) ranked WHERE row_rank > 1;"),
        (11, "Raw rows with UTC-stamped timestamps", f"{audit['utc_timestamp_rows']:,}", "SELECT COUNT(*) FROM raw_orders WHERE RIGHT(created_at, 1) = 'Z';"),
        (12, "Night orders per assigned user; free-delivery vs control", f"Free {exp_freq.get('free_delivery', math.nan):.4f}; Control {exp_freq.get('control', math.nan):.4f}; lift {q12_lift:.2f}%", "SELECT experiment_group, SUM(night_orders) / COUNT(DISTINCT customer_id) AS night_orders_per_assigned_user FROM assigned_user_night_orders GROUP BY experiment_group;"),
    ]
    answers_df = pd.DataFrame(answers, columns=["question_no", "question", "answer", "query"])

    # M1 audit with before/after row counts and explicit fixes.
    raw_test_rows = audit["raw_test_rows"]
    raw_city_categories = audit["raw_city_categories"]
    cleaned_city_categories = int(all_rows["city"].nunique())
    quality_rows = [
        {"issue": "Duplicate order IDs / mirror rows", "rows_affected": audit["duplicate_order_rows_removed"], "before_rows": audit["raw_rows"], "after_rows": audit["rows_after_dedup"], "fix": "Keep one row per order_id after normalizing; prefer app source over legacy_pos mirror, stable first row for ties."},
        {"issue": "Literal exact duplicate rows (subset of duplicate order IDs)", "rows_affected": audit["exact_duplicate_rows"], "before_rows": audit["raw_rows"], "after_rows": audit["raw_rows"]-audit["exact_duplicate_rows"], "fix": "Removed by order_id deduplication; count is reported separately and is not added again to duplicate total."},
        {"issue": "Test orders", "rows_affected": audit["test_rows_removed_after_dedup"], "before_rows": audit["rows_after_dedup"], "after_rows": audit["rows_after_test_removal"], "fix": f"Drop is_test=true rows after deduplication; {raw_test_rows:,} raw test rows included {raw_test_rows-audit['test_rows_removed_after_dedup']:,} duplicates."},
        {"issue": "City spelling/case/whitespace variants", "rows_affected": audit["city_rows_standardized"], "before_rows": raw_city_categories, "after_rows": cleaned_city_categories, "fix": "Trim and case-fold city names; map BLR/Bangalore to Bengaluru, Bombay to Mumbai, Gurgaon to Gurugram, and Hyd to Hyderabad."},
        {"issue": "UTC and IST mixed timestamps", "rows_affected": audit["utc_timestamp_rows"], "before_rows": audit["raw_rows"], "after_rows": audit["invalid_timestamp_rows"], "fix": "Convert Z-suffixed UTC timestamps to Asia/Kolkata; interpret naive timestamps as already IST. Night classification follows converted IST hour 00–03."},
        {"issue": "Refunds as negative rows", "rows_affected": refund_link_audit["refund_rows_negative_gmv"], "before_rows": audit["rows_after_test_removal"], "after_rows": audit["rows_after_test_removal"], "fix": "Retain as separate rows, strip the -R suffix to link the original order, and sum absolute negative GMV into refunded_gmv; do not count refund rows as orders."},
        {"issue": "Non-delivered statuses excluded from order metrics", "rows_affected": audit["refund_rows_after_cleaning"] + audit["cancelled_rows_after_cleaning"], "before_rows": audit["rows_after_test_removal"], "after_rows": len(delivered), "fix": "Use DELIVERED rows only for order counts and per-order metrics; refunds stay in the refund ledger and cancelled rows are excluded."},
        {"issue": "Invalid timestamps", "rows_affected": audit["invalid_timestamp_rows"], "before_rows": audit["raw_rows"], "after_rows": audit["raw_rows"]-audit["invalid_timestamp_rows"], "fix": "No invalid timestamps found after mixed-format parse."},
    ]
    quality_df = pd.DataFrame(quality_rows)

    # City-by-hour-band margins include all city store-night fixed obligations.
    hour_rows = []
    for city in sorted(launch_orders["city"].unique()):
        city_orders = launch_orders.loc[launch_orders["city"].eq(city)]
        city_fixed = float(city_cost.get(city, 0.0))
        for band in ["night", "day"]:
            subset = city_orders.loc[city_orders["hour_band"].eq(band)]
            n = len(subset)
            variable = float((subset["net_revenue"] - subset["rider_cost"] - subset["packaging_cost"]).sum())
            fixed = city_fixed if band == "night" else 0.0
            cm = variable - fixed
            hour_rows.append({"city": city, "hour_band": band, "orders": n, "gross_gmv": float(subset["gmv"].sum()),
                              "net_revenue": float(subset["net_revenue"].sum()), "rider_cost": float(subset["rider_cost"].sum()),
                              "packaging_cost": float(subset["packaging_cost"].sum()), "night_store_cost": fixed,
                              "total_contribution_margin": cm, "contribution_margin_per_order": cm/n if n else math.nan})
    city_hour_df = pd.DataFrame(hour_rows)

    # Repeat rate is launch-window user-level, with city and experiment group cuts.
    night_customer_counts = night_orders.groupby(["city", "experiment_group", "customer_id"]).size().rename("night_orders")
    repeat = night_customer_counts.reset_index().groupby(["city", "experiment_group"], as_index=False).agg(
        night_customers=("customer_id", "nunique"), repeat_customers=("night_orders", lambda s: int(s.ge(2).sum()))
    )
    repeat["repeat_rate_pct"] = 100 * repeat["repeat_customers"] / repeat["night_customers"]

    # Descriptive bonus: daytime orders among users who did / did not use nights.
    day_bonus = user_outcomes.assign(night_user=user_outcomes["night_orders"].gt(0)).groupby("night_user", as_index=False).agg(
        assigned_users=("customer_id", "nunique"), day_orders_per_user=("day_orders", "mean"),
        any_day_orders_share=("day_orders", lambda s: float(s.gt(0).mean())),
    )
    day_t = user_outcomes.loc[user_outcomes["night_orders"].gt(0), "day_orders"]
    day_c = user_outcomes.loc[user_outcomes["night_orders"].eq(0), "day_orders"]
    day_bonus.attrs["day_order_frequency_difference"] = mean_effect(day_t, day_c)

    # Simple four-week directional forecast from eight complete launch weeks.
    complete_week_orders = launch_orders.loc[launch_orders["week_no"].between(1, 8) & launch_orders["night"]].groupby("week_no").size().reindex(range(1, 9), fill_value=0)
    forecast_model = ols("orders ~ week_no", data=pd.DataFrame({"week_no": range(1, 9), "orders": complete_week_orders.values})).fit()
    future = pd.DataFrame({"week_no": range(9, 13)})
    pred = forecast_model.get_prediction(future).summary_frame(alpha=0.05)
    forecast_df = pd.DataFrame({
        "forecast_week_no": future["week_no"], "forecast_night_orders": pred["mean"].clip(lower=0),
        "prediction_interval_lower": pred["obs_ci_lower"].clip(lower=0), "prediction_interval_upper": pred["obs_ci_upper"].clip(lower=0),
        "method": "OLS linear trend over 8 complete launch weeks; prediction intervals; directional only.",
    })

    # Shareable facts include no customer/order identifiers or raw event timestamps.
    fact_cols = ["city", "order_date", "week_no", "week_label", "hour", "hour_band", "experiment_group",
                 "gmv", "net_gmv", "refunded_gmv", "discount", "net_revenue", "rider_cost", "packaging_cost",
                 "night_store_cost_allocated", "contribution_margin", "on_time"]
    dashboard_facts = launch_orders[fact_cols].copy()
    dashboard_facts["order_count"] = 1

    audit["refund_link_audit"] = refund_link_audit
    audit["night_store_cost_total_inr"] = total_store_cost
    audit["night_store_nights"] = int(len(store_nights))
    audit["zero_order_store_nights"] = int(len(store_nights) - launch_orders.loc[launch_orders["night"], ["store_id", "order_date"]].drop_duplicates().shape[0])
    audit["night_store_cost_allocated_inr"] = total_allocated_store_cost
    audit["launch_start_date_ist"] = str(LAUNCH_DATE.date())
    audit["launch_end_date_ist"] = str(end_date)
    audit["launch_delivered_orders"] = int(len(launch_orders))
    audit["night_launch_orders"] = int(len(night_orders))
    audit["day_launch_orders"] = int(len(day_orders))
    audit["unassigned_launch_orders"] = int(launch_orders["experiment_group"].eq("unassigned").sum())

    # Persist analytical outputs for the app and review.
    answers_df.to_csv(processed_dir / "answers.csv", index=False)
    quality_df.to_csv(processed_dir / "data_quality_audit.csv", index=False)
    city_gmv.to_csv(processed_dir / "net_gmv_by_city.csv", index=False)
    cm_summary.to_csv(processed_dir / "contribution_margin_by_band.csv", index=False)
    city_hour_df.to_csv(processed_dir / "contribution_margin_by_city_band.csv", index=False)
    effects.to_csv(processed_dir / "experiment_effects.csv", index=False)
    weekly_effects.to_csv(processed_dir / "experiment_weekly_effects.csv", index=False)
    weekly_summary.to_csv(processed_dir / "experiment_weekly_summary.csv", index=False)
    randomization.to_csv(processed_dir / "randomization_checks.csv", index=False)
    repeat.to_csv(processed_dir / "night_repeat_rate_by_city_group.csv", index=False)
    day_bonus.to_csv(processed_dir / "daytime_habit_bonus.csv", index=False)
    forecast_df.to_csv(processed_dir / "night_demand_forecast.csv", index=False)
    dashboard_facts.to_parquet(processed_dir / "dashboard_facts.parquet", index=False)
    # Cleaned delivered order table is local-only; .gitignore prevents its publication.
    delivered.to_parquet(processed_dir / "cleaned_delivered_orders.parquet", index=False)
    launch_orders.to_parquet(processed_dir / "launch_delivered_orders.parquet", index=False)
    with (processed_dir / "audit_summary.json").open("w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, default=str)
    with (processed_dir / "novelty_model.json").open("w", encoding="utf-8") as f:
        json.dump(novelty, f, indent=2)

    return {
        "root": root,
        "answers": answers_df,
        "quality": quality_df,
        "audit": audit,
        "cm_summary": cm_summary,
        "city_gmv": city_gmv,
        "city_hour_margin": city_hour_df,
        "effects": effects,
        "weekly_effects": weekly_effects,
        "weekly_summary": weekly_summary,
        "novelty": novelty,
        "randomization": randomization,
        "repeat": repeat,
        "day_bonus": day_bonus,
        "forecast": forecast_df,
        "launch_orders": launch_orders,
        "users": user_outcomes,
    }
