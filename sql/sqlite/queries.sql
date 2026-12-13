-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: sql/sqlite/queries.sql
-- Purpose: 7 analytical SQL queries using JOIN, GROUP BY, CASE, DENSE_RANK,
--          and LAG window functions (Oracle differences noted per query).
-- =============================================================================

-- Q1_executive_kpis: Overall Portfolio OT%, IF%, OTIF%, Fill Rate%, and Spend at Risk
-- Oracle diff: Use NULLIF(SUM(ordered_qty), 0) & NVL(..., 0)
SELECT
    COUNT(*) AS due_po_lines,
    SUM(is_on_time) AS on_time_lines,
    SUM(is_in_full) AS in_full_lines,
    SUM(is_otif) AS otif_lines,
    ROUND(AVG(is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND(AVG(is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(is_otif) * 100.0, 2) AS otif_pct,
    ROUND(CAST(SUM(delivered_qty) AS REAL) / NULLIF(SUM(ordered_qty), 0) * 100.0, 2) AS fill_rate_pct,
    ROUND(SUM(order_value), 2) AS total_due_value,
    ROUND(SUM(CASE WHEN is_otif = 0 THEN order_value ELSE 0 END), 2) AS at_risk_value
FROM FACT_PO_LINES
WHERE is_due_for_otif = 1;

-- Q2_supplier_scorecard: Full Supplier Ranking with DENSE_RANK and Composite Score
-- Oracle diff: Replace MIN(100.0, x) with LEAST(100, x) and COALESCE with NVL
WITH base_metrics AS (
    SELECT
        s.supplier_id,
        s.supplier_code,
        s.supplier_name,
        s.supplier_tier,
        s.region,
        s.contract_sla_otif_pct,
        SUM(f.is_due_for_otif) AS due_po_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_on_time, 0) ELSE 0 END) AS on_time_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_in_full, 0) ELSE 0 END) AS in_full_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_otif, 0) ELSE 0 END) AS otif_lines,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.ordered_qty ELSE 0 END) AS total_ordered_qty,
        SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.delivered_qty ELSE 0 END) AS total_delivered_qty,
        ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.order_value ELSE 0 END), 2) AS total_order_value,
        ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 AND f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value
    FROM DIM_SUPPLIER s
    LEFT JOIN FACT_PO_LINES f ON s.supplier_id = f.supplier_id
    GROUP BY s.supplier_id, s.supplier_code, s.supplier_name, s.supplier_tier, s.region, s.contract_sla_otif_pct
),
pct AS (
    SELECT
        *,
        ROUND(COALESCE(CAST(on_time_lines AS REAL) / NULLIF(due_po_lines, 0) * 100.0, 0), 2) AS on_time_pct,
        ROUND(COALESCE(CAST(in_full_lines AS REAL) / NULLIF(due_po_lines, 0) * 100.0, 0), 2) AS in_full_pct,
        ROUND(COALESCE(CAST(otif_lines AS REAL) / NULLIF(due_po_lines, 0) * 100.0, 0), 2) AS otif_pct,
        ROUND(COALESCE(CAST(total_delivered_qty AS REAL) / NULLIF(total_ordered_qty, 0) * 100.0, 0), 2) AS fill_rate_pct
    FROM base_metrics
),
scored AS (
    SELECT
        *,
        ROUND(0.50 * otif_pct + 0.25 * on_time_pct + 0.15 * in_full_pct + 0.10 * MIN(100.0, fill_rate_pct), 2) AS composite_score
    FROM pct
)
SELECT
    DENSE_RANK() OVER (ORDER BY composite_score DESC, otif_pct DESC, total_order_value DESC) AS supplier_rank,
    supplier_code,
    supplier_name,
    supplier_tier,
    region,
    due_po_lines,
    on_time_pct,
    in_full_pct,
    otif_pct,
    fill_rate_pct,
    composite_score,
    CASE
        WHEN composite_score >= 90 THEN 'Platinum'
        WHEN composite_score >= 80 THEN 'Gold'
        WHEN composite_score >= 65 THEN 'Silver'
        ELSE 'At-Risk'
    END AS performance_tier,
    at_risk_value
FROM scored
ORDER BY supplier_rank, supplier_code;

-- Q3_monthly_trend_with_lag: Monthly OTIF, 3M Rolling Average & MoM Delta using LAG()
WITH monthly AS (
    SELECT
        d.year_month,
        COUNT(*) AS due_po_lines,
        ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
        ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct,
        ROUND(SUM(f.order_value), 2) AS order_value
    FROM FACT_PO_LINES f
    JOIN DIM_DATE d ON f.promised_date_key = d.date_key
    WHERE f.is_due_for_otif = 1 AND d.year_month <= '2026-10'
    GROUP BY d.year_month
)
SELECT
    year_month,
    due_po_lines,
    on_time_pct,
    otif_pct,
    ROUND(AVG(otif_pct) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_otif_pct,
    ROUND(otif_pct - LAG(otif_pct) OVER (ORDER BY year_month), 2) AS mom_otif_delta_pp,
    order_value
FROM monthly
ORDER BY year_month;

-- Q4_region_performance: Regional Supplier Delivery Scorecard
SELECT
    s.region AS supplier_region,
    COUNT(DISTINCT s.supplier_id) AS supplier_count,
    COUNT(*) AS due_po_lines,
    ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND(AVG(f.is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct,
    ROUND(SUM(f.order_value), 2) AS total_order_value,
    ROUND(SUM(CASE WHEN f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value
FROM FACT_PO_LINES f
JOIN DIM_SUPPLIER s ON f.supplier_id = s.supplier_id
WHERE f.is_due_for_otif = 1
GROUP BY s.region
ORDER BY otif_pct DESC;

-- Q5_category_warehouse_bottlenecks: Category x Warehouse Performance Matrix
SELECT
    p.category,
    w.warehouse_code,
    w.warehouse_name,
    COUNT(*) AS due_po_lines,
    ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND(AVG(f.is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct,
    ROUND(SUM(CASE WHEN f.is_otif = 0 THEN f.order_value ELSE 0 END), 2) AS at_risk_value
FROM FACT_PO_LINES f
JOIN DIM_PRODUCT p ON f.product_id = p.product_id
JOIN DIM_WAREHOUSE w ON f.warehouse_id = w.warehouse_id
WHERE f.is_due_for_otif = 1
GROUP BY p.category, w.warehouse_code, w.warehouse_name
ORDER BY otif_pct ASC;

-- Q6_test_case_buckets: Early, Missing Overdue, Open, Cancelled & Late Buckets
SELECT
    delivery_timing_bucket,
    COUNT(*) AS po_line_count,
    SUM(is_partial_shipment) AS partial_or_split_count,
    ROUND(SUM(order_value), 2) AS order_value
FROM FACT_PO_LINES
GROUP BY delivery_timing_bucket
ORDER BY po_line_count DESC;

-- Q7_split_and_partial_impact: Impact of Split & Short Shipments on OTIF
SELECT
    CASE
        WHEN is_split_shipment = 0 AND is_short_shipped = 0 THEN 'Single Full Shipment'
        WHEN is_split_shipment = 1 AND is_short_shipped = 0 THEN 'Split Shipments (Full Qty)'
        WHEN is_split_shipment = 0 AND is_short_shipped = 1 THEN 'Single Short Shipment'
        ELSE 'Split + Short Shipment'
    END AS shipment_pattern,
    COUNT(*) AS completed_lines,
    ROUND(AVG(is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND(AVG(is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(is_otif) * 100.0, 2) AS otif_pct,
    ROUND(SUM(order_value), 2) AS order_value
FROM FACT_PO_LINES
WHERE po_status = 'COMPLETED'
GROUP BY shipment_pattern
ORDER BY completed_lines DESC;
