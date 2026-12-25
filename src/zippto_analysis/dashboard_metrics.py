"""Small, testable aggregation helpers used by the Streamlit dashboard."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def kpis(facts: pd.DataFrame) -> dict[str, Any]:
    """Aggregate KPI values from the rows currently selected in the dashboard."""
    count = int(len(facts))
    gmv = float(facts["gmv"].sum()) if count else 0.0
    cm = float(facts["contribution_margin"].sum()) if count else 0.0
    on_time = float(facts["on_time"].mean()) if count else math.nan
    return {
        "orders": count,
        "gmv": gmv,
        "aov": gmv / count if count else math.nan,
        "margin_per_order": cm / count if count else math.nan,
        "on_time_rate": on_time,
    }
