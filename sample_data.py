"""
Synthetic fleet telemetry data generator for Scania transport data pipeline POC.
Simulates an ELT pipeline: raw API extract → staging layer → analytics-ready DW layer.
"""
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

# ─── Constants ────────────────────────────────────────────────────────────────
VEHICLE_MODELS = ["Scania R450", "Scania S500", "Scania G410", "Scania P320", "Scania L250"]
FUEL_TYPES = ["Diesel", "HVO", "Gas"]
ROUTES = ["London–Manchester", "Birmingham–Leeds", "Bristol–Sheffield", "Cardiff–Newcastle", "Glasgow–Edinburgh"]
DEPOTS = ["Milton Keynes", "Coventry", "Bristol", "Manchester", "Glasgow"]
DRIVERS = [f"DRV{str(i).zfill(4)}" for i in range(1, 51)]
VEHICLES = [f"SCN{str(i).zfill(5)}" for i in range(1, 31)]

# RBAC roles
ROLES = {
    "driver": ["vehicle_id", "trip_date", "driver_id", "distance_km", "fuel_consumed_L", "driving_hours"],
    "fleet_manager": ["vehicle_id", "trip_date", "driver_id", "distance_km", "fuel_consumed_L",
                       "driving_hours", "fuel_efficiency_kmpl", "idle_time_mins", "fault_codes"],
    "data_analyst": None,  # full access
}


def generate_raw_telemetry(n_records: int = 2000) -> pd.DataFrame:
    """Simulate raw API extract — unclean telemetry with intentional data quality issues."""
    base_date = datetime(2026, 1, 1)
    records = []
    for i in range(n_records):
        vehicle = random.choice(VEHICLES)
        driver = random.choice(DRIVERS)
        trip_date = base_date + timedelta(days=random.randint(0, 107))
        distance_km = round(random.uniform(50, 800), 1)
        fuel_consumed = round(distance_km / random.uniform(2.8, 4.5), 1)
        driving_hours = round(distance_km / random.uniform(60, 90), 2)

        # Inject data quality issues (10% of records)
        if random.random() < 0.05:
            fuel_consumed = None          # missing value
        if random.random() < 0.03:
            distance_km = -distance_km   # invalid negative
        if random.random() < 0.02:
            driving_hours = 99.9          # outlier / sensor error

        records.append({
            "raw_id": f"RAW{i:05d}",
            "vehicle_id": vehicle,
            "driver_id": driver,
            "trip_date": trip_date.strftime("%Y-%m-%d"),
            "distance_km": distance_km,
            "fuel_consumed_L": fuel_consumed,
            "driving_hours": driving_hours,
            "route": random.choice(ROUTES),
            "depot": random.choice(DEPOTS),
            "model": random.choices(VEHICLE_MODELS, weights=[3, 2, 2, 2, 1])[0],
            "fuel_type": random.choices(FUEL_TYPES, weights=[6, 2, 2])[0],
            "idle_time_mins": round(random.uniform(5, 120), 1),
            "fault_codes": random.choice(["", "", "", "P0300", "P0171", "P0420", "U0100"]),
            "ingested_at": datetime.now().isoformat(),
        })
    return pd.DataFrame(records)


def apply_staging_validation(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    ELT Stage 1 — Load into staging, then apply quality rules.
    Returns: (clean_df, rejected_df) with dq_flags for rejected rows.
    """
    df = raw_df.copy()
    df["dq_flag"] = ""

    # Rule 1: distance_km must be > 0
    mask_neg = df["distance_km"] < 0
    df.loc[mask_neg, "dq_flag"] += "NEGATIVE_DISTANCE;"

    # Rule 2: driving_hours plausible (< 24 hrs)
    mask_hours = df["driving_hours"] > 24
    df.loc[mask_hours, "dq_flag"] += "DRIVING_HOURS_OUTLIER;"

    # Rule 3: fuel_consumed not null
    mask_null = df["fuel_consumed_L"].isna()
    df.loc[mask_null, "dq_flag"] += "MISSING_FUEL;"

    # Rule 4: fuel_consumed_L > 0
    mask_zero_fuel = df["fuel_consumed_L"].fillna(0) <= 0
    df.loc[mask_zero_fuel & ~mask_null, "dq_flag"] += "INVALID_FUEL;"

    rejected = df[df["dq_flag"] != ""].copy()
    clean = df[df["dq_flag"] == ""].copy()
    return clean, rejected


def build_analytics_layer(clean_df: pd.DataFrame) -> pd.DataFrame:
    """
    ELT Stage 2 — Transform clean staging data into analytics-ready DW layer.
    Adds derived metrics: fuel_efficiency, utilisation_score, performance_band.
    """
    df = clean_df.copy()
    df["fuel_efficiency_kmpl"] = (df["distance_km"] / df["fuel_consumed_L"]).round(2)
    df["avg_speed_kmh"] = (df["distance_km"] / df["driving_hours"]).round(1)
    df["utilisation_pct"] = ((df["driving_hours"] / 9) * 100).clip(0, 100).round(1)

    # Performance band (SPC-style)
    p = df["fuel_efficiency_kmpl"]
    df["performance_band"] = pd.cut(
        p,
        bins=[0, 2.5, 3.2, 3.8, float("inf")],
        labels=["Below Target", "Developing", "On Target", "Excellent"]
    ).astype(str)

    df["trip_month"] = pd.to_datetime(df["trip_date"]).dt.to_period("M").astype(str)
    df["load_timestamp"] = datetime.now().isoformat()
    return df


def get_rbac_view(df: pd.DataFrame, role: str) -> pd.DataFrame:
    """Return a role-filtered view of the analytics layer."""
    allowed = ROLES.get(role)
    if allowed is None:
        return df  # data_analyst: full access
    cols = [c for c in allowed if c in df.columns]
    return df[cols]


def build_dq_report(raw_df: pd.DataFrame, clean_df: pd.DataFrame, rejected_df: pd.DataFrame) -> dict:
    """Generate a data quality monitoring report."""
    total = len(raw_df)
    passed = len(clean_df)
    failed = len(rejected_df)
    flag_counts = {}
    for flags in rejected_df["dq_flag"]:
        for f in flags.strip(";").split(";"):
            if f:
                flag_counts[f] = flag_counts.get(f, 0) + 1

    return {
        "total_records": total,
        "passed_records": passed,
        "rejected_records": failed,
        "pass_rate_pct": round(passed / total * 100, 1),
        "rejection_rate_pct": round(failed / total * 100, 1),
        "flag_breakdown": flag_counts,
        "generated_at": datetime.now().isoformat(),
    }


def persist_to_sqlite(analytics_df: pd.DataFrame, rejected_df: pd.DataFrame, dq_report: dict,
                       db_path: str = "fleet_warehouse.db") -> None:
    """Persist all layers to SQLite (Snowflake-style layered DW simulation)."""
    conn = sqlite3.connect(db_path)
    analytics_df.to_sql("analytics_trips", conn, if_exists="replace", index=False)
    rejected_df.to_sql("staging_rejected", conn, if_exists="replace", index=False)
    dq_df = pd.DataFrame([dq_report])
    dq_df.to_sql("dq_monitoring_log", conn, if_exists="replace", index=False)
    conn.close()


def generate_all(n_records: int = 2000) -> dict:
    """Run the full ELT pipeline and return all layers."""
    raw = generate_raw_telemetry(n_records)
    clean, rejected = apply_staging_validation(raw)
    analytics = build_analytics_layer(clean)
    dq_report = build_dq_report(raw, clean, rejected)
    persist_to_sqlite(analytics, rejected, dq_report)
    return {
        "raw": raw,
        "staging_clean": clean,
        "staging_rejected": rejected,
        "analytics": analytics,
        "dq_report": dq_report,
    }


if __name__ == "__main__":
    result = generate_all()
    print(f"ELT pipeline complete.")
    print(f"  Raw records:      {len(result['raw'])}")
    print(f"  Staging clean:    {len(result['staging_clean'])}")
    print(f"  Staging rejected: {len(result['staging_rejected'])}")
    print(f"  Pass rate:        {result['dq_report']['pass_rate_pct']}%")
    print(f"  Analytics layer:  {len(result['analytics'])} rows, {len(result['analytics'].columns)} cols")
