"""
Tests for Transport Fleet ELT Data Pipeline POC.
Validates ELT pipeline logic, data quality rules, RBAC views, and analytics layer derivations.
"""
import pytest
import pandas as pd
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from sample_data import (
    generate_raw_telemetry,
    apply_staging_validation,
    build_analytics_layer,
    build_dq_report,
    get_rbac_view,
    ROLES,
)


@pytest.fixture(scope="module")
def pipeline_data():
    raw = generate_raw_telemetry(500)
    clean, rejected = apply_staging_validation(raw)
    analytics = build_analytics_layer(clean)
    dq = build_dq_report(raw, clean, rejected)
    return {"raw": raw, "clean": clean, "rejected": rejected, "analytics": analytics, "dq": dq}


# ── Raw extraction tests ────────────────────────────────────────────────────
def test_raw_record_count(pipeline_data):
    assert len(pipeline_data["raw"]) == 500

def test_raw_required_columns(pipeline_data):
    required = ["raw_id", "vehicle_id", "driver_id", "trip_date", "distance_km",
                 "fuel_consumed_L", "driving_hours", "route", "depot", "model", "fuel_type"]
    for col in required:
        assert col in pipeline_data["raw"].columns, f"Missing column: {col}"

def test_raw_contains_quality_issues(pipeline_data):
    """Raw data should include intentional DQ issues (negative distances, nulls, outliers)."""
    raw = pipeline_data["raw"]
    has_negative = (raw["distance_km"] < 0).any()
    has_null_fuel = raw["fuel_consumed_L"].isna().any()
    assert has_negative or has_null_fuel, "Raw data should contain at least one DQ issue"


# ── Staging validation tests ────────────────────────────────────────────────
def test_staging_clean_no_invalid_records(pipeline_data):
    clean = pipeline_data["clean"]
    assert (clean["distance_km"] > 0).all(), "No negative distances in clean layer"
    assert clean["fuel_consumed_L"].notna().all(), "No null fuel values in clean layer"
    assert (clean["driving_hours"] <= 24).all(), "No driving hours outliers in clean layer"

def test_staging_rejected_has_dq_flags(pipeline_data):
    rejected = pipeline_data["rejected"]
    if len(rejected) > 0:
        assert "dq_flag" in rejected.columns
        assert (rejected["dq_flag"] != "").all(), "All rejected rows should have a DQ flag"

def test_staging_clean_plus_rejected_equals_raw(pipeline_data):
    total = len(pipeline_data["raw"])
    clean_count = len(pipeline_data["clean"])
    rejected_count = len(pipeline_data["rejected"])
    assert clean_count + rejected_count == total, "Clean + Rejected must equal Raw total"


# ── Analytics layer tests ───────────────────────────────────────────────────
def test_analytics_derived_columns_present(pipeline_data):
    analytics = pipeline_data["analytics"]
    for col in ["fuel_efficiency_kmpl", "avg_speed_kmh", "utilisation_pct", "performance_band", "trip_month"]:
        assert col in analytics.columns, f"Missing derived column: {col}"

def test_analytics_fuel_efficiency_positive(pipeline_data):
    assert (pipeline_data["analytics"]["fuel_efficiency_kmpl"] > 0).all()

def test_analytics_utilisation_bounded(pipeline_data):
    util = pipeline_data["analytics"]["utilisation_pct"]
    assert (util >= 0).all() and (util <= 100).all(), "Utilisation must be 0-100%"

def test_analytics_performance_bands_valid(pipeline_data):
    valid_bands = {"Below Target", "Developing", "On Target", "Excellent", "nan"}
    bands = set(pipeline_data["analytics"]["performance_band"].unique())
    assert bands.issubset(valid_bands), f"Unexpected performance bands: {bands - valid_bands}"


# ── DQ report tests ─────────────────────────────────────────────────────────
def test_dq_report_fields(pipeline_data):
    dq = pipeline_data["dq"]
    for field in ["total_records", "passed_records", "rejected_records",
                   "pass_rate_pct", "rejection_rate_pct", "flag_breakdown"]:
        assert field in dq, f"Missing DQ report field: {field}"

def test_dq_report_totals_consistent(pipeline_data):
    dq = pipeline_data["dq"]
    assert dq["passed_records"] + dq["rejected_records"] == dq["total_records"]

def test_dq_pass_rate_range(pipeline_data):
    dq = pipeline_data["dq"]
    assert 0 <= dq["pass_rate_pct"] <= 100
    assert 0 <= dq["rejection_rate_pct"] <= 100


# ── RBAC tests ──────────────────────────────────────────────────────────────
def test_driver_role_limited_columns(pipeline_data):
    view = get_rbac_view(pipeline_data["analytics"], "driver")
    allowed = set(ROLES["driver"])
    visible = set(view.columns)
    assert visible.issubset(allowed), f"Driver sees extra columns: {visible - allowed}"

def test_fleet_manager_sees_fault_codes(pipeline_data):
    view = get_rbac_view(pipeline_data["analytics"], "fleet_manager")
    assert "fault_codes" in view.columns

def test_fleet_manager_restricted_vs_analyst(pipeline_data):
    fm_view = get_rbac_view(pipeline_data["analytics"], "fleet_manager")
    analyst_view = get_rbac_view(pipeline_data["analytics"], "data_analyst")
    assert len(analyst_view.columns) >= len(fm_view.columns), "Analyst should see ≥ fleet_manager columns"

def test_data_analyst_full_access(pipeline_data):
    view = get_rbac_view(pipeline_data["analytics"], "data_analyst")
    assert len(view.columns) == len(pipeline_data["analytics"].columns)
