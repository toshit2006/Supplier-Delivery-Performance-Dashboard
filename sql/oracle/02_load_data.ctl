-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 02_load_data.ctl (Oracle SQL*Loader Control File)
-- Usage: sqlldr userid=user/pass@db control=02_load_data.ctl data=../../data/cleaned/fact_po_lines.csv
-- =============================================================================
OPTIONS (SKIP=1, ERRORS=100, DIRECT=FALSE)
LOAD DATA
INFILE '../../data/cleaned/fact_po_lines.csv'
BADFILE 'fact_po_lines.bad'
DISCARDFILE 'fact_po_lines.dsc'
TRUNCATE INTO TABLE FACT_PO_LINES
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    po_line_key,
    po_number,
    po_line_number,
    supplier_id,
    product_id,
    warehouse_id,
    order_date_key,
    promised_date_key,
    actual_delivery_date_key,
    order_date               DATE "YYYY-MM-DD",
    promised_date            DATE "YYYY-MM-DD",
    actual_delivery_date     DATE "YYYY-MM-DD" NULLIF actual_delivery_date=BLANKS,
    ordered_qty,
    delivered_qty,
    unit_price,
    order_value,
    delivered_value,
    po_status,
    shipment_count,
    is_split_shipment,
    is_short_shipped,
    is_partial_shipment,
    is_due_for_otif,
    is_on_time,
    is_in_full,
    is_otif,
    is_early,
    is_late,
    delivery_variance_days,
    actual_lead_time_days,
    delivery_timing_bucket
)
