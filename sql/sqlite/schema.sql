-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: sql/sqlite/schema.sql
-- Purpose: SQLite Star Schema matching Oracle DDL (`sql/oracle/01_ddl_tables.sql`)
--          for local automated execution, query export, and SQL-parity testing.
-- Oracle Differences:
--   - SQLite INTEGER / TEXT / REAL map to Oracle NUMBER / VARCHAR2 / DATE.
--   - Oracle adds `CASCADE CONSTRAINTS PURGE`, `CHAR(1)` flags, and `SYSTIMESTAMP`.
-- =============================================================================

DROP TABLE IF EXISTS FACT_SHIPMENT_RECEIPTS;
DROP TABLE IF EXISTS FACT_PO_LINES;
DROP TABLE IF EXISTS ETL_DATA_QUALITY_LOG;
DROP TABLE IF EXISTS DIM_DATE;
DROP TABLE IF EXISTS DIM_WAREHOUSE;
DROP TABLE IF EXISTS DIM_PRODUCT;
DROP TABLE IF EXISTS DIM_SUPPLIER;

CREATE TABLE DIM_SUPPLIER (
    supplier_id           INTEGER PRIMARY KEY,
    supplier_code         TEXT NOT NULL UNIQUE,
    supplier_name         TEXT NOT NULL,
    supplier_tier         TEXT NOT NULL,
    region                TEXT NOT NULL,
    country               TEXT NOT NULL,
    contract_sla_otif_pct REAL NOT NULL CHECK (contract_sla_otif_pct BETWEEN 0 AND 100),
    lead_time_target_days INTEGER NOT NULL,
    is_active             TEXT NOT NULL CHECK (is_active IN ('Y', 'N'))
);

CREATE TABLE DIM_PRODUCT (
    product_id            INTEGER PRIMARY KEY,
    sku_code              TEXT NOT NULL UNIQUE,
    product_name          TEXT NOT NULL,
    category              TEXT NOT NULL,
    sub_category          TEXT NOT NULL,
    unit_of_measure       TEXT NOT NULL,
    standard_unit_cost    REAL NOT NULL CHECK (standard_unit_cost > 0)
);

CREATE TABLE DIM_WAREHOUSE (
    warehouse_id          INTEGER PRIMARY KEY,
    warehouse_code        TEXT NOT NULL UNIQUE,
    warehouse_name        TEXT NOT NULL,
    region                TEXT NOT NULL,
    country               TEXT NOT NULL
);

CREATE TABLE DIM_DATE (
    date_key              INTEGER PRIMARY KEY,
    full_date             TEXT NOT NULL UNIQUE,
    year_num              INTEGER NOT NULL,
    quarter_num           INTEGER NOT NULL,
    month_num             INTEGER NOT NULL,
    month_name            TEXT NOT NULL,
    year_month            TEXT NOT NULL,
    week_of_year          INTEGER NOT NULL,
    is_weekend            TEXT NOT NULL CHECK (is_weekend IN ('Y', 'N'))
);

CREATE TABLE FACT_PO_LINES (
    po_line_key              INTEGER PRIMARY KEY,
    po_number                TEXT NOT NULL,
    po_line_number           INTEGER NOT NULL,
    supplier_id              INTEGER NOT NULL REFERENCES DIM_SUPPLIER (supplier_id),
    product_id               INTEGER NOT NULL REFERENCES DIM_PRODUCT (product_id),
    warehouse_id             INTEGER NOT NULL REFERENCES DIM_WAREHOUSE (warehouse_id),
    order_date_key           INTEGER NOT NULL REFERENCES DIM_DATE (date_key),
    promised_date_key        INTEGER NOT NULL REFERENCES DIM_DATE (date_key),
    actual_delivery_date_key INTEGER REFERENCES DIM_DATE (date_key),
    order_date               TEXT NOT NULL,
    promised_date            TEXT NOT NULL,
    actual_delivery_date     TEXT,
    ordered_qty              INTEGER NOT NULL CHECK (ordered_qty > 0),
    delivered_qty            INTEGER NOT NULL CHECK (delivered_qty >= 0),
    unit_price               REAL NOT NULL CHECK (unit_price > 0),
    order_value              REAL NOT NULL,
    delivered_value          REAL NOT NULL,
    po_status                TEXT NOT NULL CHECK (po_status IN ('COMPLETED', 'OVERDUE_MISSING', 'OPEN_IN_TRANSIT', 'CANCELLED')),
    shipment_count           INTEGER NOT NULL,
    is_split_shipment        INTEGER NOT NULL CHECK (is_split_shipment IN (0, 1)),
    is_short_shipped         INTEGER NOT NULL CHECK (is_short_shipped IN (0, 1)),
    is_partial_shipment      INTEGER NOT NULL CHECK (is_partial_shipment IN (0, 1)),
    is_due_for_otif          INTEGER NOT NULL CHECK (is_due_for_otif IN (0, 1)),
    is_on_time               INTEGER,
    is_in_full               INTEGER,
    is_otif                  INTEGER,
    is_early                 INTEGER NOT NULL CHECK (is_early IN (0, 1)),
    is_late                  INTEGER NOT NULL CHECK (is_late IN (0, 1)),
    delivery_variance_days   INTEGER,
    actual_lead_time_days    INTEGER,
    delivery_timing_bucket   TEXT NOT NULL,
    UNIQUE (po_number, po_line_number)
);

CREATE TABLE FACT_SHIPMENT_RECEIPTS (
    receipt_key    INTEGER PRIMARY KEY,
    po_line_key    INTEGER NOT NULL REFERENCES FACT_PO_LINES (po_line_key),
    receipt_id     TEXT NOT NULL UNIQUE,
    po_number      TEXT NOT NULL,
    po_line_number INTEGER NOT NULL,
    installment_no INTEGER NOT NULL,
    receipt_date   TEXT NOT NULL,
    received_qty   INTEGER NOT NULL,
    carrier_name   TEXT NOT NULL
);

CREATE TABLE ETL_DATA_QUALITY_LOG (
    dq_log_id        INTEGER PRIMARY KEY,
    source_record_id TEXT NOT NULL,
    po_number        TEXT NOT NULL,
    supplier_code    TEXT NOT NULL,
    anomaly_category TEXT NOT NULL,
    severity         TEXT NOT NULL,
    action_taken     TEXT NOT NULL,
    raw_details      TEXT
);
