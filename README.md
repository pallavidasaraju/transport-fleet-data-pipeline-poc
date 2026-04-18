# Transport Fleet ELT Data Pipeline

A proof-of-concept data engineering pipeline built to demonstrate **Azure Data Factory–style ELT orchestration**, **Snowflake-inspired layered data warehouse** design, automated **data quality monitoring**, and **RBAC access governance** — applied to a transport fleet telemetry use case.

Built by **Pallavi Dasaraju** for the Scania (Great Britain) Data Engineer application.

---

## What This Demonstrates

| Capability | Implementation |
|---|---|
| **ELT Pipeline** | Extract → Load to staging → Transform to analytics DW |
| **Azure Data Factory (ADF)** | Python-orchestrated pipeline mimicking ADF activity patterns |
| **Snowflake DW Layers** | Bronze (raw) → Silver (staging) → Gold (analytics) architecture |
| **Data Quality Monitoring** | Automated validation rules: nulls, ranges, outliers — quarantine to rejected layer |
| **RBAC Access Control** | Role-based column filtering: driver / fleet_manager / data_analyst |
| **Fleet Analytics** | Fuel efficiency, utilisation, performance bands, depot comparison |

---

## Architecture

```
[ API / Batch Sources ]
         ↓
[ Bronze Layer — Raw Extract ]  (2,000 records, unclean)
         ↓
[ Staging Layer — DQ Validation ]
  ├── Silver (Clean): validated records → Analytics DW
  └── Rejected: quarantined with DQ flags
         ↓
[ Gold Layer — Analytics DW ]  (derived metrics: efficiency, utilisation, bands)
         ↓
[ BI Dashboard — Streamlit ]  (RBAC-controlled views per role)
```

---

## Quick Start

```bash
pip install -r requirements.txt
python sample_data.py          # Run ELT pipeline, creates fleet_warehouse.db
streamlit run app.py           # Launch dashboard
pytest tests/ -v               # Run test suite
```

---

## Dashboard Tabs

1. **Fleet Analytics** — Fuel efficiency by model, performance bands, monthly trends, depot summary
2. **Data Quality Monitor** — DQ rule violations, pipeline funnel (raw → staging → analytics), rejected records
3. **DW Layers** — Browse Gold (analytics-ready) or Bronze (raw extract) layers
4. **RBAC Viewer** — Switch between driver / fleet_manager / data_analyst roles to see access control in action

---

## Tech Stack

- **Python** — pipeline orchestration, ELT logic, data transformations
- **Pandas / NumPy** — data manipulation and quality checks
- **SQLite** — Snowflake-style layered DW simulation (staging, analytics, DQ log tables)
- **Streamlit** — interactive BI dashboard
- **Plotly** — data visualisations
- **pytest** — automated test suite (17 tests)
