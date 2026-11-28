-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 05_verification_5_suppliers.sql
-- Purpose: Reconcile On-Time, In-Full, OTIF, Fill Rate, and Composite Score
--          for 5 benchmark suppliers covering all edge cases:
--            SUP-001: Apex Precision Metals (Platinum + Early Deliveries)
--            SUP-005: NovaPack Logistics (Gold + Split Multi-Installments)
--            SUP-009: Vanguard Microelectronics (High OT%, Low IF% Shortfalls)
--            SUP-014: Horizon Freight & Supply (Late + Missing Overdue Dates)
--            SUP-018: Summit Industrial Corp (At-Risk Benchmark)
-- =============================================================================

-- 1. Summary Verification Scorecard for the 5 Benchmark Suppliers
SELECT
    supplier_rank,
    supplier_code,
    supplier_name,
    due_po_lines,
    completed_po_lines,
    overdue_missing_lines,
    open_lines,
    cancelled_lines,
    on_time_lines,
    in_full_lines,
    otif_lines,
    early_lines,
    partial_or_split_lines,
    on_time_pct,
    in_full_pct,
    otif_pct,
    fill_rate_pct,
    composite_score,
    performance_tier
FROM VW_SUPPLIER_SCORECARD
WHERE supplier_code IN ('SUP-001', 'SUP-005', 'SUP-009', 'SUP-014', 'SUP-018')
ORDER BY supplier_rank;

-- 2. PO-Line Level Audit Sample for Manual Hand-Check Verification
SELECT
    s.supplier_code,
    f.po_number,
    f.po_line_number,
    f.po_status,
    f.order_date,
    f.promised_date,
    f.actual_delivery_date,
    f.ordered_qty,
    f.delivered_qty,
    f.shipment_count,
    f.delivery_variance_days,
    f.is_on_time,
    f.is_in_full,
    f.is_otif,
    f.delivery_timing_bucket
FROM FACT_PO_LINES f
JOIN DIM_SUPPLIER s ON f.supplier_id = s.supplier_id
WHERE s.supplier_code IN ('SUP-001', 'SUP-005', 'SUP-009', 'SUP-014', 'SUP-018')
  AND (
      f.po_status = 'OVERDUE_MISSING'
      OR f.is_split_shipment = 1
      OR f.is_short_shipped = 1
      OR f.is_early = 1
  )
ORDER BY s.supplier_code, f.promised_date, f.po_number, f.po_line_number
FETCH FIRST 50 ROWS ONLY;
