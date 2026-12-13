# Supplier Delivery Performance Dashboard (Project 26)

An end-to-end **Operations & Supply Chain Analytics** project combining **Python (`pandas`)**, **Oracle SQL & SQLite (`Star Schema`, `MERGE`, `Views`, `DENSE_RANK`, `LAG`)**, and **Power BI (`DAX`, `Power Query M`, Interactive Preview)** to measure **On-Time In-Full (OTIF)** performance, audit data quality, and rank suppliers with a documented composite scorecard.

- **GitHub Repository:** https://github.com/toshit2006/Supplier-Delivery-Performance-Dashboard
- **Project Report PDF:** [docs/Supplier_Delivery_Performance_Report.pdf](docs/Supplier_Delivery_Performance_Report.pdf)
- **Demo Video:** [demo/supplier_delivery_demo.mp4](demo/supplier_delivery_demo.mp4)
- **Interactive Dashboard Preview:** [dashboard/index.html](dashboard/index.html)

---

## Problem Statement
Procurement teams often track Purchase Order (PO) receipts in fragmented spreadsheets containing duplicates, mixed date formats, split deliveries, partial quantities, and missing receipt dates. Date-only tracking masks chronic short-shipments and prevents objective vendor SLA enforcement. This project builds an automated Star Schema pipeline and scorecard dashboard quantifying OTIF compliance and order spend at risk.

---

## Key Results (`2025-05-01` to `2026-10-31`, Cutoff `2026-10-31`)

| Metric | Verified Result | Notes |
| :--- | :---: | :--- |
| **Raw Receipts -> Clean PO Lines** | **2,653 -> 2,306** | `45` exact duplicates removed, `34` invalid rows quarantined, `2,574` valid receipts rolled up |
| **Due PO Lines (OTIF Denominator)** | **2,203** | `2,145` Completed + `58` Overdue Missing (`38` Open In-Transit & `65` Cancelled excluded) |
| **On-Time Rate (OT %)** | **78.30%** | `1,725 / 2,203` due lines (`262` Early deliveries counted On-Time & flagged separately) |
| **In-Full Rate (IF %)** | **82.66%** | `1,821 / 2,203` due lines (`324` Short-shipped lines failed In-Full) |
| **OTIF Rate (%)** | **67.86%** | `1,495 / 2,203` due lines (`On-Time` AND `In-Full`) |
| **Quantity Fill Rate (%)** | **93.84%** | Units delivered vs. ordered across due PO lines |
| **Total Due Spend / Value at Risk** | **\$16,850,773.05 / \$5,244,369.55** | `31.12%` of due spend is non-OTIF; Bottom-4 At-Risk vendors drive `$1,850,495.65` (`35.3%`) |

### Composite Score & Ranking Formula
$$\text{Composite Score} = (0.50 \times \text{OTIF\%}) + (0.25 \times \text{OT\%}) + (0.15 \times \text{IF\%}) + (0.10 \times \min(100, \text{Fill Rate\%}))$$

- **Platinum ($\ge 90.0$):** 5 suppliers (`SUP-001` Apex Precision Metals ranks **#1** at **97.82**, `97.09%` OTIF)
- **Gold ($80.0 - 89.9$):** 4 suppliers (`SUP-007`, `SUP-005`, `SUP-008`, `SUP-010`)
- **Silver ($65.0 - 79.9$):** 7 suppliers (`SUP-009` Vanguard Microelectronics: **86.41% OT** vs **67.96% IF**, `60.19%` OTIF)
- **At-Risk ($< 65.0$):** 4 suppliers (`SUP-019`, `SUP-014`, `SUP-020`, `SUP-018` at **45.78**)

---

## Repository Structure

```text
├── data/
│   ├── raw/                        # Raw receipt & master CSVs (2,653 rows)
│   └── cleaned/                    # Star Schema CSVs, scorecard, data_quality_log.csv & dq_exceptions.csv
├── src/
│   ├── generate_raw_data.py        # Deterministic raw PO generator (seed=42)
│   ├── clean_and_score.py          # Python cleaning, PO-line rollup, OTIF & scorecard engine
│   ├── run_sql_and_kpis.py         # SQLite warehouse loader, 7-query executor & reports/kpis.json exporter
│   ├── build_oracle_load.py        # Pure-Oracle SQL INSERT script generator
│   ├── build_visuals_and_reports.py# Star-Schema diagram, 5 charts, slicer views & HTML dashboard
│   └── build_docs_and_video.py     # Project report PDF & walkthrough demo MP4 generator
├── notebooks/
│   └── 01_eda_cleaning_and_verification.ipynb
├── sql/
│   ├── oracle/                     # 01_ddl_tables.sql, 02_load_data.sql, 02_load_staging_and_merge.sql,
│   │                               # 03_views_scorecards.sql, 04_analytical_queries.sql, 05_verification_5_suppliers.sql
│   └── sqlite/                     # schema.sql, queries.sql (DENSE_RANK & LAG)
├── powerbi/                        # measures.dax, power_query_transform.m, theme_supply_chain.json, build guide
├── dashboard/index.html            # Self-contained interactive 3-page dashboard preview
├── reports/
│   ├── kpis.json                   # Portfolio KPI summary
│   ├── test_results.csv            # Automated PASS/FAIL verification log
│   └── sql_results/                # CSV outputs from all 7 SQL queries
├── docs/
│   ├── Supplier_Delivery_Performance_Report.pdf  # Final project report PDF
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_star_schema_er_diagram.md
│   ├── 03_data_quality_report.md
│   ├── 04_insights_summary.md
│   └── images/                     # Star-Schema diagram, analytical charts & dashboard screenshots
├── tests/test_pipeline_and_sql_parity.py
└── demo/supplier_delivery_demo.mp4 # Walkthrough demo video
```

---

## How to Run (5 Steps)

```powershell
# 1. Activate the Python environment
.\.venv\Scripts\Activate.ps1

# 2. Generate raw Purchase Order dataset (seed=42)
python src/generate_raw_data.py

# 3. Clean, roll up split shipments, and score OTIF + Suppliers
python src/clean_and_score.py

# 4. Build SQLite warehouse, run 7 SQL queries & export reports/kpis.json
python src/run_sql_and_kpis.py

# 5. Run pytest verification & rebuild charts, report PDF, and demo video
python -m pytest -v
python src/build_visuals_and_reports.py
python src/build_docs_and_video.py
```

---

## Assumptions & Verification Notes
- **Data Source:** Deterministic synthetic Purchase Order & Receipt dataset (`seed=42`) built to test early deliveries, open vs. overdue missing delivery dates, single/split partial shipments, duplicates, mixed date formats, and invalid quantities/dates.
- **Cutoff Rule (`2026-10-31`):** Undelivered POs with `promised_date >= 2026-10-31` are `OPEN_IN_TRANSIT` (excluded from historical OTIF); undelivered POs with `promised_date < 2026-10-31` are `OVERDUE_MISSING` (`is_otif=0`).
- **Oracle & Power BI Verification:** Since Oracle Database and Power BI Desktop are not installed locally on the build machine, Oracle SQL logic was parity-verified via SQLite (`pytest` 4/4 passed, max score diff `0.0000`), and Power BI includes DAX measures, Power Query M, theme JSON, build guide, and an interactive HTML preview.
- **AI Usage:** AI coding assistance helped scaffold the pipeline, SQL scripts, automated tests, charts, and documentation; all totals, edge cases, and Python-to-SQL parity were verified locally.
