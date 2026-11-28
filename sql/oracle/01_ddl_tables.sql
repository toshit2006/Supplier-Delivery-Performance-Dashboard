-- =============================================================================
-- Project 26: Supplier Delivery Performance Dashboard
-- Script: 01_ddl_tables.sql
-- Target RDBMS: Oracle Database 19c / 21c / 23ai
-- Purpose: Create Star Schema dimensions, PO-line & receipt facts, staging,
--          and Data-Quality audit tables with constraints and indexes.
-- =============================================================================

-- Clean teardown for idempotent re-runs (ignore errors if tables do not exist)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_SHIPMENT_RECEIPTS', 'FACT_PO_LINES', 'STG_PO_RECEIPTS_RAW',
            'ETL_DATA_QUALITY_LOG', 'DIM_DATE', 'DIM_WAREHOUSE', 'DIM_PRODUCT', 'DIM_SUPPLIER'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. Dimension: DIM_SUPPLIER
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_SUPPLIER (
    supplier_id            NUMBER(10)      NOT NULL,
    supplier_code          VARCHAR2(20)    NOT NULL,
    supplier_name          VARCHAR2(120)   NOT NULL,
    supplier_tier          VARCHAR2(30)    NOT NULL,
    region                 VARCHAR2(50)    NOT NULL,
    country                VARCHAR2(50)    NOT NULL,
    contract_sla_otif_pct  NUMBER(5,2)     NOT NULL,
    lead_time_target_days  NUMBER(4)       NOT NULL,
    is_active              CHAR(1)         DEFAULT 'Y' NOT NULL,
    CONSTRAINT PK_DIM_SUPPLIER     PRIMARY KEY (supplier_id),
    CONSTRAINT UK_DIM_SUPPLIER_CD  UNIQUE (supplier_code),
    CONSTRAINT CK_SUP_ACTIVE       CHECK (is_active IN ('Y', 'N')),
    CONSTRAINT CK_SUP_SLA          CHECK (contract_sla_otif_pct BETWEEN 0 AND 100)
);

-- -----------------------------------------------------------------------------
-- 2. Dimension: DIM_PRODUCT
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_PRODUCT (
    product_id             NUMBER(10)      NOT NULL,
    sku_code               VARCHAR2(20)    NOT NULL,
    product_name           VARCHAR2(150)   NOT NULL,
    category               VARCHAR2(60)    NOT NULL,
    sub_category           VARCHAR2(60)    NOT NULL,
    unit_of_measure        VARCHAR2(20)    NOT NULL,
    standard_unit_cost     NUMBER(12,2)    NOT NULL,
    CONSTRAINT PK_DIM_PRODUCT      PRIMARY KEY (product_id),
    CONSTRAINT UK_DIM_PRODUCT_SKU  UNIQUE (sku_code),
    CONSTRAINT CK_PROD_COST        CHECK (standard_unit_cost > 0)
);

-- -----------------------------------------------------------------------------
-- 3. Dimension: DIM_WAREHOUSE
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_WAREHOUSE (
    warehouse_id           NUMBER(10)      NOT NULL,
    warehouse_code         VARCHAR2(20)    NOT NULL,
    warehouse_name         VARCHAR2(120)   NOT NULL,
    region                 VARCHAR2(50)    NOT NULL,
    country                VARCHAR2(50)    NOT NULL,
    CONSTRAINT PK_DIM_WAREHOUSE    PRIMARY KEY (warehouse_id),
    CONSTRAINT UK_DIM_WAREHOUSE_CD UNIQUE (warehouse_code)
);

-- -----------------------------------------------------------------------------
-- 4. Dimension: DIM_DATE
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key               NUMBER(8)       NOT NULL,
    full_date              DATE            NOT NULL,
    year_num               NUMBER(4)       NOT NULL,
    quarter_num            NUMBER(1)       NOT NULL,
    month_num              NUMBER(2)       NOT NULL,
    month_name             VARCHAR2(10)    NOT NULL,
    year_month             VARCHAR2(7)     NOT NULL,
    week_of_year           NUMBER(2)       NOT NULL,
    is_weekend             CHAR(1)         NOT NULL,
    CONSTRAINT PK_DIM_DATE         PRIMARY KEY (date_key),
    CONSTRAINT UK_DIM_DATE_FULL    UNIQUE (full_date),
    CONSTRAINT CK_DATE_WKND        CHECK (is_weekend IN ('Y', 'N'))
);

-- -----------------------------------------------------------------------------
-- 5. Fact: FACT_PO_LINES (Grain: Purchase Order Line)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_PO_LINES (
    po_line_key               NUMBER(12)     NOT NULL,
    po_number                 VARCHAR2(30)   NOT NULL,
    po_line_number            NUMBER(4)      NOT NULL,
    supplier_id               NUMBER(10)     NOT NULL,
    product_id                NUMBER(10)     NOT NULL,
    warehouse_id              NUMBER(10)     NOT NULL,
    order_date_key            NUMBER(8)      NOT NULL,
    promised_date_key         NUMBER(8)      NOT NULL,
    actual_delivery_date_key  NUMBER(8)      NULL,
    order_date                DATE           NOT NULL,
    promised_date             DATE           NOT NULL,
    actual_delivery_date      DATE           NULL,
    ordered_qty               NUMBER(12)     NOT NULL,
    delivered_qty             NUMBER(12)     NOT NULL,
    unit_price                NUMBER(12,2)   NOT NULL,
    order_value               NUMBER(14,2)   NOT NULL,
    delivered_value           NUMBER(14,2)   NOT NULL,
    po_status                 VARCHAR2(30)   NOT NULL,
    shipment_count            NUMBER(4)      NOT NULL,
    is_split_shipment         NUMBER(1)      NOT NULL,
    is_short_shipped          NUMBER(1)      NOT NULL,
    is_partial_shipment       NUMBER(1)      NOT NULL,
    is_due_for_otif           NUMBER(1)      NOT NULL,
    is_on_time                NUMBER(1)      NULL,
    is_in_full                NUMBER(1)      NULL,
    is_otif                   NUMBER(1)      NULL,
    is_early                  NUMBER(1)      NOT NULL,
    is_late                   NUMBER(1)      NOT NULL,
    delivery_variance_days    NUMBER(6)      NULL,
    actual_lead_time_days     NUMBER(6)      NULL,
    delivery_timing_bucket    VARCHAR2(35)   NOT NULL,
    CONSTRAINT PK_FACT_PO_LINES    PRIMARY KEY (po_line_key),
    CONSTRAINT UK_PO_LINE_NAT      UNIQUE (po_number, po_line_number),
    CONSTRAINT FK_FPO_SUPPLIER     FOREIGN KEY (supplier_id) REFERENCES DIM_SUPPLIER (supplier_id),
    CONSTRAINT FK_FPO_PRODUCT      FOREIGN KEY (product_id) REFERENCES DIM_PRODUCT (product_id),
    CONSTRAINT FK_FPO_WAREHOUSE    FOREIGN KEY (warehouse_id) REFERENCES DIM_WAREHOUSE (warehouse_id),
    CONSTRAINT FK_FPO_ORD_DATE     FOREIGN KEY (order_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_FPO_PROM_DATE    FOREIGN KEY (promised_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_FPO_ACT_DATE     FOREIGN KEY (actual_delivery_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT CK_FPO_QTY          CHECK (ordered_qty > 0 AND delivered_qty >= 0),
    CONSTRAINT CK_FPO_STATUS       CHECK (po_status IN ('COMPLETED', 'OVERDUE_MISSING', 'OPEN_IN_TRANSIT', 'CANCELLED')),
    CONSTRAINT CK_FPO_FLAGS        CHECK (is_due_for_otif IN (0, 1) AND is_partial_shipment IN (0, 1))
);

CREATE INDEX IX_FPO_SUPPLIER   ON FACT_PO_LINES (supplier_id, is_due_for_otif);
CREATE INDEX IX_FPO_PROM_DATE  ON FACT_PO_LINES (promised_date_key);
CREATE INDEX IX_FPO_PROD_WH    ON FACT_PO_LINES (product_id, warehouse_id);

-- -----------------------------------------------------------------------------
-- 6. Fact: FACT_SHIPMENT_RECEIPTS (Grain: Individual Receipt / Split Installment)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_SHIPMENT_RECEIPTS (
    receipt_key               NUMBER(12)     NOT NULL,
    po_line_key               NUMBER(12)     NOT NULL,
    receipt_id                VARCHAR2(30)   NOT NULL,
    po_number                 VARCHAR2(30)   NOT NULL,
    po_line_number            NUMBER(4)      NOT NULL,
    installment_no            NUMBER(4)      NOT NULL,
    receipt_date              DATE           NOT NULL,
    received_qty              NUMBER(12)     NOT NULL,
    carrier_name              VARCHAR2(60)   NOT NULL,
    CONSTRAINT PK_FACT_RECEIPTS    PRIMARY KEY (receipt_key),
    CONSTRAINT UK_FACT_REC_ID      UNIQUE (receipt_id),
    CONSTRAINT FK_REC_PO_LINE      FOREIGN KEY (po_line_key) REFERENCES FACT_PO_LINES (po_line_key)
);

-- -----------------------------------------------------------------------------
-- 7. Staging & Audit: STG_PO_RECEIPTS_RAW + ETL_DATA_QUALITY_LOG
-- -----------------------------------------------------------------------------
CREATE TABLE STG_PO_RECEIPTS_RAW (
    record_id                 VARCHAR2(30),
    po_number                 VARCHAR2(30),
    po_line_number            NUMBER(6),
    supplier_code             VARCHAR2(30),
    supplier_name_raw         VARCHAR2(150),
    sku_code                  VARCHAR2(30),
    warehouse_code            VARCHAR2(30),
    order_date_raw            VARCHAR2(30),
    promised_date_raw         VARCHAR2(30),
    actual_delivery_date_raw  VARCHAR2(30),
    ordered_qty               NUMBER(12),
    received_qty              NUMBER(12),
    unit_price                NUMBER(12,2),
    po_status_raw             VARCHAR2(40),
    carrier_name              VARCHAR2(60),
    installment_no            NUMBER(4)
);

CREATE TABLE ETL_DATA_QUALITY_LOG (
    dq_log_id                 NUMBER(12)     NOT NULL,
    source_record_id          VARCHAR2(30)   NOT NULL,
    po_number                 VARCHAR2(30)   NOT NULL,
    supplier_code             VARCHAR2(30)   NOT NULL,
    anomaly_category          VARCHAR2(60)   NOT NULL,
    severity                  VARCHAR2(20)   NOT NULL,
    action_taken              VARCHAR2(40)   NOT NULL,
    raw_details               VARCHAR2(500),
    logged_at                 TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT PK_DQ_LOG           PRIMARY KEY (dq_log_id)
);

COMMENT ON TABLE FACT_PO_LINES IS 'Core procurement delivery fact table at Purchase Order Line grain.';
COMMENT ON TABLE FACT_SHIPMENT_RECEIPTS IS 'Installment-level receipt detail for drill-down into split/partial deliveries.';
