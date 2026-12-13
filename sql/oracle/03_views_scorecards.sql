-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 03_views_scorecards.sql
-- Purpose: Oracle analytical views for Power BI consumption, Supplier
--          Scorecards with DENSE_RANK(), Monthly Rolling OTIF, and Exceptions.
-- =============================================================================

-- 1. Enriched PO Line View (Power BI / Reporting Layer)
CREATE OR REPLACE VIEW VW_PO_DELIVERY_PERFORMANCE AS
SELECT
    f.po_line_key,
    f.po_number,
    f.po_line_number,
    s.supplier_code,
    s.supplier_name,
    s.supplier_tier,
    s.region                      AS supplier_region,
    s.country                     AS supplier_country,
    s.contract_sla_otif_pct,
    p.sku_code,
    p.product_name,
    p.category,
    p.sub_category,
    w.warehouse_code,
    w.warehouse_name,
    w.region                      AS warehouse_region,
    d.year_num,
    d.quarter_num,
    d.year_month,
    f.order_date,
    f.promised_date,
    f.actual_delivery_date,
    f.ordered_qty,
    f.delivered_qty,
    (f.ordered_qty - f.delivered_qty) AS qty_shortfall,
    f.unit_price,
    f.order_value,
    f.delivered_value,
    f.po_status,
    f.shipment_count,
    f.is_split_shipment,
    f.is_short_shipped,
    f.is_partial_shipment,
    f.is_due_for_otif,
    f.is_on_time,
    f.is_in_full,
    f.is_otif,
    f.is_early,
    f.is_late,
    f.delivery_variance_days,
    f.actual_lead_time_days,
    f.delivery_timing_bucket
FROM FACT_PO_LINES f
JOIN DIM_SUPPLIER  s ON f.supplier_id       = s.supplier_id
JOIN DIM_PRODUCT   p ON f.product_id        = p.product_id
JOIN DIM_WAREHOUSE w ON f.warehouse_id      = w.warehouse_id
JOIN DIM_DATE      d ON f.promised_date_key = d.date_key;

-- 2. Supplier Scorecard & Ranking View
-- Formula: Composite Score = 0.50*OTIF% + 0.25*OnTime% + 0.15*InFull% + 0.10*LEAST(100, FillRate%)
CREATE OR REPLACE VIEW VW_SUPPLIER_SCORECARD AS
WITH base_metrics AS (
    SELECT
        s.supplier_id,
        s.supplier_code,
        s.supplier_name,
        s.supplier_tier,
        s.region,
        s.country,
        s.contract_sla_otif_pct,
        s.lead_time_target_days,
        COUNT(*)                                                                  AS total_po_lines,
        SUM(f.is_due_for_otif)                                                    AS due_po_lines,
        SUM(CASE WHEN f.po_status = 'COMPLETED'       THEN 1 ELSE 0 END)          AS completed_po_lines,
        SUM(CASE WHEN f.po_status = 'OVERDUE_MISSING' THEN 1 ELSE 0 END)          AS overdue_missing_lines,
        SUM(CASE WHEN f.po_status = 'OPEN_IN_TRANSIT' THEN 1 ELSE 0 END)          AS open_lines,
        SUM(CASE WHEN f.po_status = 'CANCELLED'       THEN 1 ELSE 0 END)          AS cancelled_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN NVL(f.is_on_time, 0) ELSE 0 END) AS on_time_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN NVL(f.is_in_full, 0) ELSE 0 END) AS in_full_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN NVL(f.is_otif, 0)    ELSE 0 END) AS otif_lines,
        SUM(CASE WHEN f.po_status = 'COMPLETED' THEN f.is_early ELSE 0 END)       AS early_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.is_late  ELSE 0 END)           AS late_lines,
        SUM(CASE WHEN f.po_status = 'COMPLETED' THEN f.is_split_shipment ELSE 0 END)   AS split_shipment_lines,
        SUM(CASE WHEN f.po_status = 'COMPLETED' THEN f.is_short_shipped  ELSE 0 END)   AS short_shipped_lines,
        SUM(CASE WHEN f.po_status = 'COMPLETED' THEN f.is_partial_shipment ELSE 0 END) AS partial_or_split_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.ordered_qty   ELSE 0 END)      AS total_ordered_qty,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.delivered_qty ELSE 0 END)      AS total_delivered_qty,
        ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.order_value ELSE 0 END), 2)     AS total_order_value,
        ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.delivered_value ELSE 0 END), 2) AS delivered_value,
        ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 AND f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value,
        ROUND(NVL(AVG(CASE WHEN f.po_status = 'COMPLETED' THEN f.delivery_variance_days END), 0), 2) AS avg_variance_days,
        ROUND(NVL(AVG(CASE WHEN f.po_status = 'COMPLETED' AND f.is_late = 1 THEN f.delivery_variance_days END), 0), 2) AS avg_delay_days_when_late,
        ROUND(NVL(AVG(CASE WHEN f.po_status = 'COMPLETED' THEN f.actual_lead_time_days END), 0), 2)  AS avg_actual_lead_time_days
    FROM DIM_SUPPLIER s
    LEFT JOIN FACT_PO_LINES f ON s.supplier_id = f.supplier_id
    GROUP BY
        s.supplier_id, s.supplier_code, s.supplier_name, s.supplier_tier,
        s.region, s.country, s.contract_sla_otif_pct, s.lead_time_target_days
),
pct_calc AS (
    SELECT
        b.*,
        ROUND(NVL(b.on_time_lines / NULLIF(b.due_po_lines, 0) * 100, 0), 2)          AS on_time_pct,
        ROUND(NVL(b.in_full_lines / NULLIF(b.due_po_lines, 0) * 100, 0), 2)          AS in_full_pct,
        ROUND(NVL(b.otif_lines    / NULLIF(b.due_po_lines, 0) * 100, 0), 2)          AS otif_pct,
        ROUND(NVL(b.total_delivered_qty / NULLIF(b.total_ordered_qty, 0) * 100, 0), 2) AS fill_rate_pct,
        ROUND(NVL(b.early_lines   / NULLIF(b.completed_po_lines, 0) * 100, 0), 2)    AS early_pct,
        ROUND(NVL(b.late_lines    / NULLIF(b.due_po_lines, 0) * 100, 0), 2)          AS late_pct
    FROM base_metrics b
),
scored AS (
    SELECT
        p.*,
        ROUND(p.otif_pct - p.contract_sla_otif_pct, 2) AS sla_gap_pct,
        ROUND(
            0.50 * p.otif_pct
          + 0.25 * p.on_time_pct
          + 0.15 * p.in_full_pct
          + 0.10 * LEAST(100, p.fill_rate_pct),
          2
        ) AS composite_score
    FROM pct_calc p
)
SELECT
    DENSE_RANK() OVER (
        ORDER BY composite_score DESC, otif_pct DESC, total_order_value DESC
    ) AS supplier_rank,
    s.*,
    CASE
        WHEN s.composite_score >= 90 THEN 'Platinum'
        WHEN s.composite_score >= 80 THEN 'Gold'
        WHEN s.composite_score >= 65 THEN 'Silver'
        ELSE 'At-Risk'
    END AS performance_tier
FROM scored s;

-- 3. Monthly Delivery Trend with 3-Month Rolling OTIF Window Function
CREATE OR REPLACE VIEW VW_MONTHLY_OTIF_TREND AS
WITH monthly AS (
    SELECT
        d.year_month,
        COUNT(*) AS due_po_lines,
        SUM(f.is_on_time) AS on_time_lines,
        SUM(f.is_in_full) AS in_full_lines,
        SUM(f.is_otif)    AS otif_lines,
        ROUND(AVG(f.is_on_time) * 100, 2) AS on_time_pct,
        ROUND(AVG(f.is_in_full) * 100, 2) AS in_full_pct,
        ROUND(AVG(f.is_otif)    * 100, 2) AS otif_pct,
        ROUND(SUM(f.order_value), 2)      AS total_order_value,
        ROUND(SUM(CASE WHEN f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value
    FROM FACT_PO_LINES f
    JOIN DIM_DATE d ON f.promised_date_key = d.date_key
    WHERE f.is_due_for_otif = 1
    GROUP BY d.year_month
)
SELECT
    m.*,
    ROUND(
        AVG(m.otif_pct) OVER (
            ORDER BY m.year_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ), 2
    ) AS rolling_3m_otif_pct,
    ROUND(
        m.otif_pct - LAG(m.otif_pct) OVER (ORDER BY m.year_month),
        2
    ) AS mom_otif_delta_pp
FROM monthly m
ORDER BY m.year_month;

-- 4. Category & Warehouse OTIF Matrix View
CREATE OR REPLACE VIEW VW_CATEGORY_WAREHOUSE_OTIF AS
SELECT
    p.category,
    w.warehouse_code,
    w.warehouse_name,
    w.region AS warehouse_region,
    COUNT(*) AS due_po_lines,
    ROUND(AVG(f.is_on_time) * 100, 2) AS on_time_pct,
    ROUND(AVG(f.is_in_full) * 100, 2) AS in_full_pct,
    ROUND(AVG(f.is_otif)    * 100, 2) AS otif_pct,
    ROUND(SUM(f.order_value), 2)      AS total_order_value,
    ROUND(SUM(CASE WHEN f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value
FROM FACT_PO_LINES f
JOIN DIM_PRODUCT   p ON f.product_id   = p.product_id
JOIN DIM_WAREHOUSE w ON f.warehouse_id = w.warehouse_id
WHERE f.is_due_for_otif = 1
GROUP BY p.category, w.warehouse_code, w.warehouse_name, w.region;

-- 5. Exceptions View (Missing Overdue, Partial/Split Shipments, Very Early Deliveries)
CREATE OR REPLACE VIEW VW_DELIVERY_EXCEPTIONS AS
SELECT
    f.po_number,
    f.po_line_number,
    s.supplier_code,
    s.supplier_name,
    p.category,
    w.warehouse_code,
    f.po_status,
    f.promised_date,
    f.actual_delivery_date,
    f.ordered_qty,
    f.delivered_qty,
    f.shipment_count,
    f.delivery_variance_days,
    f.order_value,
    CASE
        WHEN f.po_status = 'OVERDUE_MISSING' THEN 'Missing Receipt Past Promised Date'
        WHEN f.is_short_shipped = 1 AND f.is_late = 1 THEN 'Late + Short-Shipped'
        WHEN f.is_short_shipped = 1 THEN 'Partial Quantity Shortfall'
        WHEN f.is_split_shipment = 1 THEN 'Multi-Installment Split Delivery'
        WHEN f.is_early = 1 THEN 'Early Delivery'
        WHEN f.is_late = 1 THEN 'Late Delivery'
        ELSE 'Normal'
    END AS exception_type
FROM FACT_PO_LINES f
JOIN DIM_SUPPLIER  s ON f.supplier_id  = s.supplier_id
JOIN DIM_PRODUCT   p ON f.product_id   = p.product_id
JOIN DIM_WAREHOUSE w ON f.warehouse_id = w.warehouse_id
WHERE f.po_status = 'OVERDUE_MISSING'
   OR f.is_partial_shipment = 1
   OR f.is_early = 1
   OR f.is_late = 1;
