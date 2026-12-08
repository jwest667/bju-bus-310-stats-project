"""Build the aggregate, privacy-conscious data payload for the static dashboard."""

import json
import sqlite3
import math
from pathlib import Path

import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "rideshare.db"
if not DB_PATH.exists():
    DB_PATH = ROOT / "rideshare.db"
OUTPUT_PATH = ROOT / "data" / "dashboard.json"


def report_filter(label: str, before: int, after: int) -> None:
    print(f"{label}: n = {after}; rows dropped = {before - after}")


def load_trips() -> pd.DataFrame:
    query = (ROOT / "queries" / "04_base_analytic_join.sql").read_text(
        encoding="utf-8"
    )
    audit_query = (ROOT / "queries" / "05_dashboard_join_audit.sql").read_text(
        encoding="utf-8"
    )
    database_uri = f"file:{DB_PATH.as_posix()}?mode=ro"
    with sqlite3.connect(database_uri, uri=True) as connection:
        audit = pd.read_sql_query(audit_query, connection)
        source_count = int(audit.iloc[0]["row_count"])
        for _, stage in audit.iterrows():
            row_count = int(stage["row_count"])
            unique_ids = int(stage["unique_trip_ids"])
            print(
                f"After {stage['stage']}: n = {row_count}; "
                f"rows dropped = {source_count - row_count}; "
                f"unique trip IDs = {unique_ids}"
            )
            if row_count != source_count or unique_ids != source_count:
                raise ValueError(f"{stage['stage']} join did not preserve all trips.")

        trips = pd.read_sql_query(query, connection)

    if source_count != 20_000:
        raise ValueError(f"Expected 20,000 source trips, found {source_count}.")
    print(f"Base joined dataset: n = {len(trips)}; rows dropped = {source_count - len(trips)}")
    unique_ids = trips["trip_id"].nunique()
    print(f"Join integrity: unique trip IDs = {unique_ids}; fan-out rows = {len(trips) - unique_ids}")
    if len(trips) != source_count or unique_ids != source_count:
        raise ValueError("The base join must preserve all 20,000 unique trip records.")
    return trips


def group_summary(group: pd.DataFrame) -> dict:
    return {
        "n": int(len(group)),
        "mean_fare": float(group["total_fare"].mean()),
        "sd_fare": float(group["total_fare"].std()),
        "mean_fare_per_km": float(group["fare_per_km"].mean()),
        "sd_fare_per_km": float(group["fare_per_km"].std()),
        "mean_distance_km": float(group["distance_km"].mean()),
        "mean_duration_min": float(group["duration_mins"].mean()),
        "mean_surge": float(group["surge_multiplier"].mean()),
    }


def build_payload() -> dict:
    trips = load_trips()
    trips["pu_airport"] = trips["pu_zone_type"].eq("airport")
    trips["is_cancelled"] = trips["status"].eq("cancelled")
    trips["fare_per_km"] = trips["total_fare"] / trips["distance_km"]
    trips["request_hour"] = pd.to_datetime(
        trips["requested_at"], errors="coerce"
    ).dt.hour

    total_before = len(trips)
    completed = trips.loc[trips["status"].eq("completed")].copy()
    report_filter("Completed-trip filter", total_before, len(completed))
    if len(completed) != 16_827:
        raise ValueError(f"Expected 16,827 completed trips, found {len(completed)}.")

    airport = completed.loc[completed["pu_airport"]]
    non_airport = completed.loc[~completed["pu_airport"]]
    print(
        f"Completed pickup segments: airport n = {len(airport)}; "
        f"non-airport n = {len(non_airport)}; rows dropped = 0"
    )
    all_airport = trips.loc[trips["pu_airport"]]
    all_non_airport = trips.loc[~trips["pu_airport"]]
    print(
        f"All-trip pickup segments: airport n = {len(all_airport)}; "
        f"non-airport n = {len(all_non_airport)}; rows dropped = 0"
    )

    fare_test = stats.ttest_ind(
        airport["total_fare"], non_airport["total_fare"], equal_var=False
    )
    unit_test = stats.ttest_ind(
        airport["fare_per_km"], non_airport["fare_per_km"], equal_var=False
    )
    contingency = pd.crosstab(trips["pu_airport"], trips["is_cancelled"])
    chi2, cancellation_p, degrees_freedom, _ = stats.chi2_contingency(
        contingency, correction=False
    )

    resolved_before = len(trips)
    resolved = trips.loc[~trips["status"].eq("in_progress")]
    report_filter("Resolved-trip filter", resolved_before, len(resolved))
    resolved_table = pd.crosstab(resolved["pu_airport"], resolved["is_cancelled"])
    resolved_chi2, resolved_p, _, _ = stats.chi2_contingency(
        resolved_table, correction=False
    )

    cancelled_before = len(trips)
    cancelled = trips.loc[trips["is_cancelled"]].copy()
    report_filter("Cancellation-initiator filter", cancelled_before, len(cancelled))
    initiators = {}
    for is_airport, label in ((True, "airport"), (False, "non_airport")):
        segment = cancelled.loc[cancelled["pu_airport"].eq(is_airport)]
        valid = segment["cancelled_by"].notna()
        report_filter(
            f"{label} initiator non-null filter", len(segment), int(valid.sum())
        )
        initiators[label] = {
            "n": int(valid.sum()),
            "driver_share": float(segment.loc[valid, "cancelled_by"].eq("driver").mean()),
            "rider_share": float(segment.loc[valid, "cancelled_by"].eq("rider").mean()),
        }

    hourly_before = len(completed)
    hourly_trips = completed.loc[completed["request_hour"].notna()].copy()
    report_filter("Valid request-hour filter", hourly_before, len(hourly_trips))
    hourly_groups = hourly_trips.groupby(
        ["request_hour", "pu_airport"], observed=True
    ).agg(mean_fare=("total_fare", "mean"), n=("trip_id", "count"))
    hourly = []
    for hour in range(24):
        row = {"hour": hour}
        for is_airport, label in ((True, "airport"), (False, "non_airport")):
            key = (hour, is_airport)
            values = hourly_groups.loc[key] if key in hourly_groups.index else None
            row[label] = {
                "mean_fare": float(values["mean_fare"]) if values is not None else None,
                "n": int(values["n"]) if values is not None else 0,
            }
        hourly.append(row)

    city_groups = completed.groupby(
        ["pu_city", "pu_airport"], observed=True
    ).agg(mean_fare_per_km=("fare_per_km", "mean"), n=("trip_id", "count"))
    cities = []
    for city in sorted(completed["pu_city"].dropna().unique()):
        row = {"city": str(city)}
        for is_airport, label in ((True, "airport"), (False, "non_airport")):
            values = city_groups.loc[(city, is_airport)]
            row[label] = {
                "mean_fare_per_km": float(values["mean_fare_per_km"]),
                "n": int(values["n"]),
            }
        cities.append(row)

    resolved_rates = {}
    for is_airport, label in ((True, "airport"), (False, "non_airport")):
        segment = resolved.loc[resolved["pu_airport"].eq(is_airport)]
        resolved_rates[label] = {
            "n": int(len(segment)),
            "cancelled_n": int(segment["is_cancelled"].sum()),
            "rate": float(segment["is_cancelled"].mean()),
        }

    model_rows = pd.read_csv(ROOT / "data" / "model_results.csv").fillna("")
    models = {
        row["model"]: {
            key: (float(row[key]) if row[key] != "" else None)
            for key in ("training_r_squared", "test_r_squared", "test_rmse", "roc_auc")
        }
        for _, row in model_rows.iterrows()
    }

    fare_airport = group_summary(airport)
    fare_non_airport = group_summary(non_airport)
    cancellation_airport = {
        "n": int(len(all_airport)),
        "cancelled_n": int(all_airport["is_cancelled"].sum()),
        "rate": float(all_airport["is_cancelled"].mean()),
    }
    cancellation_non_airport = {
        "n": int(len(all_non_airport)),
        "cancelled_n": int(all_non_airport["is_cancelled"].sum()),
        "rate": float(all_non_airport["is_cancelled"].mean()),
    }
    baseline_sd = float(completed["total_fare"].std())
    return {
        "baseline": {
            "all_trips": int(len(trips)),
            "completed_trips": int(len(completed)),
            "mean_fare": float(completed["total_fare"].mean()),
            "sd_fare": baseline_sd,
        },
        "fare": {
            "airport": fare_airport,
            "non_airport": fare_non_airport,
            "difference": fare_airport["mean_fare"] - fare_non_airport["mean_fare"],
            "t_statistic": float(fare_test.statistic),
            "p_value": float(fare_test.pvalue),
        },
        "unit_revenue": {
            "airport": {
                "n": len(airport),
                "mean": float(airport["fare_per_km"].mean()),
                "sd": float(airport["fare_per_km"].std()),
            },
            "non_airport": {
                "n": len(non_airport),
                "mean": float(non_airport["fare_per_km"].mean()),
                "sd": float(non_airport["fare_per_km"].std()),
            },
            "difference": float(
                airport["fare_per_km"].mean() - non_airport["fare_per_km"].mean()
            ),
            "t_statistic": float(unit_test.statistic),
            "p_value": float(unit_test.pvalue),
        },
        "cancellation": {
            "airport": cancellation_airport,
            "non_airport": cancellation_non_airport,
            "chi_squared": float(chi2),
            "degrees_freedom": int(degrees_freedom),
            "p_value": float(cancellation_p),
            "resolved": {
                "n": int(len(resolved)),
                "chi_squared": float(resolved_chi2),
                "p_value": float(resolved_p),
                **resolved_rates,
            },
            "initiators": initiators,
        },
        "cities": cities,
        "hourly": hourly,
        "models": models,
        "model_inference": {
            "fare_numeric_hour_r_squared": 0.209,
            "fare_categorical_hour_r_squared": 0.345,
            "fare_numeric_hour_test_r_squared": 0.224,
            "fare_categorical_hour_test_r_squared": 0.350,
            "fare_numeric_hour_test_rmse": 22.28,
            "fare_categorical_hour_test_rmse": 20.39,
            "cancellation_airport_odds_ratio": 0.95,
            "cancellation_airport_p_value": 0.391,
            "cancellation_numeric_hour_llr_p_value": 0.504,
            "cancellation_categorical_hour_llr_p_value": 0.133,
            "fare_coefficients": [
                {"feature": "Intercept", "estimate": 33.16, "t_statistic": None},
                {"feature": "Pickup: airport", "estimate": 17.35, "t_statistic": 33.44},
                {"feature": "Pickup: commercial", "estimate": -6.92, "t_statistic": -16.05},
                {"feature": "Pickup: transit hub", "estimate": -10.02, "t_statistic": -15.39},
                {"feature": "Dropoff: airport", "estimate": 17.29, "t_statistic": 33.44},
                {"feature": "Dropoff: commercial", "estimate": -6.27, "t_statistic": -14.48},
                {"feature": "Dropoff: transit hub", "estimate": -10.68, "t_statistic": -16.71},
                {"feature": "Request hour", "estimate": 0.25, "t_statistic": 9.58},
            ],
        },
        "methodology": {
            "primary_segment": "Completed trips, status = completed",
            "airport_definition": "Pickup zone type = airport",
            "fare_per_km": "Total fare divided by distance in kilometers",
            "cancellation_segment": "All trips; in-progress trips counted as not cancelled",
            "predictor_features": [
                "Pickup zone type",
                "Dropoff zone type",
                "Request hour",
            ],
            "anti_leakage_note": (
                "Fare and cancellation models use booking-time features only; "
                "distance, duration, and surge are excluded."
            ),
            "fare_split": "80/20 train-test split, random_state=42",
            "cancellation_split": "80/20 stratified train-test split, random_state=42",
        },
    }


def main() -> None:
    payload = build_payload()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    baseline = payload["baseline"]
    if not math.isclose(baseline["mean_fare"], 35.93, abs_tol=0.01):
        raise ValueError("Completed-trip mean fare does not match the baseline.")
    if not math.isclose(baseline["sd_fare"], 26.44, abs_tol=0.01):
        raise ValueError("Completed-trip fare SD does not match the baseline.")
    if baseline["completed_trips"] != 16_827:
        raise ValueError("Completed-trip count does not match the baseline.")
    print(f"Dashboard data written to {OUTPUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
