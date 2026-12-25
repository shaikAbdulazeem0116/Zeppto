import pandas as pd

from scripts.run_sql_answers import statements
from zippto_analysis.analysis import mean_effect, proportion_effect, raw_quality_summary, relative_lift_pct, format_inr
from zippto_analysis.dashboard_metrics import kpis
from zippto_analysis.pipeline import (
    allocate_night_store_costs,
    canonicalize_city,
    clean_orders,
    contribution_margin_summary,
    normalize_timestamps_ist,
)


def test_mixed_utc_and_naive_timestamps_resolve_to_same_ist_instant():
    values = pd.Series(["2026-08-03T01:39:24Z", "2026-08-03 07:09:24"])

    normalized, is_utc = normalize_timestamps_ist(values)

    assert normalized.iloc[0] == normalized.iloc[1]
    assert str(normalized.iloc[0].tz) == "Asia/Kolkata"
    assert is_utc.tolist() == [True, False]


def test_city_spellings_are_canonicalized():
    values = pd.Series(["BLR", "bangalore", "Bombay", "gurgaon", "Hyd", "mumbai "])

    assert canonicalize_city(values).tolist() == [
        "Bengaluru", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "Mumbai"
    ]


def test_duplicate_ids_keep_app_copy_after_normalized_copy_is_recognized():
    rows = pd.DataFrame(
        {
            "order_id": ["O1", "O1"],
            "created_at": ["2026-08-03T01:39:24Z", "2026-08-03 07:09:24"],
            "source_system": ["legacy_pos", "app"],
            "status": ["DELIVERED", "DELIVERED"],
            "is_test": [False, False],
            "city": ["mumbai", "Mumbai"],
            "gmv": [100.0, 100.0],
        }
    )

    cleaned, audit = clean_orders(rows)

    assert len(cleaned) == 1
    assert cleaned.iloc[0]["source_system"] == "app"
    assert audit["duplicate_order_rows_removed"] == 1
    assert cleaned.iloc[0]["city"] == "Mumbai"


def test_zero_order_store_nights_remain_in_fixed_cost_margin():
    orders = pd.DataFrame(
        {
            "order_id": ["O1"],
            "city": ["Mumbai"],
            "store_id": ["S1"],
            "night": [True],
            "net_revenue": [100.0],
            "rider_cost": [58.0],
            "packaging_cost": [7.0],
            "order_date": [pd.Timestamp("2026-09-28").date()],
        }
    )
    store_nights = pd.DataFrame(
        {"city": ["Mumbai", "Mumbai"], "store_id": ["S1", "S2"], "night_date": [pd.Timestamp("2026-09-28").date(), pd.Timestamp("2026-09-28").date()], "fixed_cost": [2300.0, 2300.0]}
    )

    allocated = allocate_night_store_costs(orders, store_nights)
    summary = contribution_margin_summary(orders, store_nights)

    assert allocated["night_store_cost_allocated"].sum() == 4600.0
    assert allocated["contribution_margin"].iloc[0] == -4565.0
    assert summary.loc[summary["hour_band"].eq("night"), "orders"].iloc[0] == 1
    assert summary.loc[summary["hour_band"].eq("night"), "total_contribution_margin"].iloc[0] == -4565.0


def test_utc_timestamp_near_midnight_is_classified_in_ist_night_window():
    rows = pd.DataFrame(
        {
            "order_id": ["O1"], "customer_id": ["C1"], "store_id": ["S1"], "rider_id": ["R1"],
            "city": ["Mumbai"], "created_at": ["2026-09-27T18:30:00Z"], "source_system": ["legacy_pos"],
            "status": ["DELIVERED"], "gmv": [100.0], "discount": [0.0], "delivery_fee": [15.0],
            "promo_code": [""], "promised_minutes": [10], "delivered_minutes": [8], "is_test": [False],
        }
    )

    cleaned, _ = clean_orders(rows)

    assert cleaned.iloc[0]["created_at_ist"].hour == 0
    assert cleaned.iloc[0]["created_at_ist"].date().isoformat() == "2026-09-28"
    assert bool(cleaned.iloc[0]["night"])


def test_mean_effect_reports_treatment_minus_control_and_interval():
    result = mean_effect([1, 2, 3], [0, 1, 1])

    assert abs(result["difference"] - 4 / 3) < 1e-12
    assert result["ci_lower"] < result["difference"] < result["ci_upper"]
    assert 0 <= result["p_value"] <= 1


def test_proportion_effect_uses_newcombe_interval_for_difference():
    result = proportion_effect(60, 100, 50, 100)

    assert abs(result["difference"] - 0.1) < 1e-12
    assert result["ci_lower"] < result["difference"] < result["ci_upper"]
    assert 0 <= result["p_value"] <= 1


def test_raw_quality_summary_carries_preclean_counts_into_run_audit():
    raw = pd.DataFrame({"is_test": ["True", "False", "false"], "city": ["mumbai", "Mumbai", "BLR"]})

    summary = raw_quality_summary(raw)

    assert summary["raw_test_rows"] == 1
    assert summary["raw_city_categories"] == 3


def test_dashboard_kpis_aggregate_filtered_order_facts():
    facts = pd.DataFrame(
        {"gmv": [100.0, 200.0], "contribution_margin": [-10.0, 40.0], "on_time": [True, False]}
    )

    result = kpis(facts)

    assert result["orders"] == 2
    assert result["gmv"] == 300.0
    assert result["aov"] == 150.0
    assert result["margin_per_order"] == 15.0
    assert result["on_time_rate"] == 0.5


def test_relative_lift_is_not_reported_for_negative_baseline():
    assert pd.isna(relative_lift_pct(-19.0, -6.0))
    assert abs(relative_lift_pct(0.1, 0.65) - (0.1 / 0.65 * 100)) < 1e-12


def test_sql_parser_does_not_split_semicolons_inside_comment_lines(tmp_path):
    sql_file = tmp_path / "answers.sql"
    sql_file.write_text("-- note; still a comment\nSELECT 1;\n", encoding="utf-8")

    assert statements(sql_file) == ["SELECT 1"]


def test_negative_currency_uses_minus_before_currency_symbol():
    assert format_inr(-22.78) == "−₹22.78"
    assert format_inr(97.17) == "₹97.17"
