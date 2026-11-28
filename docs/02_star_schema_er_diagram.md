# Star-Schema & Entity-Relationship Architecture

## 1. Dimensional Modeling Overview
The Oracle analytical data warehouse follows a **Kimball Star Schema** centered on `FACT_PO_LINES` (at the Purchase Order Line grain), supported by four conformed dimensions (`DIM_SUPPLIER`, `DIM_PRODUCT`, `DIM_WAREHOUSE`, `DIM_DATE`), a drill-down receipt bridge/fact table (`FACT_SHIPMENT_RECEIPTS`) for multi-installment split shipments, and an audit table (`ETL_DATA_QUALITY_LOG`) for quarantined anomalies.

## 2. Mermaid ER / Star-Schema Diagram

```mermaid
erDiagram
    DIM_SUPPLIER ||--o{ FACT_PO_LINES : "supplies"
    DIM_PRODUCT ||--o{ FACT_PO_LINES : "ordered_item"
    DIM_WAREHOUSE ||--o{ FACT_PO_LINES : "receives_at"
    DIM_DATE ||--o{ FACT_PO_LINES : "order_date"
    DIM_DATE ||--o{ FACT_PO_LINES : "promised_date"
    DIM_DATE ||--o{ FACT_PO_LINES : "actual_delivery_date"
    FACT_PO_LINES ||--o{ FACT_SHIPMENT_RECEIPTS : "fulfilled_by"

    DIM_SUPPLIER {
        NUMBER supplier_id PK
        VARCHAR2 supplier_code UK
        VARCHAR2 supplier_name
        VARCHAR2 supplier_tier
        VARCHAR2 region
        VARCHAR2 country
        NUMBER contract_sla_otif_pct
        NUMBER lead_time_target_days
        CHAR is_active
    }

    DIM_PRODUCT {
        NUMBER product_id PK
        VARCHAR2 sku_code UK
        VARCHAR2 product_name
        VARCHAR2 category
        VARCHAR2 sub_category
        VARCHAR2 unit_of_measure
        NUMBER standard_unit_cost
    }

    DIM_WAREHOUSE {
        NUMBER warehouse_id PK
        VARCHAR2 warehouse_code UK
        VARCHAR2 warehouse_name
        VARCHAR2 region
        VARCHAR2 country
    }

    DIM_DATE {
        NUMBER date_key PK
        DATE full_date
        NUMBER year_num
        NUMBER quarter_num
        NUMBER month_num
        VARCHAR2 month_name
        VARCHAR2 year_month
        NUMBER week_of_year
        CHAR is_weekend
    }

    FACT_PO_LINES {
        NUMBER po_line_key PK
        VARCHAR2 po_number
        NUMBER po_line_number
        NUMBER supplier_id FK
        NUMBER product_id FK
        NUMBER warehouse_id FK
        NUMBER order_date_key FK
        NUMBER promised_date_key FK
        NUMBER actual_delivery_date_key FK
        DATE order_date
        DATE promised_date
        DATE actual_delivery_date
        NUMBER ordered_qty
        NUMBER delivered_qty
        NUMBER unit_price
        NUMBER order_value
        NUMBER delivered_value
        VARCHAR2 po_status
        NUMBER shipment_count
        NUMBER is_partial_shipment
        NUMBER is_split_shipment
        NUMBER is_due_for_otif
        NUMBER is_on_time
        NUMBER is_in_full
        NUMBER is_otif
        NUMBER is_early
        NUMBER is_late
        NUMBER delivery_variance_days
        NUMBER actual_lead_time_days
        VARCHAR2 delivery_timing_bucket
    }

    FACT_SHIPMENT_RECEIPTS {
        NUMBER receipt_key PK
        NUMBER po_line_key FK
        VARCHAR2 receipt_id UK
        VARCHAR2 po_number
        NUMBER po_line_number
        NUMBER installment_no
        DATE receipt_date
        NUMBER received_qty
        VARCHAR2 carrier_name
    }

    ETL_DATA_QUALITY_LOG {
        NUMBER dq_log_id PK
        VARCHAR2 source_record_id
        VARCHAR2 po_number
        VARCHAR2 supplier_code
        VARCHAR2 anomaly_category
        VARCHAR2 severity
        VARCHAR2 action_taken
        VARCHAR2 raw_details
        TIMESTAMP logged_at
    }
```

## 3. Relationship Cardinality & Power BI Model Rules
- **Single-direction (`1 -> *`)** active relationships from `DIM_SUPPLIER`, `DIM_PRODUCT`, and `DIM_WAREHOUSE` to `FACT_PO_LINES`.
- **Role-playing Date Dimension:**
  - Active relationship: `DIM_DATE[date_key]` -> `FACT_PO_LINES[promised_date_key]` (ensures all due POs, including overdue missing deliveries without an `actual_delivery_date`, roll up cleanly by due month!).
  - Inactive relationships: `DIM_DATE[date_key]` -> `FACT_PO_LINES[order_date_key]` and `FACT_PO_LINES[actual_delivery_date_key]` (activated via DAX `USERELATIONSHIP` when needed).
- **Drill-Down Hierarchy:**
  - Supplier Drill-Down: `Region` -> `Contract Tier` -> `Supplier Name` -> `PO Number`
  - Product Drill-Down: `Category` -> `Sub Category` -> `Product Name`
  - Calendar Drill-Down: `Year` -> `Quarter` -> `Year-Month` -> `Date`
