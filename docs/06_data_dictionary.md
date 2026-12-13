# Data Dictionary — Supplier Delivery Performance Star Schema

| Table | Column | Type | Description | Example / Business Rule |
| :--- | :--- | :--- | :--- | :--- |
| `DIM_SUPPLIER` | `supplier_id` | `NUMBER(10)` | Surrogate primary key | `1` (Unique, NOT NULL) |
| `DIM_SUPPLIER` | `supplier_code` | `VARCHAR2(20)` | Natural vendor business identifier | `SUP-001` (Unique) |
| `DIM_SUPPLIER` | `supplier_name` | `VARCHAR2(120)` | Canonical standardized supplier name | `Apex Precision Metals` |
| `DIM_SUPPLIER` | `supplier_tier` | `VARCHAR2(30)` | Contract tier classification | `Strategic`, `Preferred`, `Standard` |
| `DIM_SUPPLIER` | `region` | `VARCHAR2(50)` | Supplier geographic operating region | `North America`, `Europe`, `Asia-Pacific`, `India & Middle East` |
| `DIM_SUPPLIER` | `country` | `VARCHAR2(50)` | Supplier headquarters country | `USA`, `Germany`, `India` |
| `DIM_SUPPLIER` | `contract_sla_otif_pct` | `NUMBER(5,2)` | Contractual OTIF target percentage | `92.00` (0–100) |
| `DIM_SUPPLIER` | `lead_time_target_days` | `NUMBER(4)` | Expected lead time in days | `10` |
| `DIM_SUPPLIER` | `is_active` | `CHAR(1)` | Active vendor indicator | `'Y'` or `'N'` |
| `DIM_PRODUCT` | `product_id` | `NUMBER(10)` | Surrogate primary key | `1` (NOT NULL) |
| `DIM_PRODUCT` | `sku_code` | `VARCHAR2(20)` | Stock keeping unit natural key | `SKU-001` (Unique) |
| `DIM_PRODUCT` | `product_name` | `VARCHAR2(150)` | Descriptive SKU title | `Microcontrollers Series-100` |
| `DIM_PRODUCT` | `category` | `VARCHAR2(60)` | High-level procurement category | `Electronic Components` |
| `DIM_PRODUCT` | `sub_category` | `VARCHAR2(60)` | Detailed commodity sub-category | `Microcontrollers` |
| `DIM_PRODUCT` | `unit_of_measure` | `VARCHAR2(20)` | Ordering quantity unit | `PCS`, `BOX`, `PACK`, `KG`, `UNIT` |
| `DIM_PRODUCT` | `standard_unit_cost` | `NUMBER(12,2)` | Standard benchmark unit cost ($) | `46.56` (`> 0`) |
| `DIM_WAREHOUSE` | `warehouse_id` | `NUMBER(10)` | Surrogate primary key | `1` (NOT NULL) |
| `DIM_WAREHOUSE` | `warehouse_code` | `VARCHAR2(20)` | Receiving facility code | `WH-MUM`, `WH-BLR`, `WH-FRA`, `WH-DAL` |
| `DIM_WAREHOUSE` | `warehouse_name` | `VARCHAR2(120)` | Facility name | `Mumbai Central Hub` |
| `DIM_WAREHOUSE` | `region` | `VARCHAR2(50)` | Facility geographic region | `India & Middle East` |
| `DIM_WAREHOUSE` | `country` | `VARCHAR2(50)` | Facility country | `India`, `Germany`, `USA` |
| `DIM_DATE` | `date_key` | `NUMBER(8)` | Integer calendar surrogate key | `20261031` (`YYYYMMDD`) |
| `DIM_DATE` | `full_date` | `DATE` | ISO calendar date | `2026-10-31` |
| `DIM_DATE` | `year_num` | `NUMBER(4)` | Calendar year | `2026` |
| `DIM_DATE` | `quarter_num` | `NUMBER(1)` | Calendar quarter (`1–4`) | `4` |
| `DIM_DATE` | `month_num` | `NUMBER(2)` | Calendar month (`1–12`) | `10` |
| `DIM_DATE` | `month_name` | `VARCHAR2(10)` | Three-letter month abbreviation | `Oct` |
| `DIM_DATE` | `year_month` | `VARCHAR2(7)` | Year-Month reporting label | `2026-10` |
| `DIM_DATE` | `week_of_year` | `NUMBER(2)` | ISO week number (`1–53`) | `44` |
| `DIM_DATE` | `is_weekend` | `CHAR(1)` | Saturday/Sunday flag | `'Y'` or `'N'` |
| `FACT_PO_LINES` | `po_line_key` | `NUMBER(12)` | Surrogate primary key | `1` (PO-Line grain) |
| `FACT_PO_LINES` | `po_number` | `VARCHAR2(30)` | Purchase Order identifier | `PO-10001` |
| `FACT_PO_LINES` | `po_line_number` | `NUMBER(4)` | Line sequence within PO | `1`, `2`, `3` |
| `FACT_PO_LINES` | `supplier_id` | `NUMBER(10)` | Foreign key to `DIM_SUPPLIER` | `1..20` |
| `FACT_PO_LINES` | `product_id` | `NUMBER(10)` | Foreign key to `DIM_PRODUCT` | `1..40` |
| `FACT_PO_LINES` | `warehouse_id` | `NUMBER(10)` | Foreign key to `DIM_WAREHOUSE` | `1..4` |
| `FACT_PO_LINES` | `order_date_key` | `NUMBER(8)` | FK to `DIM_DATE` (order placement) | `20260512` |
| `FACT_PO_LINES` | `promised_date_key` | `NUMBER(8)` | Active FK to `DIM_DATE` (SLA due date) | `20260524` |
| `FACT_PO_LINES` | `actual_delivery_date_key` | `NUMBER(8)` | FK to `DIM_DATE` (NULL if undelivered) | `20260522` or `NULL` |
| `FACT_PO_LINES` | `ordered_qty` | `NUMBER(12)` | Quantity ordered on PO line | `100` (`> 0`) |
| `FACT_PO_LINES` | `delivered_qty` | `NUMBER(12)` | Sum of valid receipt quantities | `100` (`>= 0`) |
| `FACT_PO_LINES` | `unit_price` | `NUMBER(12,2)` | Contracted unit price ($) | `45.20` (`> 0`) |
| `FACT_PO_LINES` | `order_value` | `NUMBER(14,2)` | Total committed spend (`ordered_qty * unit_price`) | `4520.00` |
| `FACT_PO_LINES` | `delivered_value` | `NUMBER(14,2)` | Received spend (`delivered_qty * unit_price`) | `4520.00` |
| `FACT_PO_LINES` | `po_status` | `VARCHAR2(30)` | Line lifecycle state | `COMPLETED`, `OVERDUE_MISSING`, `OPEN_IN_TRANSIT`, `CANCELLED` |
| `FACT_PO_LINES` | `shipment_count` | `NUMBER(4)` | Number of physical receipt installments | `1`, `2`, `3` (`0` if undelivered) |
| `FACT_PO_LINES` | `is_split_shipment` | `NUMBER(1)` | `1` if `shipment_count > 1` | `0` or `1` |
| `FACT_PO_LINES` | `is_short_shipped` | `NUMBER(1)` | `1` if completed with `delivered_qty < ordered_qty` | `0` or `1` |
| `FACT_PO_LINES` | `is_partial_shipment` | `NUMBER(1)` | `1` if split or short-shipped | `0` or `1` |
| `FACT_PO_LINES` | `is_due_for_otif` | `NUMBER(1)` | `1` if `COMPLETED` or `OVERDUE_MISSING` | Denominator filter for OTIF |
| `FACT_PO_LINES` | `is_on_time` | `NUMBER(1)` | `1` if `actual_delivery_date <= promised_date` | `0`, `1`, or `NULL` |
| `FACT_PO_LINES` | `is_in_full` | `NUMBER(1)` | `1` if `delivered_qty >= ordered_qty` | `0`, `1`, or `NULL` |
| `FACT_PO_LINES` | `is_otif` | `NUMBER(1)` | `1` iff `is_on_time = 1 AND is_in_full = 1` | `0`, `1`, or `NULL` |
| `FACT_PO_LINES` | `is_early` | `NUMBER(1)` | `1` if `actual_delivery_date < promised_date` | `0` or `1` |
| `FACT_PO_LINES` | `is_late` | `NUMBER(1)` | `1` if late completed OR `OVERDUE_MISSING` | `0` or `1` |
| `FACT_PO_LINES` | `delivery_variance_days` | `NUMBER(6)` | `final_delivery_date - promised_date` (days) | `-3` (early), `0` (on-time), `+5` (late) |
| `FACT_PO_LINES` | `actual_lead_time_days` | `NUMBER(6)` | `final_delivery_date - order_date` (days) | `11` |
| `FACT_PO_LINES` | `delivery_timing_bucket` | `VARCHAR2(35)` | Standardized timing classification | `Early`, `Exact On-Time`, `Late (1-3d)`, `Late (4-7d)`, `Late (>7d)`, `Overdue Missing Receipt`, `Open In-Transit`, `Cancelled` |
| `FACT_SHIPMENT_RECEIPTS` | `receipt_key` | `NUMBER(12)` | Surrogate key for installment receipt | `1` |
| `FACT_SHIPMENT_RECEIPTS` | `po_line_key` | `NUMBER(12)` | FK linking installment back to `FACT_PO_LINES` | `1` |
| `FACT_SHIPMENT_RECEIPTS` | `installment_no` | `NUMBER(4)` | Receipt sequence for split deliveries | `1`, `2`, `3` |
| `FACT_SHIPMENT_RECEIPTS` | `receipt_date` | `DATE` | Physical dock receipt date | `2026-05-20` |
| `FACT_SHIPMENT_RECEIPTS` | `received_qty` | `NUMBER(12)` | Quantity received in this installment | `60` |
| `FACT_SHIPMENT_RECEIPTS` | `carrier_name` | `VARCHAR2(60)` | Freight carrier name | `DHL Freight` |
