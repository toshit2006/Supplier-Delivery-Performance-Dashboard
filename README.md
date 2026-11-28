# Supplier Delivery Performance Dashboard (Project 26)

An end-to-end **Operations & Supply Chain Analytics** project combining **Python (`pandas`)**, **Oracle SQL (Star Schema, Staging Merge, Views, Window Functions)**, and **Power BI (DAX + Multi-Page Dashboard + Interactive HTML Preview)** to measure **On-Time In-Full (OTIF)** performance, audit data quality, and rank suppliers with a documented composite scorecard.

---

## Key Business Outcomes (`2025-05-01` to `2026-10-31`)

| Metric | Result | Notes |
| :--- | :---: | :--- |
| **On-Time Rate (OT %)** | **78.30%** | `1,725 / 2,203` due PO lines (`actual_date <= promised_date`) |
| **In-Full Rate (IF %)** | **82.66%** | `1,821 / 2,203` due PO lines (`delivered_qty >= ordered_qty`) |
| **OTIF Rate (%)** | **67.86%** | `1,495 / 2,203` due PO lines (`On-Time` AND `In-Full`) |
| **Quantity Fill Rate (%)** | **93.84%** | Total units delivered vs. ordered across due lines |
| **Total Due Spend** | **\$16,850,773.05** | `2,203` due PO lines (`2,145` Completed + `58` Overdue Missing) |
| **Order Value at Risk** | **\$5,244,369.55** | Non-OTIF spend (`31.12%` of total due procurement value) |

---

## Supplier Composite Score & Tiering Formula

$$\text{Composite Score} = (0.50 \times \text{OTIF\%}) + (0.25 \times \text{OT\%}) + (0.15 \times \text{IF\%}) + (0.10 \times \min(100, \text{Fill Rate\%}))$$

- **Platinum ($\ge 90.0$):** 5 suppliers (`SUP-001` Apex Precision Metals leads at **97.82**)
- **Gold ($80.0 - 89.9$):** 4 suppliers (`SUP-007`, `SUP-005`, `SUP-008`, `SUP-010`)
- **Silver ($65.0 - 79.9$):** 7 suppliers (notably `SUP-009` Vanguard Microelectronics: **86.41% OT** vs **67.96% IF**)
- **At-Risk ($< 65.0$):** 4 suppliers (`SUP-019`, `SUP-014`, `SUP-020`, `SUP-018` at **45.78**) — driving **35.3%** of total spend at risk.

---

## Repository Structure

```text
├── data/
│   ├── raw/                        # Raw receipt & master CSVs (2,653 rows with real-world anomalies)
│   └── cleaned/                    # Conformed Star Schema CSVs, scorecard & DQ logs
├── src/
│   ├── generate_raw_data.py        # Deterministic raw PO dataset generator (seed=42)
│   ├── clean_and_score.py          # Python cleaning, PO-line rollup, OTIF & scorecard engine
│   ├── build_notebook.py           # Generates EDA & verification Jupyter notebook
│   ├── build_visuals_and_reports.py# Star-Schema PNG, charts, HTML dashboard & Excel workbook
│   └── build_docs_and_video.py     # PDFs, Word (.docx) report & MP4 walkthrough demo video
├── notebooks/
│   └── 01_eda_cleaning_and_verification.ipynb
├── sql/oracle/
│   ├── 01_ddl_tables.sql           # Oracle DDL for Star Schema, staging & DQ audit table
│   ├── 02_load_data.ctl            # SQL*Loader control file
│   ├── 02_load_staging_and_merge.sql # Pure-Oracle deduplication, date standardization & MERGE
│   ├── 03_views_scorecards.sql     # Analytical views (VW_SUPPLIER_SCORECARD, rolling 3M trend)
│   ├── 04_analytical_queries.sql   # Executive, test-case & bottleneck SQL queries
│   └── 05_verification_5_suppliers.sql # 5-supplier audit & verification queries
├── powerbi/
│   ├── measures.dax                # Complete DAX measures library
│   ├── power_query_transform.m     # Power Query M loader
│   ├── theme_supply_chain.json     # Custom Power BI executive theme
│   └── README_powerbi_build.md     # Step-by-step .pbix assembly & slicer/drill-down guide
├── dashboard/
│   └── index.html                  # Self-contained interactive 3-page web dashboard preview
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_star_schema_er_diagram.md
│   ├── 03_data_quality_report.md
│   ├── 04_insights_summary.md
│   └── images/                     # Star-Schema diagram, analytical charts & dashboard mockups
├── tests/
│   └── test_pipeline_and_sql_parity.py # Pytest suite verifying edge cases & SQL parity
├── demo/
│   ├── supplier_delivery_demo.mp4  # 1280x720 walkthrough demo video
│   └── demo_script.md              # Narration script
└── submission_output_files/        # 15 portal-ready .xlsx, .csv, .pdf, .docx deliverables
```

---

## Reproducing the Pipeline Locally

```powershell
# 1. Activate environment
.\.venv\Scripts\Activate.ps1

# 2. Generate raw data, clean, score & verify SQL parity
python src/generate_raw_data.py
python src/clean_and_score.py
python -m pytest -v

# 3. Rebuild visuals, interactive dashboard, Excel, PDFs, DOCX & demo MP4
python src/build_visuals_and_reports.py
python src/build_docs_and_video.py
```

### Key Test Cases Verified (`pytest` 3/3 Passed)
1. **Early Deliveries (`262` PO lines):** `actual_delivery_date < promised_date` -> counted On-Time (`is_on_time = 1`) and tracked separately under `Early` (`is_early = 1`).
2. **Missing Delivery Dates:** Split cleanly into `OPEN_IN_TRANSIT` (`38` lines, `promised_date >= 2026-10-31`, excluded from historical OTIF) vs. `OVERDUE_MISSING` (`58` lines, counted as SLA failures `is_otif = 0` and logged in `dq_exceptions.csv`).
3. **Partial & Split Shipments:** `208` multi-installment split PO lines rolled up via `SUM(received_qty)` and `MAX(receipt_date)`; `324` short-shipped lines marked `is_in_full = 0, is_otif = 0`.
4. **Data-Quality Quarantine:** `45` exact duplicates removed; `34` invalid records (negative/zero qty, invalid keys, delivery before order date) quarantined; `2,169` non-ISO dates and `512` dirty vendor names standardized.
