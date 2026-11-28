# Data-Quality Audit & Reconciliation Report

## 1. Executive Summary
The raw Procurement Purchase Order feed (`data/raw/purchase_orders_raw.csv`) contained **2,653 receipt-level records** spanning `2025-05-01` to `2026-10-31`. Automated validation in `src/clean_and_score.py` (and mirrored in `sql/oracle/02_load_staging_and_merge.sql`) removed exact duplicates, quarantined schema/domain violations, standardized heterogeneous date strings and vendor names, and rolled up split installments into **2,306 clean Purchase Order Lines**.

---

## 2. End-to-End Row Reconciliation

| Pipeline Stage | Record Count | Notes |
| :--- | ---: | :--- |
| **Raw receipt rows ingested** | **2,653** | Source: `data/raw/purchase_orders_raw.csv` |
| Exact duplicate rows removed | -45 | Identical `(po_number, po_line_number, installment_no, qty, dates)` |
| Quarantined: Invalid master key | -8 | Missing or unmapped `supplier_code` (`SUP-999`) or `sku_code` (`SKU-999`) |
| Quarantined: Invalid quantity or price | -14 | `ordered_qty <= 0` or `received_qty < 0` |
| Quarantined: Chronological date error | -12 | `actual_delivery_date < order_date` |
| **Valid receipt rows retained** | **2,574** | `2,653 - 45 - 34 = 2,574` (100% reconciled) |
| **Clean PO lines (Fact grain)** | **2,306** | Multi-installment split receipts rolled up to PO-Line grain |

### PO-Line Status Breakdown (Sum = 2,306)
| PO Line Status | PO Line Count | Share (%) | OTIF Inclusion |
| :--- | ---: | ---: | :--- |
| `COMPLETED` | 2,145 | 93.02% | Included (`is_due_for_otif = 1`) |
| `OVERDUE_MISSING` | 58 | 2.52% | Included as SLA Fail (`is_otif = 0`) + Logged in DQ Exceptions |
| `OPEN_IN_TRANSIT` | 38 | 1.65% | Excluded (`promised_date >= 2026-10-31`) |
| `CANCELLED` | 65 | 2.82% | Excluded from OTIF; tracked in Cancellation Rate |
| **Total PO Lines** | **2,306** | **100.00%** | **2,203 Due PO Lines evaluated in OTIF** |

---

## 3. Standardization & Cleaning Actions Applied
1. **Heterogeneous Date Formats Standardized (`2,169` field values fixed):** Converted `DD/MM/YYYY`, `MM-DD-YYYY`, and `DD-Mon-YYYY` strings into ISO `YYYY-MM-DD` dates (`DIM_DATE` integer surrogate keys `YYYYMMDD`).
2. **Supplier Name Canonicalization (`512` receipt rows fixed):** Trimmed leading/trailing whitespace and normalized uppercase/lowercase variations against `DIM_SUPPLIER`.
3. **Split-Shipment Rollup (`208` PO lines):** Aggregated 2- and 3-installment deliveries into PO-Line grain (`SUM(received_qty)`, `MAX(actual_delivery_date)`), preserving installment detail in `FACT_SHIPMENT_RECEIPTS`.

---

## 4. Key Test-Case Verification Audit

| Test Case | Observed Count | Handling & Verification Outcome |
| :--- | ---: | :--- |
| **Early Deliveries** | **262 PO lines** | `delivery_variance_days < 0`. Counted On-Time (`is_on_time = 1`) and tagged `delivery_timing_bucket = 'Early'`. |
| **Missing Delivery Dates (Open)** | **38 PO lines** | `actual_delivery_date IS NULL` and `promised_date >= 2026-10-31`. Excluded from historical OTIF (`OPEN_IN_TRANSIT`). |
| **Missing Delivery Dates (Overdue)** | **58 PO lines** | `actual_delivery_date IS NULL` and `promised_date < 2026-10-31`. Counted as failed SLA (`is_otif = 0`) and flagged in `dq_exceptions.csv`. |
| **Partial / Short Shipments** | **324 PO lines** | `delivered_qty < ordered_qty` (`289` single short + `35` split short). Correctly flagged `is_in_full = 0`, `is_otif = 0`. |
| **Split Full Shipments** | **173 PO lines** | 2–3 installments summing to `>= ordered_qty`. Evaluated against `MAX(receipt_date) <= promised_date` (`84.39%` OTIF). |
| **Quarantined Hard Rejects** | **34 rows** | Exported to `data/cleaned/dq_exceptions.csv` and Oracle `ETL_DATA_QUALITY_LOG` (`137` total exception log rows incl. 45 dedups + 58 overdue missing flags). |
