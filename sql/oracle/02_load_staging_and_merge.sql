-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 02_load_staging_and_merge.sql
-- Purpose: Pure-Oracle SQL transformation from STG_PO_RECEIPTS_RAW into
--          FACT_PO_LINES (demonstrating deduplication, date standardization,
--          quarantine logging, and split-shipment rollup inside Oracle).
-- =============================================================================

-- 1. Quarantine invalid rows from staging into ETL_DATA_QUALITY_LOG
INSERT INTO ETL_DATA_QUALITY_LOG (
    dq_log_id, source_record_id, po_number, supplier_code,
    anomaly_category, severity, action_taken, raw_details
)
SELECT
    ROW_NUMBER() OVER (ORDER BY s.record_id) AS dq_log_id,
    s.record_id,
    NVL(TRIM(s.po_number), 'UNKNOWN') AS po_number,
    NVL(UPPER(TRIM(s.supplier_code)), 'MISSING') AS supplier_code,
    CASE
        WHEN sup.supplier_id IS NULL OR prd.product_id IS NULL OR wh.warehouse_id IS NULL THEN 'INVALID_MASTER_KEY'
        WHEN s.ordered_qty <= 0 OR s.received_qty < 0 OR s.unit_price <= 0 THEN 'INVALID_QUANTITY_OR_PRICE'
        ELSE 'DELIVERY_OR_PROMISE_BEFORE_ORDER'
    END AS anomaly_category,
    'HIGH' AS severity,
    'QUARANTINED' AS action_taken,
    'Staged anomaly caught by Oracle validation MERGE' AS raw_details
FROM STG_PO_RECEIPTS_RAW s
LEFT JOIN DIM_SUPPLIER  sup ON UPPER(TRIM(s.supplier_code))  = sup.supplier_code
LEFT JOIN DIM_PRODUCT   prd ON UPPER(TRIM(s.sku_code))       = prd.sku_code
LEFT JOIN DIM_WAREHOUSE wh  ON UPPER(TRIM(s.warehouse_code)) = wh.warehouse_code
WHERE sup.supplier_id IS NULL
   OR prd.product_id IS NULL
   OR wh.warehouse_id IS NULL
   OR s.ordered_qty <= 0
   OR s.received_qty < 0
   OR s.unit_price <= 0
   OR (
       s.actual_delivery_date_raw IS NOT NULL
       AND COALESCE(
           TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'YYYY-MM-DD'),
           TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD/MM/YYYY'),
           TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'MM-DD-YYYY'),
           TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD-MON-YYYY')
       ) < COALESCE(
           TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'YYYY-MM-DD'),
           TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD/MM/YYYY'),
           TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'MM-DD-YYYY'),
           TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD-MON-YYYY')
       )
   );

-- 2. Deduplicate, standardize dates, aggregate split shipments to PO-line grain, and MERGE into FACT_PO_LINES
MERGE INTO FACT_PO_LINES tgt
USING (
    WITH deduped AS (
        SELECT
            s.*,
            ROW_NUMBER() OVER (
                PARTITION BY UPPER(TRIM(s.po_number)), s.po_line_number, s.installment_no,
                             s.received_qty, s.actual_delivery_date_raw
                ORDER BY s.record_id
            ) AS rn,
            COALESCE(
                TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'YYYY-MM-DD'),
                TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD/MM/YYYY'),
                TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'MM-DD-YYYY'),
                TO_DATE(s.order_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD-MON-YYYY')
            ) AS order_dt,
            COALESCE(
                TO_DATE(s.promised_date_raw DEFAULT NULL ON CONVERSION ERROR, 'YYYY-MM-DD'),
                TO_DATE(s.promised_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD/MM/YYYY'),
                TO_DATE(s.promised_date_raw DEFAULT NULL ON CONVERSION ERROR, 'MM-DD-YYYY'),
                TO_DATE(s.promised_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD-MON-YYYY')
            ) AS promised_dt,
            COALESCE(
                TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'YYYY-MM-DD'),
                TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD/MM/YYYY'),
                TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'MM-DD-YYYY'),
                TO_DATE(s.actual_delivery_date_raw DEFAULT NULL ON CONVERSION ERROR, 'DD-MON-YYYY')
            ) AS actual_dt
        FROM STG_PO_RECEIPTS_RAW s
    ),
    clean_receipts AS (
        SELECT
            d.*,
            sup.supplier_id,
            prd.product_id,
            wh.warehouse_id
        FROM deduped d
        JOIN DIM_SUPPLIER  sup ON UPPER(TRIM(d.supplier_code))  = sup.supplier_code
        JOIN DIM_PRODUCT   prd ON UPPER(TRIM(d.sku_code))       = prd.sku_code
        JOIN DIM_WAREHOUSE wh  ON UPPER(TRIM(d.warehouse_code)) = wh.warehouse_code
        WHERE d.rn = 1
          AND d.ordered_qty > 0
          AND d.received_qty >= 0
          AND d.unit_price > 0
          AND d.order_dt IS NOT NULL
          AND d.promised_dt IS NOT NULL
          AND d.promised_dt >= d.order_dt
          AND (d.actual_dt IS NULL OR d.actual_dt >= d.order_dt)
    ),
    po_line_agg AS (
        SELECT
            ROW_NUMBER() OVER (ORDER BY UPPER(TRIM(po_number)), po_line_number) AS po_line_key,
            UPPER(TRIM(po_number)) AS po_number,
            po_line_number,
            MIN(supplier_id)   AS supplier_id,
            MIN(product_id)    AS product_id,
            MIN(warehouse_id)  AS warehouse_id,
            MIN(order_dt)      AS order_date,
            MIN(promised_dt)   AS promised_date,
            MAX(actual_dt)     AS actual_delivery_date,
            MAX(ordered_qty)   AS ordered_qty,
            SUM(received_qty)  AS delivered_qty,
            MAX(unit_price)    AS unit_price,
            MAX(CASE WHEN UPPER(TRIM(po_status_raw)) LIKE 'CANCEL%' THEN 1 ELSE 0 END) AS is_cancelled_flag,
            SUM(CASE WHEN received_qty > 0 AND actual_dt IS NOT NULL THEN 1 ELSE 0 END) AS shipment_count
        FROM clean_receipts
        GROUP BY UPPER(TRIM(po_number)), po_line_number
    ),
    scored AS (
        SELECT
            a.*,
            CASE
                WHEN a.is_cancelled_flag = 1 THEN 'CANCELLED'
                WHEN a.actual_delivery_date IS NULL AND a.promised_date >= DATE '2026-10-31' THEN 'OPEN_IN_TRANSIT'
                WHEN a.actual_delivery_date IS NULL AND a.promised_date <  DATE '2026-10-31' THEN 'OVERDUE_MISSING'
                ELSE 'COMPLETED'
            END AS po_status
        FROM po_line_agg a
    )
    SELECT
        s.po_line_key,
        s.po_number,
        s.po_line_number,
        s.supplier_id,
        s.product_id,
        s.warehouse_id,
        TO_NUMBER(TO_CHAR(s.order_date, 'YYYYMMDD'))    AS order_date_key,
        TO_NUMBER(TO_CHAR(s.promised_date, 'YYYYMMDD')) AS promised_date_key,
        CASE WHEN s.actual_delivery_date IS NOT NULL
             THEN TO_NUMBER(TO_CHAR(s.actual_delivery_date, 'YYYYMMDD')) END AS actual_delivery_date_key,
        s.order_date,
        s.promised_date,
        s.actual_delivery_date,
        s.ordered_qty,
        s.delivered_qty,
        s.unit_price,
        ROUND(s.ordered_qty * s.unit_price, 2)   AS order_value,
        ROUND(s.delivered_qty * s.unit_price, 2) AS delivered_value,
        s.po_status,
        CASE WHEN s.po_status = 'COMPLETED' THEN s.shipment_count ELSE 0 END AS shipment_count,
        CASE WHEN s.po_status = 'COMPLETED' AND s.shipment_count > 1 THEN 1 ELSE 0 END AS is_split_shipment,
        CASE WHEN s.po_status = 'COMPLETED' AND s.delivered_qty < s.ordered_qty THEN 1 ELSE 0 END AS is_short_shipped,
        CASE WHEN s.po_status = 'COMPLETED' AND (s.shipment_count > 1 OR s.delivered_qty < s.ordered_qty) THEN 1 ELSE 0 END AS is_partial_shipment,
        CASE WHEN s.po_status IN ('COMPLETED', 'OVERDUE_MISSING') THEN 1 ELSE 0 END AS is_due_for_otif,
        CASE
            WHEN s.po_status = 'COMPLETED' AND s.actual_delivery_date <= s.promised_date THEN 1
            WHEN s.po_status IN ('COMPLETED', 'OVERDUE_MISSING') THEN 0
        END AS is_on_time,
        CASE
            WHEN s.po_status = 'COMPLETED' AND s.delivered_qty >= s.ordered_qty THEN 1
            WHEN s.po_status IN ('COMPLETED', 'OVERDUE_MISSING') THEN 0
        END AS is_in_full,
        CASE
            WHEN s.po_status = 'COMPLETED'
             AND s.actual_delivery_date <= s.promised_date
             AND s.delivered_qty >= s.ordered_qty THEN 1
            WHEN s.po_status IN ('COMPLETED', 'OVERDUE_MISSING') THEN 0
        END AS is_otif,
        CASE WHEN s.po_status = 'COMPLETED' AND s.actual_delivery_date < s.promised_date THEN 1 ELSE 0 END AS is_early,
        CASE
            WHEN s.po_status = 'COMPLETED' AND s.actual_delivery_date > s.promised_date THEN 1
            WHEN s.po_status = 'OVERDUE_MISSING' THEN 1
            ELSE 0
        END AS is_late,
        CASE
            WHEN s.po_status = 'COMPLETED'       THEN TRUNC(s.actual_delivery_date - s.promised_date)
            WHEN s.po_status = 'OVERDUE_MISSING' THEN TRUNC(DATE '2026-10-31' - s.promised_date)
        END AS delivery_variance_days,
        CASE WHEN s.po_status = 'COMPLETED' THEN TRUNC(s.actual_delivery_date - s.order_date) END AS actual_lead_time_days,
        CASE
            WHEN s.po_status = 'CANCELLED'       THEN 'Cancelled'
            WHEN s.po_status = 'OPEN_IN_TRANSIT' THEN 'Open In-Transit'
            WHEN s.po_status = 'OVERDUE_MISSING' THEN 'Overdue Missing Receipt'
            WHEN s.actual_delivery_date < s.promised_date THEN 'Early'
            WHEN s.actual_delivery_date = s.promised_date THEN 'Exact On-Time'
            WHEN TRUNC(s.actual_delivery_date - s.promised_date) <= 3 THEN 'Late (1-3d)'
            WHEN TRUNC(s.actual_delivery_date - s.promised_date) <= 7 THEN 'Late (4-7d)'
            ELSE 'Late (>7d)'
        END AS delivery_timing_bucket
    FROM scored s
) src
ON (tgt.po_number = src.po_number AND tgt.po_line_number = src.po_line_number)
WHEN MATCHED THEN UPDATE SET
    tgt.delivered_qty            = src.delivered_qty,
    tgt.actual_delivery_date     = src.actual_delivery_date,
    tgt.actual_delivery_date_key = src.actual_delivery_date_key,
    tgt.po_status                = src.po_status,
    tgt.is_on_time               = src.is_on_time,
    tgt.is_in_full               = src.is_in_full,
    tgt.is_otif                  = src.is_otif,
    tgt.delivery_variance_days   = src.delivery_variance_days
WHEN NOT MATCHED THEN INSERT (
    po_line_key, po_number, po_line_number, supplier_id, product_id, warehouse_id,
    order_date_key, promised_date_key, actual_delivery_date_key,
    order_date, promised_date, actual_delivery_date,
    ordered_qty, delivered_qty, unit_price, order_value, delivered_value,
    po_status, shipment_count, is_split_shipment, is_short_shipped, is_partial_shipment,
    is_due_for_otif, is_on_time, is_in_full, is_otif, is_early, is_late,
    delivery_variance_days, actual_lead_time_days, delivery_timing_bucket
) VALUES (
    src.po_line_key, src.po_number, src.po_line_number, src.supplier_id, src.product_id, src.warehouse_id,
    src.order_date_key, src.promised_date_key, src.actual_delivery_date_key,
    src.order_date, src.promised_date, src.actual_delivery_date,
    src.ordered_qty, src.delivered_qty, src.unit_price, src.order_value, src.delivered_value,
    src.po_status, src.shipment_count, src.is_split_shipment, src.is_short_shipped, src.is_partial_shipment,
    src.is_due_for_otif, src.is_on_time, src.is_in_full, src.is_otif, src.is_early, src.is_late,
    src.delivery_variance_days, src.actual_lead_time_days, src.delivery_timing_bucket
);
COMMIT;
