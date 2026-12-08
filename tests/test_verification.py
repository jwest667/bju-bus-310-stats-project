"""Verification tests for the three independent core metrics."""

import sqlite3
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "rideshare.db"
if not DB_PATH.exists():
    DB_PATH = ROOT / "rideshare.db"


def sql_three_metrics():
    query = (ROOT / "queries" / "03_three_core_metrics.sql").read_text(encoding="utf-8")
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(query, con).iloc[0]


def test_three_core_metrics():
    sql = sql_three_metrics()

    with sqlite3.connect(DB_PATH) as con:
        df = pd.read_sql_query(
            (ROOT / "queries" / "04_base_analytic_join.sql").read_text(encoding="utf-8"),
            con,
        )

    df["pu_airport"] = (df["pu_zone_type"] == "airport").astype(int)
    df["fare_per_km"] = df["total_fare"] / df["distance_km"]
    completed = df.loc[df["status"] == "completed"]
    airport_completed = completed.loc[completed["pu_airport"] == 1]

    python_mean_fare = airport_completed["total_fare"].mean()
    python_fare_per_km = airport_completed["fare_per_km"].mean()
    python_cancel_rate = 100 * df.loc[df["pu_airport"] == 1, "status"].eq("cancelled").mean()

    assert abs(sql["airport_mean_fare"] - python_mean_fare) <= 1e-5
    assert abs(sql["airport_fare_per_km"] - python_fare_per_km) <= 1e-5
    assert abs(sql["airport_cancellation_rate_pct"] - python_cancel_rate) <= 1e-5
    assert abs(python_mean_fare - 51.6174) <= 1e-4
    assert abs(python_fare_per_km - 1.9751) <= 1e-4
    assert abs(python_cancel_rate - 14.3416) <= 1e-4

    metrics_path = ROOT / "data" / "verification_metrics.csv"
    metrics = pd.read_csv(metrics_path).set_index("metric")["value"]
    assert abs(metrics["airport_mean_fare"] - python_mean_fare) <= 1e-5
    assert abs(metrics["airport_fare_per_km"] - python_fare_per_km) <= 1e-5
    assert abs(metrics["airport_cancellation_rate_pct"] - python_cancel_rate) <= 1e-5
