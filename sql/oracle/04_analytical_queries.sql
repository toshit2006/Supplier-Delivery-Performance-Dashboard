-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 04_analytical_queries.sql
-- Purpose: Business intelligence SQL queries for procurement operations.
-- =============================================================================

-- Q1. Overall Executive KPI Summary (Due PO Lines)
SELECT
    COUNT(*)                                                                  AS due_po_lines,
    SUM(is_on_time)                                                           AS on_time_lines,
    SUM(is_in_full)                                                           AS in_full_lines,
    SUM(is_otif)                                                              AS otif_lines,
    ROUND(AVG(is_on_time) * 100, 2)                                           AS on_time_pct,
    ROUND(AVG(is_in_full) * 100, 2)                                           AS in_full_pct,
    ROUND(AVG(is_otif) * 100, 2)                                              AS otif_pct,
    ROUND(SUM(delivered_qty) / NULLIF(SUM(ordered_qty), 0) * 100, 2)          AS fill_rate_pct,
    ROUND(SUM(order_value), 2)                                                AS total_due_value,
    ROUND(SUM(CASE WHEN is_otif = 0 THEN order_value ELSE 0 END), 2)          AS at_risk_value
FROM FACT_PO_LINES
WHERE is_due_for_otif = 1;

-- Q2. Full Supplier Scorecard Ranking (Top to Bottom)
SELECT
    supplier_rank,
    supplier_code,
    supplier_name,
    supplier_tier,
    performance_tier,
    due_po_lines,
    on_time_pct,
    in_full_pct,
    otif_pct,
    fill_rate_pct,
    contract_sla_otif_pct,
    sla_gap_pct,
    composite_score,
    at_risk_value
FROM VW_SUPPLIER_SCORECARD
ORDER BY supplier_rank, supplier_code;

-- Q3. Top 5 Best & Bottom 5 Worst Performing Suppliers
SELECT 'TOP_5' AS cohort, supplier_rank, supplier_code, supplier_name, otif_pct, composite_score, performance_tier
FROM VW_SUPPLIER_SCORECARD
WHERE supplier_rank <= 5
UNION ALL
SELECT 'BOTTOM_5' AS cohort, supplier_rank, supplier_code, supplier_name, otif_pct, composite_score, performance_tier
FROM (
    SELECT * FROM VW_SUPPLIER_SCORECARD ORDER BY supplier_rank DESC
)
WHERE ROWNUM <= 5;

-- Q4. Key Test Case Breakdown: Early Deliveries, Partial/Split Shipments, Missing Overdue Dates
SELECT
    delivery_timing_bucket,
    COUNT(*)                        AS po_line_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct,
    SUM(is_partial_shipment)        AS partial_or_split_count,
    ROUND(SUM(order_value), 2)      AS order_value
FROM FACT_PO_LINES
GROUP BY delivery_timing_bucket
ORDER BY po_line_count DESC;

-- Q5. Impact of Split & Short Shipments on OTIF
SELECT
    CASE
        WHEN is_split_shipment = 0 AND is_short_shipped = 0 THEN 'Single Full Shipment'
        WHEN is_split_shipment = 1 AND is_short_shipped = 0 THEN 'Split Shipments (Full Qty)'
        WHEN is_split_shipment = 0 AND is_short_shipped = 1 THEN 'Single Short Shipment'
        ELSE 'Split + Short Shipment'
    END AS shipment_pattern,
    COUNT(*)                         AS completed_lines,
    ROUND(AVG(is_on_time) * 100, 2)  AS on_time_pct,
    ROUND(AVG(is_in_full) * 100, 2)  AS in_full_pct,
    ROUND(AVG(is_otif) * 100, 2)     AS otif_pct,
    ROUND(SUM(order_value), 2)       AS order_value
FROM FACT_PO_LINES
WHERE po_status = 'COMPLETED'
GROUP BY
    CASE
        WHEN is_split_shipment = 0 AND is_short_shipped = 0 THEN 'Single Full Shipment'
        WHEN is_split_shipment = 1 AND is_short_shipped = 0 THEN 'Split Shipments (Full Qty)'
        WHEN is_split_shipment = 0 AND is_short_shipped = 1 THEN 'Single Short Shipment'
        ELSE 'Split + Short Shipment'
    END
ORDER BY completed_lines DESC;

-- Q6. Monthly OTIF & Rolling 3-Month Trend
SELECT * FROM VW_MONTHLY_OTIF_TREND ORDER BY year_month;

-- Q7. Category x Warehouse Bottleneck Analysis
SELECT
    category,
    warehouse_code,
    due_po_lines,
    otif_pct,
    at_risk_value,
    RANK() OVER (PARTITION BY category ORDER BY otif_pct ASC) AS worst_wh_rank_in_category
FROM VW_CATEGORY_WAREHOUSE_OTIF
ORDER BY otif_pct ASC;
