"""
Transport Fleet Data Pipeline — Streamlit Dashboard
Demonstrates: ELT pipeline, Snowflake-style DW layers, data quality monitoring, RBAC views.
Built for Scania Data Engineer application (Pallavi Dasaraju).
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sample_data import generate_all, get_rbac_view

st.set_page_config(
    page_title="Fleet Data Pipeline — Scania POC",
    page_icon="🚛",
    layout="wide",
)

# ─── Run ELT pipeline ─────────────────────────────────────────────────────────
@st.cache_data
def run_pipeline():
    return generate_all(2000)

data = run_pipeline()
analytics = data["analytics"]
rejected = data["staging_rejected"]
dq = data["dq_report"]

# ─── Sidebar: RBAC & Filters ──────────────────────────────────────────────────
st.sidebar.title("🔐 RBAC Access Control")
role = st.sidebar.selectbox("View as:", ["data_analyst", "fleet_manager", "driver"])
view_df = get_rbac_view(analytics, role)

st.sidebar.markdown("---")
st.sidebar.markdown("**Pipeline Architecture**")
st.sidebar.markdown(
    "```\nAPI Extract\n    ↓\nStaging Layer\n    ↓ (DQ checks)\nAnalytics DW\n    ↓\nBI Dashboard\n```"
)
st.sidebar.markdown(f"**Role:** `{role}`")
st.sidebar.markdown(f"**Accessible columns:** `{len(view_df.columns)}/{len(analytics.columns)}`")

# ─── Header ───────────────────────────────────────────────────────────────────
st.title("🚛 Transport Fleet ELT Data Pipeline")
st.markdown(
    "**Azure Data Factory–style ELT pipeline** | Snowflake-inspired layered DW | "
    "Automated data quality monitoring | RBAC access control"
)

# ─── Tab layout ───────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(
    ["📊 Fleet Analytics", "🔍 Data Quality Monitor", "🗄️ DW Layers", "🔐 RBAC Viewer"]
)

# ═══════════════════════════════════════════════════════════════
# TAB 1 — Fleet Analytics
# ═══════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Fleet Performance Overview")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Trips", f"{len(analytics):,}")
    c2.metric("Vehicles Active", analytics["vehicle_id"].nunique())
    c3.metric("Avg Fuel Efficiency", f"{analytics['fuel_efficiency_kmpl'].mean():.2f} km/L")
    c4.metric("Total Distance", f"{analytics['distance_km'].sum():,.0f} km")
    c5.metric("Avg Utilisation", f"{analytics['utilisation_pct'].mean():.1f}%")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### Fuel Efficiency by Vehicle Model")
        model_eff = analytics.groupby("model")["fuel_efficiency_kmpl"].mean().reset_index()
        fig = px.bar(
            model_eff.sort_values("fuel_efficiency_kmpl"),
            x="fuel_efficiency_kmpl", y="model", orientation="h",
            color="fuel_efficiency_kmpl", color_continuous_scale="Teal",
            labels={"fuel_efficiency_kmpl": "km/L", "model": ""}
        )
        fig.update_layout(showlegend=False, height=320)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("#### Performance Band Distribution")
        band_counts = analytics["performance_band"].value_counts().reset_index()
        band_counts.columns = ["band", "count"]
        fig2 = px.pie(
            band_counts, names="band", values="count",
            color_discrete_sequence=px.colors.sequential.Teal
        )
        fig2.update_layout(height=320)
        st.plotly_chart(fig2, use_container_width=True)

    col3, col4 = st.columns(2)

    with col3:
        st.markdown("#### Monthly Trip Volume & Distance Trend")
        monthly = analytics.groupby("trip_month").agg(
            trips=("vehicle_id", "count"),
            total_distance=("distance_km", "sum")
        ).reset_index()
        fig3 = go.Figure()
        fig3.add_trace(go.Bar(x=monthly["trip_month"], y=monthly["trips"], name="Trips", marker_color="#0D7377"))
        fig3.add_trace(go.Scatter(
            x=monthly["trip_month"], y=monthly["total_distance"],
            name="Distance (km)", yaxis="y2", mode="lines+markers", line=dict(color="#FF6B35")
        ))
        fig3.update_layout(
            yaxis2=dict(overlaying="y", side="right", title="Distance (km)"),
            height=320, legend=dict(orientation="h")
        )
        st.plotly_chart(fig3, use_container_width=True)

    with col4:
        st.markdown("#### Fuel Type Efficiency Comparison")
        fuel_eff = analytics.groupby("fuel_type")["fuel_efficiency_kmpl"].mean().reset_index()
        fig4 = px.bar(
            fuel_eff, x="fuel_type", y="fuel_efficiency_kmpl",
            color="fuel_type", color_discrete_sequence=["#0D7377", "#14A0A4", "#5EC9CC"],
            labels={"fuel_efficiency_kmpl": "Avg km/L", "fuel_type": "Fuel Type"}
        )
        fig4.update_layout(showlegend=False, height=320)
        st.plotly_chart(fig4, use_container_width=True)

    st.markdown("#### Depot Performance Summary")
    depot_summary = analytics.groupby("depot").agg(
        trips=("vehicle_id", "count"),
        avg_efficiency=("fuel_efficiency_kmpl", "mean"),
        avg_utilisation=("utilisation_pct", "mean"),
        total_distance=("distance_km", "sum"),
        fault_rate=("fault_codes", lambda x: (x != "").sum() / len(x) * 100)
    ).round(2).reset_index()
    depot_summary.columns = ["Depot", "Trips", "Avg Efficiency (km/L)", "Avg Utilisation (%)",
                              "Total Distance (km)", "Fault Rate (%)"]
    st.dataframe(depot_summary, use_container_width=True)

# ═══════════════════════════════════════════════════════════════
# TAB 2 — Data Quality Monitor
# ═══════════════════════════════════════════════════════════════
with tab2:
    st.subheader("Automated Data Quality Monitoring")
    st.markdown(
        "Simulates Azure Data Factory pipeline **data quality gates** — "
        "records failing validation rules are quarantined to the rejected layer."
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Ingested", f"{dq['total_records']:,}")
    c2.metric("Passed Staging", f"{dq['passed_records']:,}", f"{dq['pass_rate_pct']}%")
    c3.metric("Rejected", f"{dq['rejected_records']:,}", f"-{dq['rejection_rate_pct']}%", delta_color="inverse")
    c4.metric("Pass Rate", f"{dq['pass_rate_pct']}%")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### DQ Rule Violations Breakdown")
        if dq["flag_breakdown"]:
            flags_df = pd.DataFrame(
                list(dq["flag_breakdown"].items()),
                columns=["Rule Violated", "Count"]
            )
            fig5 = px.bar(
                flags_df.sort_values("Count"),
                x="Count", y="Rule Violated", orientation="h",
                color="Count", color_continuous_scale="Reds",
            )
            fig5.update_layout(showlegend=False, height=280)
            st.plotly_chart(fig5, use_container_width=True)
        else:
            st.success("No DQ violations detected!")

    with col2:
        st.markdown("#### Pipeline Stage Record Flow")
        stages = ["Raw Extract", "Staging (Clean)", "Rejected", "Analytics DW"]
        counts = [dq["total_records"], dq["passed_records"], dq["rejected_records"], dq["passed_records"]]
        fig6 = go.Figure(go.Funnel(
            y=stages, x=counts,
            textinfo="value+percent initial",
            marker=dict(color=["#0D7377", "#14A0A4", "#FF6B35", "#5EC9CC"])
        ))
        fig6.update_layout(height=280)
        st.plotly_chart(fig6, use_container_width=True)

    st.markdown("#### Rejected Records Detail (Staging Layer)")
    if len(rejected) > 0:
        show_cols = [c for c in ["raw_id", "vehicle_id", "trip_date", "distance_km",
                                  "fuel_consumed_L", "driving_hours", "dq_flag"] if c in rejected.columns]
        st.dataframe(rejected[show_cols].head(50), use_container_width=True)
    else:
        st.info("No rejected records.")

# ═══════════════════════════════════════════════════════════════
# TAB 3 — DW Layers
# ═══════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Snowflake-Inspired Layered Data Warehouse")
    st.markdown("""
    **Three-layer architecture** (Bronze → Silver → Gold):
    - **Bronze (Raw):** Ingested from API/batch as-is — no transformations
    - **Silver (Staging):** Schema-validated, DQ-checked, quarantined records isolated
    - **Gold (Analytics):** Transformed with derived metrics — fuel efficiency, utilisation, performance bands
    """)

    layer_choice = st.radio("Browse layer:", ["Gold — Analytics DW", "Bronze — Raw Extract"], horizontal=True)

    if layer_choice == "Gold — Analytics DW":
        st.markdown(f"**{len(analytics):,} rows × {len(analytics.columns)} columns** — analytics-ready")
        st.dataframe(analytics.head(100), use_container_width=True)
        st.markdown("**Derived columns added in transform stage:**")
        st.code("fuel_efficiency_kmpl | avg_speed_kmh | utilisation_pct | performance_band | trip_month | load_timestamp")
    else:
        raw = data["raw"]
        st.markdown(f"**{len(raw):,} rows × {len(raw.columns)} columns** — includes quality issues")
        st.dataframe(raw.head(100), use_container_width=True)
        st.warning("⚠️ Raw layer contains nulls, negative values, and outliers — staging validation required before analytics use.")

# ═══════════════════════════════════════════════════════════════
# TAB 4 — RBAC Viewer
# ═══════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Role-Based Access Control (RBAC)")
    st.markdown(
        "Demonstrates **data governance** — each role sees only the columns it's authorised to access."
    )

    role_info = {
        "driver": "Can view own trip data: distance, fuel consumption, driving hours only.",
        "fleet_manager": "Full operational view + fault codes and idle time. No raw IDs.",
        "data_analyst": "Full unrestricted access to all analytics layer columns.",
    }
    st.info(f"**{role.title()} role:** {role_info[role]}")

    st.markdown(f"**Columns accessible to `{role}`:** {', '.join(view_df.columns.tolist())}")
    st.dataframe(view_df.head(50), use_container_width=True)

    st.markdown("---")
    st.markdown("#### RBAC Column Matrix")
    all_cols = analytics.columns.tolist()
    rbac_matrix = {}
    from sample_data import ROLES as ROLE_MAP
    for r, allowed in ROLE_MAP.items():
        rbac_matrix[r] = {c: "✅" if (allowed is None or c in (allowed or [])) else "🔒" for c in all_cols}
    rbac_df = pd.DataFrame(rbac_matrix).T
    st.dataframe(rbac_df, use_container_width=True)

st.markdown("---")
st.caption(
    "🚛 **Transport Fleet ELT Data Pipeline** | "
    "Built by Pallavi Dasaraju | "
    "Demonstrates Azure Data Factory–style ELT, Snowflake-inspired DW layers, "
    "automated data quality monitoring, and RBAC access governance."
)
