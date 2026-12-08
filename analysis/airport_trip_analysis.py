"""BUS 310 airport trip economics analysis pipeline."""

from pathlib import Path
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "rideshare.db"
if not DB_PATH.exists():
    DB_PATH = ROOT / "rideshare.db"
DATA_DIR = ROOT / "data"
FIGURE_DIR = ROOT / "outputs" / "figures"
DATA_DIR.mkdir(parents=True, exist_ok=True)
FIGURE_DIR.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")


def load_and_build_features() -> pd.DataFrame:
    query = (ROOT / "queries" / "04_base_analytic_join.sql").read_text(encoding="utf-8")
    with sqlite3.connect(DB_PATH) as con:
        df = pd.read_sql_query(query, con)

    print(f"After base join: n = {len(df)}; rows dropped = 0")
    print(f"Unique trip_ids = {df['trip_id'].nunique()}; join fan-out rows = {len(df) - df['trip_id'].nunique()}")

    df["pu_airport"] = (df["pu_zone_type"] == "airport").astype(int)
    df["any_airport"] = (
        (df["pu_zone_type"] == "airport") | (df["do_zone_type"] == "airport")
    ).astype(int)
    df["is_cancelled"] = (df["status"] == "cancelled").astype(int)
    df["requested_at"] = pd.to_datetime(df["requested_at"], errors="coerce")
    df["request_hour"] = df["requested_at"].dt.hour
    df["fare_per_km"] = df["total_fare"] / df["distance_km"]
    return df


def completed_fare_analysis(df: pd.DataFrame) -> dict:
    before = len(df)
    completed = df.loc[df["status"] == "completed"].copy()
    print(f"After status filter to completed: n = {len(completed)}; rows dropped = {before - len(completed)}")

    airport = completed.loc[completed["pu_airport"] == 1]
    non_airport = completed.loc[completed["pu_airport"] == 0]
    fare_t = stats.ttest_ind(
        airport["total_fare"], non_airport["total_fare"], equal_var=False
    )
    unit_t = stats.ttest_ind(
        airport["fare_per_km"], non_airport["fare_per_km"], equal_var=False
    )

    result = {
        "baseline_completed_count": len(completed),
        "baseline_mean_fare": completed["total_fare"].mean(),
        "baseline_sd_fare": completed["total_fare"].std(),
        "airport_completed_count": len(airport),
        "airport_mean_fare": airport["total_fare"].mean(),
        "airport_fare_sd": airport["total_fare"].std(),
        "nonairport_completed_count": len(non_airport),
        "nonairport_mean_fare": non_airport["total_fare"].mean(),
        "nonairport_fare_sd": non_airport["total_fare"].std(),
        "gross_fare_difference": airport["total_fare"].mean() - non_airport["total_fare"].mean(),
        "gross_fare_t": fare_t.statistic,
        "gross_fare_p": fare_t.pvalue,
        "airport_fare_per_km": airport["fare_per_km"].mean(),
        "airport_fare_per_km_sd": airport["fare_per_km"].std(),
        "nonairport_fare_per_km": non_airport["fare_per_km"].mean(),
        "nonairport_fare_per_km_sd": non_airport["fare_per_km"].std(),
        "fare_per_km_difference": airport["fare_per_km"].mean() - non_airport["fare_per_km"].mean(),
        "fare_per_km_t": unit_t.statistic,
        "fare_per_km_p": unit_t.pvalue,
    }
    pd.DataFrame([
        {"metric": "airport_mean_fare", "value": result["airport_mean_fare"]},
        {"metric": "airport_fare_per_km", "value": result["airport_fare_per_km"]},
        {
            "metric": "airport_cancellation_rate_pct",
            "value": df.loc[df["pu_airport"] == 1, "is_cancelled"].mean() * 100,
        },
    ]).to_csv(DATA_DIR / "verification_metrics.csv", index=False)
    return result


def cancellation_analysis(df: pd.DataFrame) -> dict:
    before = len(df)
    airport = df.loc[df["pu_airport"] == 1]
    non_airport = df.loc[df["pu_airport"] == 0]
    table = pd.crosstab(df["pu_airport"], df["is_cancelled"])
    chi2, p, dof, expected = stats.chi2_contingency(table, correction=False)

    resolved_before = len(df)
    resolved = df.loc[df["status"] != "in_progress"].copy()
    print(
        f"After excluding in_progress for resolved sensitivity: n = {len(resolved)}; "
        f"rows dropped = {resolved_before - len(resolved)}"
    )
    resolved_table = pd.crosstab(resolved["pu_airport"], resolved["is_cancelled"])
    resolved_chi2, resolved_p, resolved_dof, _ = stats.chi2_contingency(
        resolved_table, correction=False
    )

    airport_cancelled = airport.loc[airport["status"] == "cancelled"]
    non_cancelled = non_airport.loc[non_airport["status"] == "cancelled"]
    return {
        "all_count": before,
        "airport_count": len(airport),
        "airport_cancelled_count": int(airport["is_cancelled"].sum()),
        "airport_cancellation_rate": airport["is_cancelled"].mean(),
        "nonairport_count": len(non_airport),
        "nonairport_cancelled_count": int(non_airport["is_cancelled"].sum()),
        "nonairport_cancellation_rate": non_airport["is_cancelled"].mean(),
        "chi2": chi2,
        "dof": dof,
        "p": p,
        "resolved_count": len(resolved),
        "resolved_chi2": resolved_chi2,
        "resolved_p": resolved_p,
        "airport_driver_share": (
            airport_cancelled["cancelled_by"].eq("driver").mean()
            if len(airport_cancelled) else np.nan
        ),
    }


def regressions(df: pd.DataFrame) -> dict:
    before = len(df)
    completed = df.loc[
        (df["status"] == "completed")
        & df["pu_zone_type"].notna()
        & df["do_zone_type"].notna()
        & df["request_hour"].notna()
    ].copy()
    print(f"After completed/zone/hour filter for fare regressions: n = {len(completed)}; rows dropped = {before - len(completed)}")

    model_4a = smf.ols(
        "total_fare ~ C(pu_zone_type, Treatment(reference='residential')) "
        "+ C(do_zone_type, Treatment(reference='residential')) + request_hour",
        data=completed,
    ).fit()
    model_4b = smf.ols(
        "total_fare ~ C(pu_zone_type, Treatment(reference='residential')) "
        "+ C(do_zone_type, Treatment(reference='residential')) + C(request_hour)",
        data=completed,
    ).fit()

    feature_cols = ["pu_zone_type", "do_zone_type", "request_hour"]
    train, test = train_test_split(completed, test_size=0.20, random_state=42)

    numeric_pipeline = Pipeline([
        ("prep", ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore", drop="first"), ["pu_zone_type", "do_zone_type"]),
        ], remainder="passthrough")),
    ])
    numeric_pipeline.fit(train[feature_cols], train["total_fare"])

    train_numeric = sm.add_constant(pd.get_dummies(
        train[feature_cols], columns=["pu_zone_type", "do_zone_type"], drop_first=True
    ), has_constant="add")
    test_numeric = sm.add_constant(pd.get_dummies(
        test[feature_cols], columns=["pu_zone_type", "do_zone_type"], drop_first=True
    ), has_constant="add")
    test_numeric = test_numeric.reindex(columns=train_numeric.columns, fill_value=0)
    train_numeric = train_numeric.astype(float)
    test_numeric = test_numeric.astype(float)
    numeric_fit = sm.OLS(train["total_fare"], train_numeric).fit()
    numeric_pred = numeric_fit.predict(test_numeric)

    train_cat = sm.add_constant(pd.get_dummies(
        train[feature_cols], columns=["pu_zone_type", "do_zone_type", "request_hour"], drop_first=True
    ), has_constant="add")
    test_cat = sm.add_constant(pd.get_dummies(
        test[feature_cols], columns=["pu_zone_type", "do_zone_type", "request_hour"], drop_first=True
    ), has_constant="add")
    test_cat = test_cat.reindex(columns=train_cat.columns, fill_value=0)
    train_cat = train_cat.astype(float)
    test_cat = test_cat.astype(float)
    cat_fit = sm.OLS(train["total_fare"], train_cat).fit()
    cat_pred = cat_fit.predict(test_cat)

    cancellation = df.loc[
        df["pu_zone_type"].notna()
        & df["do_zone_type"].notna()
        & df["request_hour"].notna()
    ].copy()
    print(
        f"After zone/hour filter for all-trip cancellation regressions: n = {len(cancellation)}; "
        f"rows dropped = {len(df) - len(cancellation)}"
    )
    cancel_train, cancel_test = train_test_split(
        cancellation,
        test_size=0.20,
        random_state=42,
        stratify=cancellation["is_cancelled"],
    )
    cancel_columns = ["pu_zone_type", "do_zone_type", "request_hour"]
    cancel_preprocessor = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", drop="first"), ["pu_zone_type", "do_zone_type"]),
    ], remainder="passthrough")
    model_5a = Pipeline([
        ("prep", cancel_preprocessor),
        ("logit", LogisticRegression(max_iter=1000)),
    ])
    model_5a.fit(cancel_train[cancel_columns], cancel_train["is_cancelled"])
    cancel_prob = model_5a.predict_proba(cancel_test[cancel_columns])[:, 1]

    cancel_cat_preprocessor = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", drop="first"),
         ["pu_zone_type", "do_zone_type", "request_hour"]),
    ])
    model_5b = Pipeline([
        ("prep", cancel_cat_preprocessor),
        ("logit", LogisticRegression(max_iter=1000)),
    ])
    model_5b.fit(cancel_train[cancel_columns], cancel_train["is_cancelled"])
    cancel_cat_prob = model_5b.predict_proba(cancel_test[cancel_columns])[:, 1]

    pd.DataFrame([{
        "model": "4A numeric hour",
        "training_r_squared": model_4a.rsquared,
        "test_r_squared": r2_score(test["total_fare"], numeric_pred),
        "test_rmse": root_mean_squared_error(test["total_fare"], numeric_pred),
    }, {
        "model": "4B categorical hour",
        "training_r_squared": model_4b.rsquared,
        "test_r_squared": r2_score(test["total_fare"], cat_pred),
        "test_rmse": root_mean_squared_error(test["total_fare"], cat_pred),
    }, {
        "model": "5A cancellation numeric hour",
        "roc_auc": roc_auc_score(cancel_test["is_cancelled"], cancel_prob),
    }, {
        "model": "5B cancellation categorical hour",
        "roc_auc": roc_auc_score(cancel_test["is_cancelled"], cancel_cat_prob),
    }]).to_csv(DATA_DIR / "model_results.csv", index=False)

    return {
        "4a": model_4a,
        "4b": model_4b,
        "5a_auc": roc_auc_score(cancel_test["is_cancelled"], cancel_prob),
        "5b_auc": roc_auc_score(cancel_test["is_cancelled"], cancel_cat_prob),
    }


def create_figures(df: pd.DataFrame) -> None:
    completed = df.loc[df["status"] == "completed"].copy()

    city = (completed.groupby(["pu_city", "pu_airport"], as_index=False)
             .agg(fare_per_km=("fare_per_km", "mean")))
    city["pickup"] = np.where(city["pu_airport"] == 1, "Airport", "Non-airport")
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.barplot(data=city, x="pu_city", y="fare_per_km", hue="pickup", ax=ax)
    ax.set(title="Fare per km by city and airport pickup", xlabel="City", ylabel="Fare per km (USD)")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "city_breakdown.png", dpi=200)
    plt.close(fig)

    hourly = (completed.groupby(["request_hour", "pu_airport"], as_index=False)
              .agg(mean_fare=("total_fare", "mean"),
                   trip_count=("trip_id", "count")))
    hourly["pickup"] = np.where(hourly["pu_airport"] == 1, "Airport", "Non-airport")
    fig, ax = plt.subplots(figsize=(10, 5))
    sns.lineplot(data=hourly, x="request_hour", y="mean_fare", hue="pickup", marker="o", ax=ax)
    ax.set(title="Mean total fare by pickup hour", xlabel="Request hour", ylabel="Mean fare (USD)")
    ax.set_xticks(range(0, 24))
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "hourly_fare_curve.png", dpi=200)
    plt.close(fig)

    summary = (completed.groupby("pu_airport")
               .agg(mean_fare=("total_fare", "mean"),
                    mean_fare_per_km=("fare_per_km", "mean"))
               .reset_index())
    cancellation = df.groupby("pu_airport").agg(
        cancellation_rate=("is_cancelled", "mean")
    ).reset_index()
    cancellation["cancellation_rate"] *= 100

    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    summary["pickup"] = np.where(summary["pu_airport"] == 1, "Airport", "Non-airport")
    sns.barplot(data=summary, x="pickup", y="mean_fare", ax=axes[0])
    axes[0].set(title="Mean total fare", xlabel="", ylabel="USD")
    sns.barplot(data=summary, x="pickup", y="mean_fare_per_km", ax=axes[1])
    axes[1].set(title="Fare per km", xlabel="", ylabel="USD/km")
    cancellation["pickup"] = np.where(cancellation["pu_airport"] == 1, "Airport", "Non-airport")
    sns.barplot(data=cancellation, x="pickup", y="cancellation_rate", ax=axes[2])
    axes[2].set(title="Cancellation rate", xlabel="", ylabel="Percent")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "airport_trip_economics_panel_charts.png", dpi=200)
    plt.close(fig)


def main() -> None:
    df = load_and_build_features()
    fare = completed_fare_analysis(df)
    cancellation = cancellation_analysis(df)
    regression_results = regressions(df)
    create_figures(df)

    print(
        f"Baseline: n={fare['baseline_completed_count']}, "
        f"mean=${fare['baseline_mean_fare']:.2f}, SD=${fare['baseline_sd_fare']:.2f}"
    )
    print(
        f"Branch 1: airport mean=${fare['airport_mean_fare']:.4f}, "
        f"t={fare['gross_fare_t']:.2f}, p={fare['gross_fare_p']:.3e}"
    )
    print(
        f"Branch 2: airport fare/km=${fare['airport_fare_per_km']:.4f}, "
        f"t={fare['fare_per_km_t']:.2f}, p={fare['fare_per_km_p']:.3e}"
    )
    print(
        f"Branch 3: airport cancellation={cancellation['airport_cancellation_rate']:.6%}, "
        f"chi2={cancellation['chi2']:.4f}, p={cancellation['p']:.4f}"
    )
    print(
        f"Branch 4 4A R2={regression_results['4a'].rsquared:.3f}; "
        f"4B R2={regression_results['4b'].rsquared:.3f}"
    )
    print(
        f"Branch 5 test AUC={regression_results['5a_auc']:.3f}; "
        f"categorical-hour AUC={regression_results['5b_auc']:.3f}"
    )


if __name__ == "__main__":
    main()
