"""Reusable cleaning and contribution-margin functions for the Zippto analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd

CITY_ALIASES = {
    "blr": "Bengaluru",
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyd": "Hyderabad",
    "hyderabad": "Hyderabad",
}
IST = "Asia/Kolkata"


def canonicalize_city(values: pd.Series) -> pd.Series:
    """Trim/case-fold known city variants and return canonical display names."""
    cleaned = values.astype("string").str.strip().str.casefold()
    mapped = cleaned.map(CITY_ALIASES)
    return mapped.fillna(values.astype("string").str.strip())


def normalize_timestamps_ist(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Interpret Z-suffixed timestamps as UTC and naive timestamps as IST."""
    text = values.astype("string").str.strip()
    is_utc = text.str.endswith("Z", na=False)
    normalized = pd.Series(pd.NaT, index=values.index, dtype=f"datetime64[ns, {IST}]")
    utc_values = pd.to_datetime(text.loc[is_utc], format="mixed", utc=True, errors="coerce")
    normalized.loc[is_utc] = utc_values.dt.tz_convert(IST)
    local_values = pd.to_datetime(text.loc[~is_utc], format="mixed", errors="coerce")
    normalized.loc[~is_utc] = local_values.dt.tz_localize(IST, ambiguous="NaT", nonexistent="shift_forward")
    return normalized, is_utc


def clean_source_rows(rows: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normalize source rows, remove duplicate order IDs and test rows.

    For duplicated order IDs, the app copy is preferred over the legacy mirror;
    exact duplicates and cross-source mirror rows are both deduplicated.
    """
    df = rows.copy().reset_index(drop=True)
    df["_raw_row_number"] = range(1, len(df) + 1)
    raw_rows = len(df)
    exact_duplicate_rows = int(df.drop(columns=["_raw_row_number"]).duplicated().sum())

    df["_city_original"] = df["city"].astype("string")
    df["city"] = canonicalize_city(df["city"])
    city_rows_standardized = int(df["city"].ne(df["_city_original"].str.strip()).sum())

    df["created_at_ist"], utc_mask = normalize_timestamps_ist(df["created_at"])
    utc_timestamp_rows = int(utc_mask.sum())
    invalid_timestamp_rows = int(df["created_at_ist"].isna().sum())

    df["_source_priority"] = df.get("source_system", pd.Series("", index=df.index)).ne("app").astype(int)
    df = df.sort_values(["_source_priority", "_raw_row_number"], kind="stable")
    duplicate_order_rows_removed = int(df["order_id"].duplicated(keep="first").sum())
    duplicate_order_id_groups = int(df.loc[df["order_id"].duplicated(keep=False), "order_id"].nunique())
    df = df.drop_duplicates("order_id", keep="first").sort_values("_raw_row_number", kind="stable")
    rows_after_dedup = len(df)

    test_mask = df["is_test"].astype("string").str.strip().str.casefold().isin(["true", "1", "yes"])
    test_rows_removed = int(test_mask.sum())
    df = df.loc[~test_mask].copy()
    rows_after_test = len(df)
    df["created_at_ist"] = pd.to_datetime(df["created_at_ist"], errors="coerce")
    df["order_date"] = df["created_at_ist"].dt.date
    df["hour"] = df["created_at_ist"].dt.hour.astype("Int64")
    df["night"] = df["hour"].between(0, 3).fillna(False)
    df["hour_band"] = df["hour"].map(lambda h: "night" if pd.notna(h) and 0 <= h <= 3 else "day")
    df["_source_priority"] = df["_source_priority"].astype("int8")

    audit = {
        "raw_rows": raw_rows,
        "exact_duplicate_rows": exact_duplicate_rows,
        "duplicate_order_id_groups": duplicate_order_id_groups,
        "duplicate_order_rows_removed": duplicate_order_rows_removed,
        "rows_after_dedup": rows_after_dedup,
        "city_rows_standardized": city_rows_standardized,
        "utc_timestamp_rows": utc_timestamp_rows,
        "invalid_timestamp_rows": invalid_timestamp_rows,
        "test_rows_removed_after_dedup": test_rows_removed,
        "rows_after_test_removal": rows_after_test,
        "delivered_rows_after_cleaning": int(df["status"].eq("DELIVERED").sum()),
        "refund_rows_after_cleaning": int(df["status"].eq("REFUNDED").sum()),
        "cancelled_rows_after_cleaning": int(df["status"].eq("CANCELLED").sum()),
        "unknown_status_rows": int((~df["status"].isin(["DELIVERED", "REFUNDED", "CANCELLED"])).sum()),
    }
    return df.drop(columns=["_source_priority"]), audit


def clean_orders(rows: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return cleaned, delivered order rows and a row-count audit."""
    cleaned, audit = clean_source_rows(rows)
    delivered = cleaned.loc[cleaned["status"].eq("DELIVERED")].copy().reset_index(drop=True)
    return delivered, audit


def build_store_nights(
    stores: pd.DataFrame,
    launch_date: str | pd.Timestamp,
    end_date: str | pd.Timestamp,
    nightly_cost: float,
) -> pd.DataFrame:
    """Build all night-enabled store-date obligations, including zero-order nights."""
    start = pd.Timestamp(launch_date).date()
    end = pd.Timestamp(end_date).date()
    dates = pd.date_range(start, end, freq="D").date
    enabled = stores.loc[stores["night_enabled"].astype("string").str.casefold().isin(["true", "1", "yes"])]
    nights = enabled[["store_id", "city"]].merge(pd.DataFrame({"night_date": dates}), how="cross")
    nights["fixed_cost"] = float(nightly_cost)
    return nights


def allocate_night_store_costs(orders: pd.DataFrame, store_nights: pd.DataFrame) -> pd.DataFrame:
    """Allocate every fixed night cost, including no-order store nights.

    Active store-night cost is divided among that store-night's delivered orders.
    Costs from zero-order store nights are spread across the city's night orders
    for the analysis window, preserving the full fixed-cost total.
    """
    out = orders.copy()
    out["night_store_cost_allocated"] = 0.0
    night_mask = out["night"].astype(bool)
    if night_mask.any() and not store_nights.empty:
        night_orders = out.loc[night_mask].copy()
        counts = night_orders.groupby(["store_id", "order_date"], dropna=False).size().rename("orders_in_store_night")
        obligations = store_nights.merge(
            counts, left_on=["store_id", "night_date"], right_index=True, how="left"
        )
        obligations["orders_in_store_night"] = obligations["orders_in_store_night"].fillna(0).astype(int)
        active = obligations.loc[obligations["orders_in_store_night"].gt(0)].copy()
        active["active_cost_per_order"] = active["fixed_cost"] / active["orders_in_store_night"]
        active_rates = active.set_index(["store_id", "night_date"])["active_cost_per_order"]
        keys = pd.MultiIndex.from_arrays(
            [night_orders["store_id"], night_orders["order_date"]], names=["store_id", "night_date"]
        )
        active_allocation = pd.Series(keys.map(active_rates), index=night_orders.index).fillna(0.0)

        zero_cost_by_city = obligations.loc[obligations["orders_in_store_night"].eq(0)].groupby("city")["fixed_cost"].sum()
        city_order_count = night_orders.groupby("city").size()
        idle_cost_per_order = zero_cost_by_city.div(city_order_count).fillna(0.0)
        idle_allocation = night_orders["city"].map(idle_cost_per_order).fillna(0.0)
        out.loc[night_mask, "night_store_cost_allocated"] = active_allocation + idle_allocation

    out["contribution_margin"] = (
        out["net_revenue"] - out["rider_cost"] - out["packaging_cost"] - out["night_store_cost_allocated"]
    )
    return out


def contribution_margin_summary(orders: pd.DataFrame, store_nights: pd.DataFrame) -> pd.DataFrame:
    """Summarize total and per-order CM for day/night, including idle store nights."""
    rows: list[dict[str, Any]] = []
    for band in ("night", "day"):
        subset = orders.loc[orders["night"].astype(bool).eq(band == "night")]
        count = int(len(subset))
        variable_margin = float((subset["net_revenue"] - subset["rider_cost"] - subset["packaging_cost"]).sum())
        fixed_cost = float(store_nights["fixed_cost"].sum()) if band == "night" else 0.0
        total_cm = variable_margin - fixed_cost
        rows.append(
            {
                "hour_band": band,
                "orders": count,
                "variable_contribution": variable_margin,
                "night_store_cost": fixed_cost,
                "total_contribution_margin": total_cm,
                "contribution_margin_per_order": total_cm / count if count else None,
            }
        )
    return pd.DataFrame(rows)
