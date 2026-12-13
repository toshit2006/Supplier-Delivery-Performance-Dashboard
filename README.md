# Supplier Delivery Performance Dashboard (Project 26)

An end-to-end **Operations & Supply Chain Analytics** project combining **Python (`pandas`)**, **Oracle SQL & SQLite Parity (`Star Schema`, `MERGE`, `Views`, `DENSE_RANK`, `LAG`)**, and **Power BI (`DAX`, `Power Query M`, Multi-Page Dashboard)** to measure **On-Time In-Full (OTIF)** performance, audit data quality, and rank suppliers with a documented composite scorecard.

- **GitHub Repository:** https://github.com/toshit2006/Supplier-Delivery-Performance-Dashboard
- **Demo Video:** [demo/supplier_delivery_demo.mp4](demo/supplier_delivery_demo.mp4)
- **Live Interactive Web Preview:** [dashboard/index.html](dashboard/index.html)

---

## Problem Statement
Manufacturing and distribution procurement teams track Purchase Order (PO) receipts in inconsistent spreadsheets containing exact duplicates, mixed date formats, messy vendor names, split multi-installment shipments, partial quantities, and unclosed overdue POs. Tracking only delivery dates masks chronic short-shipments and prevents objective vendor SLA enforcement. This project builds an automated Star Schema pipeline and scorecard dashboard quantifying OTIF compliance and order spend at risk.

---

## Key Results (`2025-05-01` to `2026-10-31`, Cutoff `2026-10-31`)

| Metric | Verified Result | Notes |
| :--- | :---: | :--- |
| **Raw Receipt Rows -> Clean PO Lines** | **2,653 -> 2,306** | `45` exact duplicates removed, `34` invalid rows quarantined, `2,574` valid receipts rolled up |
| **Due PO Lines (OTIF Denominator)** | **2,203** | `2,145` Completed + `58` Overdue Missing (`38` Open In-Transit & `65` Cancelled excluded) |
| **On-Time Rate (OT %)** | **78.30%** | `1,725 / 2,203` due lines (`262` Early deliveries counted On-Time & flagged separately) |
| **In-Full Rate (IF %)** | **82.66%** | `1,821 / 2,203` due lines (`324` Short-shipped lines failed In-Full) |
| **OTIF Rate (%)** | **67.86%** | `1,495 / 2,203` due lines (`On-Time` AND `In-Full`) |
| **Quantity Fill Rate (%)** | **93.84%** | `314,507+` units delivered across due PO lines (capped at `100%` in Composite Score) |
| **Total Due Spend / Value at Risk** | **\$16,850,773.05 / \$5,244,369.55** | `31.12%` of due spend is non-OTIF; Bottom-4 At-Risk vendors drive `$1,850,495.65` (`35.3%`) |

### Composite Score & Ranking Formula
$$\text{Composite Score} = (0.50 \times \text{OTIF\%}) + (0.25 \times \text{OT\%}) + (0.15 \times \text{IF\%}) + (0.10 \times \min(100, \text{Fill Rate\%}))$$

- **Platinum ($\ge 90.0$):** 5 suppliers (`SUP-001` Apex Precision Metals ranks **#1** at **97.82**, `97.09%` OTIF)
- **Gold ($80.0 - 89.9$):** 4 suppliers (`SUP-007`, `SUP-005`, `SUP-008`, `SUP-010`)
- **Silver ($65.0 - 79.9$):** 7 suppliers (notably `SUP-009` Vanguard Microelectronics: **86.41% OT** vs **67.96% IF**, `60.19%` OTIF)
- **At-Risk ($< 65.0$):** 4 suppliers (`SUP-019`, `SUP-014`, `SUP-020`, `SUP-018` at **45.78**)

---

## Folder Structure

```text
├── data/
│   ├── raw/                        # Immutable raw receipt & master CSVs (2,653 rows)
│   ├── cleaned/                    # Star Schema CSVs, scorecard, data_quality_log.csv & dq_exceptions.csv
│   └── supplier_delivery.db        # Built SQLite warehouse for local SQL execution & parity testing
├── src/
│   ├── generate_raw_data.py        # Deterministic raw PO dataset generator (seed=42)
│   ├── clean_and_score.py          # Python cleaning, PO-line rollup, OTIF & scorecard engine
│   ├── run_sql_and_kpis.py         # SQLite schema loader, 7-query executor & reports/kpis.json exporter
│   ├── build_oracle_load.py        # Pure-Oracle SQL INSERT script generator
│   ├── build_notebook.py           # Generates EDA & verification Jupyter notebook
│   ├── build_visuals_and_reports.py# Star-Schema PNG, 5 charts, slicer views, HTML dashboard & Excel
│   └── build_docs_and_video.py     # PDFs, Word (.docx) report & MP4 walkthrough demo video
├── notebooks/
│   └── 01_eda_cleaning_and_verification.ipynb
├── sql/
│   ├── oracle/                     # 01_ddl_tables.sql, 02_load_data.sql, 02_load_data.ctl,
│   │                               # 02_load_staging_and_merge.sql, 03_views_scorecards.sql,
│   │                               # 04_analytical_queries.sql, 05_verification_5_suppliers.sql
│   └── sqlite/                     # schema.sql, queries.sql (incl. DENSE_RANK & LAG window queries)
├── powerbi/                        # measures.dax, power_query_transform.m, theme_supply_chain.json, build guide
├── dashboard/index.html            # Self-contained interactive 3-page dashboard preview
├── reports/
│   ├── kpis.json                   # Machine-readable portfolio KPI summary
│   ├── test_results.csv            # Automated PASS/FAIL verification results
│   └── sql_results/                # CSV outputs of all 7 executed analytical SQL queries
├── docs/                           # Problem/KPIs, Star Schema, DQ Report, Insights, Synopsis/SRS, Data Dict, Viva Q&A
├── tests/test_pipeline_and_sql_parity.py
├── demo/                           # supplier_delivery_demo.mp4 & demo_script.md
└── submission_output_files/        # 17 portal-ready .xlsx, .csv, .pdf, .docx deliverables (<= 20 limit)
```

---

## How to Run (5 Steps)

```powershell
# 1. Activate the Python virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Generate deterministic raw Purchase Order dataset (seed=42)
python src/generate_raw_data.py

# 3. Run Python cleaning, PO-line rollup, OTIF scoring & DQ logging
python src/clean_and_score.py

# 4. Build SQLite warehouse, execute 7 SQL queries & export reports/kpis.json
python src/run_sql_and_kpis.py

# 5. Run automated pytest verification & rebuild visuals, Excel, PDFs, DOCX & demo video
python -m pytest -v
python src/build_visuals_and_reports.py
python src/build_docs_and_video.py
```

---

## Data Source, Assumptions & AI Usage
- **Data Source:** Deterministic synthetic Purchase Order & Receipt dataset (`seed=42`) engineered in `src/generate_raw_data.py` to test early deliveries, open vs. overdue missing delivery dates, single/split partial shipments, duplicate receipts, mixed date formats, and invalid quantities/dates.
- **Key Assumptions:** Report cutoff date is `2026-10-31`; PO lines with `actual_delivery_date IS NULL` and `promised_date >= 2026-10-31` are `OPEN_IN_TRANSIT` (excluded from historical OTIF), while `promised_date < 2026-10-31` are `OVERDUE_MISSING` (counted `is_otif=0`); early deliveries count as On-Time (`is_on_time=1`) and are tracked via `is_early=1`.
- **Verification Note (Oracle & Power BI):** Since Oracle Database and Power BI Desktop are not installed on the local build machine, Oracle DDL/views/queries were parity-verified via SQLite (`pytest`), and Power BI deliverables include DAX measures, Power Query M, theme JSON, build guide, slicer screenshots, and an interactive HTML preview.
- **AI Usage Disclosure:** AI coding assistance was used to accelerate scaffolding of the synthetic generator, ETL pipeline, Oracle/SQLite SQL scripts, automated test suite, visualization charts, and documentation; all KPI totals, edge-case counts, and SQL-vs-Python parity were verified locally by running Python, SQLite, and `pytest`.
