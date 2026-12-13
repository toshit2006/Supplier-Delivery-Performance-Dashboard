# Project Synopsis & Software Requirements Specification (SRS)

## Part A: Problem Statement, Objectives & Business Questions

### Problem Statement
Manufacturing and distribution procurement teams lack unified visibility into inbound supplier delivery performance because Purchase Order (PO) receipts reside in inconsistent spreadsheets containing duplicate entries, heterogeneous date formats, split deliveries, partial quantities, and unclosed overdue POs. Relying solely on delivery-date checks hides chronic partial short-shipments and prevents objective SLA governance. This project delivers an automated Python, Oracle SQL, and Power BI pipeline that computes On-Time In-Full (OTIF) metrics and ranks suppliers using a transparent Composite Performance Scorecard.

### 4 Measurable Objectives
1. **Data Standardization & Audit:** Clean and reconcile 100% of raw receipt records (`2,653` rows -> `2,306` PO lines), logging every deduplication, format fix, and quarantined anomaly in `data_quality_log.csv`.
2. **Edge-Case Accuracy:** Accurately classify and score Early deliveries (`262` lines), Missing delivery dates (`38` Open vs. `58` Overdue SLA failures), and Partial/Split shipments (`208` split + `324` short lines).
3. **SQL & Python Parity:** Implement a Kimball Star Schema (`FACT_PO_LINES` + 4 conformed dimensions) with analytical SQL views (`DENSE_RANK`, `LAG`) matching Python KPIs within `0.02` points across all `20` suppliers and `5` benchmark vendors.
4. **Decision-Ready BI:** Deliver a 3-page interactive dashboard and documented Composite Score ranking (`0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*Capped Fill Rate%`) highlighting spend at risk.

### 5 Business Questions Answered
1. What is the overall portfolio OTIF %, On-Time %, In-Full %, Fill Rate %, and Order Value at Risk?
2. Which suppliers rank in the Top 5 (Platinum) vs. Bottom 4 (At-Risk), and how much spend is exposed per tier?
3. Which suppliers look strong on On-Time % while failing In-Full % due to partial short-shipments?
4. How has monthly OTIF % evolved over 18 months (including 3-month rolling average and month-over-month `LAG` delta)?
5. Which Product Categories, Warehouses, and Regions drive the highest non-OTIF risk, and how do early/overdue/split exceptions impact operations?

---

## Part B: One-Page Project Synopsis

- **Project Title:** Supplier Delivery Performance Dashboard (Project No. 26)
- **Domain:** Operations, IT and Supply Chain
- **Scope (In-Scope):** 18-month Purchase Order lifecycle (`2025-05-01` to `2026-10-31`), `20` suppliers, `40` SKUs across `5` categories, `4` warehouses, receipt-to-PO-line aggregation, OTIF & Composite Scoring, Star Schema SQL warehouse, automated parity tests, interactive dashboard, and executive reporting.
- **Scope (Out-of-Scope):** Real-time ERP webhook ingestion, automated supplier invoice payment processing, and live carrier GPS telemetry.
- **Data Source:** Deterministic synthetic Purchase Order & Receipt CSV feed (`data/raw/purchase_orders_raw.csv`, `seed=42`) engineered with real-world anomalies.
- **Tools & Stack:** Python 3.15 (`pandas`, `matplotlib`, `seaborn`, `pytest`, `openpyxl`, `reportlab`, `python-docx`), Oracle SQL (`19c/21c/26ai` DDL, `INSERT`, `MERGE`, Views, `DENSE_RANK`, `LAG`), SQLite (local SQL-parity engine), Power BI (`DAX`, `Power Query M`, JSON Theme), Git & GitHub.
- **Deliverables:** Star Schema ER diagram, cleaned CSVs, DQ logs, Python ETL & executed notebook, Oracle & SQLite SQL scripts, Power BI assets + interactive HTML dashboard, Excel workbook, PDF/Word reports, test suite, and MP4 walkthrough demo video.
- **Expected Outcome:** Complete transparency over `67.86%` portfolio OTIF and `$5,244,369.55` spend at risk, enabling immediate spend reallocation from At-Risk vendors (`33.7%–39.5%` OTIF) to Platinum suppliers (`86.7%–97.1%` OTIF).

### 6-Week Execution Plan
| Week | Phase | Key Activities |
| :---: | :--- | :--- |
| **Week 1** | Discovery & Data Design | Define KPIs, OTIF edge-case rules, and Star-Schema model; generate/inspect raw PO dataset |
| **Week 2** | Python Cleaning Pipeline | Build `clean_and_score.py`, deduplication, date standardization, quarantine & `data_quality_log.csv` |
| **Week 3** | Oracle & SQLite Warehouse | Author Star Schema DDL, `INSERT`/staging `MERGE`, analytical views, `DENSE_RANK` & `LAG` queries |
| **Week 4** | Verification & Testing | Write `pytest` parity suite, verify 5 benchmark suppliers, export `reports/test_results.csv` & `kpis.json` |
| **Week 5** | Dashboard & Visuals | Build Power BI DAX measures, Power Query M, theme JSON, interactive HTML dashboard & PNG charts |
| **Week 6** | Documentation & Packaging | Compile final PDF/DOCX reports, Excel Master Workbook, README, walkthrough demo MP4, and GitHub push |

---

## Part C: Software Requirements Specification (SRS)

### 1. Introduction & Overall Description
- **Target Users:** Procurement Managers, Vendor Quality Analysts, Supply Chain Planners, Warehouse Receiving Supervisors.
- **Assumptions:** Analysis cutoff is `2026-10-31`; open PO lines with `promised_date >= 2026-10-31` are in-transit and excluded from historical OTIF; cancelled PO lines are tracked separately; early arrivals satisfy On-Time SLA (`actual_date <= promised_date`) while flagged separately.
- **Constraints:** Raw CSV source files remain immutable; Oracle SQL scripts are verified locally via SQLite parity engine because Oracle Server & Power BI Desktop binaries are not installed on the build host.

### 2. Functional Requirements
| ID | Requirement | Priority |
| :--- | :--- | :---: |
| **FR1** | Ingest raw PO receipt CSV and remove exact duplicate receipt records without altering `data/raw/`. | High |
| **FR2** | Standardize mixed date formats (`DD/MM/YYYY`, `MM-DD-YYYY`, `DD-Mon-YYYY`) to ISO `YYYY-MM-DD` and canonicalize vendor names. | High |
| **FR3** | Quarantine invalid master keys, negative/zero quantities, and impossible dates (`delivery < order`), recording counts in `data_quality_log.csv`. | High |
| **FR4** | Roll up multi-installment split shipments to `(po_number, po_line_number)` grain (`SUM(received_qty)`, `MAX(actual_delivery_date)`). | High |
| **FR5** | Flag Early deliveries (`is_early=1, is_on_time=1`), Overdue Missing (`is_otif=0`), Open In-Transit (`is_due_for_otif=0`), and Partial/Short (`is_in_full=0`). | High |
| **FR6** | Compute supplier OT%, IF%, OTIF%, Fill Rate%, Composite Score, Tier, and deterministic `DENSE_RANK`. | High |
| **FR7** | Load cleaned Star Schema into SQLite/Oracle, run 7 analytical queries, and verify exact Python-to-SQL parity. | High |
| **FR8** | Provide multi-page dashboard views with slicers (`Region`, `Tier`, `Category`, `Warehouse`, `Month`) and PO drill-down. | Medium |

### 3. Non-Functional Requirements
| ID | Requirement | Measurement / Verification |
| :--- | :--- | :--- |
| **NFR1** | **Deterministic Reproducibility** | Fixed `SEED = 42` produces identical row counts (`2,653` raw -> `2,306` PO lines) across runs. |
| **NFR2** | **Mathematical Parity** | `abs(Python_Score - SQL_Score) <= 0.02` across all `20` suppliers verified by `pytest`. |
| **NFR3** | **Referential Integrity** | `100%` of `FACT_PO_LINES` foreign keys resolve cleanly in `DIM_SUPPLIER`, `DIM_PRODUCT`, `DIM_WAREHOUSE`, and `DIM_DATE`. |
| **NFR4** | **Execution Speed** | End-to-end cleaning, SQL parity, and tests execute in `< 10` seconds locally. |
| **NFR5** | **Portal Compatibility** | Final submission outputs packaged strictly as `.csv`, `.xlsx`, `.pdf`, `.docx` (`<= 20` files, `< 100 MB`). |

### 4. Data & Acceptance Criteria
- **Data Requirements:** Non-null surrogate PKs, positive `ordered_qty > 0`, non-negative `delivered_qty >= 0`, valid status enum (`COMPLETED`, `OVERDUE_MISSING`, `OPEN_IN_TRANSIT`, `CANCELLED`).
- **Acceptance Criteria:** OTIF rate per supplier verified accurate; 5 benchmark suppliers audited (`SUP-001`, `SUP-005`, `SUP-009`, `SUP-014`, `SUP-018`); Composite Score formula documented identically across Python, SQL, and Power BI DAX; `pytest` passes 100%.
