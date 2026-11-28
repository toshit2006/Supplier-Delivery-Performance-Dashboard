# Power BI Desktop Build Guide (`Supplier_Delivery_Performance.pbix`)

> **Note:** Because `.pbix` is a proprietary Microsoft binary container edited inside Power BI Desktop (not installed on the build host), this directory ships every ready-to-import asset (`theme_supply_chain.json`, `power_query_transform.m`, `measures.dax`) alongside cleaned Star Schema CSVs (`data/cleaned/`) and Oracle views (`sql/oracle/03_views_scorecards.sql`), plus a live interactive HTML preview (`dashboard/index.html`) showing the exact 3-page layout.

## Step 1: Load the Star Schema (CSV or Oracle Database)
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** (or **Oracle Database** pointing to `VW_PO_DELIVERY_PERFORMANCE` / `DIM_*` + `FACT_PO_LINES`).
2. Import these 6 tables from `data/cleaned/`:
   - `fact_po_lines.csv` -> rename to `FACT_PO_LINES`
   - `fact_shipment_receipts.csv` -> rename to `FACT_SHIPMENT_RECEIPTS`
   - `dim_supplier.csv` -> rename to `DIM_SUPPLIER`
   - `dim_product.csv` -> rename to `DIM_PRODUCT`
   - `dim_warehouse.csv` -> rename to `DIM_WAREHOUSE`
   - `dim_date.csv` -> rename to `DIM_DATE`
3. Alternatively, paste `power_query_transform.m` into **Advanced Editor** for `FACT_PO_LINES`.

## Step 2: Configure Star-Schema Relationships (Model View)
Verify single-direction (`1 -> *`) relationships:
- `DIM_SUPPLIER[supplier_id]` -> `FACT_PO_LINES[supplier_id]` (Active)
- `DIM_PRODUCT[product_id]` -> `FACT_PO_LINES[product_id]` (Active)
- `DIM_WAREHOUSE[warehouse_id]` -> `FACT_PO_LINES[warehouse_id]` (Active)
- `DIM_DATE[date_key]` -> `FACT_PO_LINES[promised_date_key]` (Active — primary reporting axis)
- `DIM_DATE[date_key]` -> `FACT_PO_LINES[order_date_key]` (Inactive)
- `DIM_DATE[date_key]` -> `FACT_PO_LINES[actual_delivery_date_key]` (Inactive)
- `FACT_PO_LINES[po_line_key]` -> `FACT_SHIPMENT_RECEIPTS[po_line_key]` (Active `1 -> *` for split-shipment drill-through)

Mark `DIM_DATE` as a **Date Table** on `DIM_DATE[full_date]`, and sort `DIM_DATE[month_name]` by `DIM_DATE[month_num]` and `DIM_DATE[year_month]` chronologically.

## Step 3: Apply Theme & Create Measures
1. **View** -> **Themes** -> **Browse for themes** -> select `powerbi/theme_supply_chain.json`.
2. Create an empty calculated table `_KPI_Measures` and add the measures from `powerbi/measures.dax`. Format `%` measures as Percentage (`0.0%` or `0.00%`) and Currency measures as `$#,##0`.

## Step 4: Build the 3 Report Pages with Slicers & Drill-Down

### Slicer Panel (Synced Across All 3 Pages)
- `DIM_DATE[year_month]` (Dropdown / Between)
- `DIM_SUPPLIER[region]` (Tile / List)
- `DIM_SUPPLIER[supplier_tier]` (Strategic, Preferred, Standard)
- `DIM_PRODUCT[category]` (Dropdown)
- `DIM_WAREHOUSE[warehouse_name]` (Dropdown)

### Page 1: Executive Delivery Overview
- **Top KPI Cards (6):** `OTIF %`, `On-Time %`, `In-Full %`, `Quantity Fill Rate %`, `Due PO Lines`, `Order Value at Risk`
- **Line & Clustered Column Chart:** Monthly `OTIF %` & `OTIF 3M Rolling Avg` vs `Due PO Lines` (`DIM_DATE[year_num]` -> `quarter_num` -> `year_month` hierarchy with drill-down enabled!)
- **Stacked Bar / Column Chart:** Delivery Timing Breakdown (`FACT_PO_LINES[delivery_timing_bucket]`: Early, Exact On-Time, Late 1-3d, Late 4-7d, Late >7d, Overdue Missing)
- **Matrix Visual with Drill-Down:** `DIM_PRODUCT[category]` -> `sub_category` -> `product_name` showing `Due PO Lines`, `OTIF %`, `On-Time %`, `In-Full %`, `Order Value at Risk`.

### Page 2: Supplier Scorecard & Ranking
- **Scatter Plot (Quadrant View):** X-axis `On-Time %`, Y-axis `In-Full %`, Bubble Size `Total Due Order Value`, Legend `Supplier Performance Tier` (clearly exposes *Vanguard Microelectronics* high On-Time / low In-Full anomaly!).
- **Horizontal Bar Chart:** Top 10 & Bottom 10 Suppliers by `[Composite Supplier Score]` with constant SLA benchmark line at 80.
- **Ranked Scorecard Table:** `Dynamic Supplier Rank`, `supplier_name`, `supplier_tier`, `Due PO Lines`, `On-Time %`, `In-Full %`, `OTIF %`, `Capped Fill Rate %`, `Composite Supplier Score`, `Supplier Performance Tier` (conditional background colors: Green >= 90, Teal 80-89.9, Amber 65-79.9, Red < 65), `SLA Variance (pp)`, `Order Value at Risk`.
- **Drill-Through:** Right-click any supplier -> Page 3 (`Exceptions & PO Drill-Down`).

### Page 3: Exceptions, Partial Shipments & Overdue Missing Audit
- **KPI Cards:** `Overdue Missing Receipt Lines`, `Partial or Split Shipment %`, `Early Delivery %`, `Avg Delay When Late (Days)`
- **Clustered Bar:** `Warehouse` x `Category` `OTIF %` heatmap/matrix
- **Detailed Exception Table:** `po_number`, `po_line_number`, `supplier_name`, `po_status`, `promised_date`, `actual_delivery_date`, `ordered_qty`, `delivered_qty`, `shipment_count`, `delivery_variance_days`, `delivery_timing_bucket`, with drill-through to `FACT_SHIPMENT_RECEIPTS` installments.

## Step 5: Save
Save as `powerbi/Supplier_Delivery_Performance.pbix`.
