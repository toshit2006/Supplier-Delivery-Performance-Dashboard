"""Generate pure-Oracle SQL INSERT script (`sql/oracle/02_load_data.sql`) from cleaned CSVs.

Enables direct paste-and-run execution in Oracle FreeSQL, SQL Developer, or SQL*Plus
without requiring SQL*Loader filesystem access.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
OUT_SQL = ROOT_DIR / "sql" / "oracle" / "02_load_data.sql"


def sql_str(val: object) -> str:
    if pd.isna(val) or str(val).strip() == "":
        return "NULL"
    escaped = str(val).replace("'", "''")
    return f"'{escaped}'"


def sql_num(val: object) -> str:
    if pd.isna(val) or str(val).strip() == "":
        return "NULL"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def sql_date(val: object) -> str:
    if pd.isna(val) or str(val).strip() == "":
        return "NULL"
    return f"DATE '{str(val).strip()[:10]}'"


def generate_oracle_load_sql() -> Path:
    df_sup = pd.read_csv(CLEAN_DIR / "dim_supplier.csv")
    df_prod = pd.read_csv(CLEAN_DIR / "dim_product.csv")
    df_wh = pd.read_csv(CLEAN_DIR / "dim_warehouse.csv")
    df_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    df_fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")

    lines: list[str] = [
        "-- =============================================================================",
        "-- Project 26: Supplier Delivery Performance Dashboard",
        "-- Script: 02_load_data.sql",
        "-- Purpose: Pure-Oracle INSERT statements for dimensions and FACT_PO_LINES.",
        "--          Compatible with Oracle FreeSQL, SQL Developer, and SQL*Plus.",
        "-- =============================================================================",
        "SET DEFINE OFF;",
        "",
        "-- 1. Load DIM_SUPPLIER (20 rows)",
    ]
    for _, r in df_sup.iterrows():
        lines.append(
            "INSERT INTO DIM_SUPPLIER (supplier_id, supplier_code, supplier_name, supplier_tier, "
            "region, country, contract_sla_otif_pct, lead_time_target_days, is_active) VALUES ("
            f"{sql_num(r['supplier_id'])}, {sql_str(r['supplier_code'])}, {sql_str(r['supplier_name'])}, "
            f"{sql_str(r['supplier_tier'])}, {sql_str(r['region'])}, {sql_str(r['country'])}, "
            f"{sql_num(r['contract_sla_otif_pct'])}, {sql_num(r['lead_time_target_days'])}, {sql_str(r['is_active'])});"
        )

    lines.append("\n-- 2. Load DIM_PRODUCT (40 rows)")
    for _, r in df_prod.iterrows():
        lines.append(
            "INSERT INTO DIM_PRODUCT (product_id, sku_code, product_name, category, sub_category, "
            "unit_of_measure, standard_unit_cost) VALUES ("
            f"{sql_num(r['product_id'])}, {sql_str(r['sku_code'])}, {sql_str(r['product_name'])}, "
            f"{sql_str(r['category'])}, {sql_str(r['sub_category'])}, {sql_str(r['unit_of_measure'])}, "
            f"{sql_num(r['standard_unit_cost'])});"
        )

    lines.append("\n-- 3. Load DIM_WAREHOUSE (4 rows)")
    for _, r in df_wh.iterrows():
        lines.append(
            "INSERT INTO DIM_WAREHOUSE (warehouse_id, warehouse_code, warehouse_name, region, country) VALUES ("
            f"{sql_num(r['warehouse_id'])}, {sql_str(r['warehouse_code'])}, {sql_str(r['warehouse_name'])}, "
            f"{sql_str(r['region'])}, {sql_str(r['country'])});"
        )

    lines.append(f"\n-- 4. Load DIM_DATE ({len(df_date)} rows)")
    for _, r in df_date.iterrows():
        lines.append(
            "INSERT INTO DIM_DATE (date_key, full_date, year_num, quarter_num, month_num, "
            "month_name, year_month, week_of_year, is_weekend) VALUES ("
            f"{sql_num(r['date_key'])}, {sql_date(r['full_date'])}, {sql_num(r['year_num'])}, "
            f"{sql_num(r['quarter_num'])}, {sql_num(r['month_num'])}, {sql_str(r['month_name'])}, "
            f"{sql_str(r['year_month'])}, {sql_num(r['week_of_year'])}, {sql_str(r['is_weekend'])});"
        )

    lines.append(f"\n-- 5. Load FACT_PO_LINES ({len(df_fact)} rows)")
    for _, r in df_fact.iterrows():
        lines.append(
            "INSERT INTO FACT_PO_LINES (po_line_key, po_number, po_line_number, supplier_id, product_id, "
            "warehouse_id, order_date_key, promised_date_key, actual_delivery_date_key, order_date, "
            "promised_date, actual_delivery_date, ordered_qty, delivered_qty, unit_price, order_value, "
            "delivered_value, po_status, shipment_count, is_split_shipment, is_short_shipped, "
            "is_partial_shipment, is_due_for_otif, is_on_time, is_in_full, is_otif, is_early, is_late, "
            "delivery_variance_days, actual_lead_time_days, delivery_timing_bucket) VALUES ("
            f"{sql_num(r['po_line_key'])}, {sql_str(r['po_number'])}, {sql_num(r['po_line_number'])}, "
            f"{sql_num(r['supplier_id'])}, {sql_num(r['product_id'])}, {sql_num(r['warehouse_id'])}, "
            f"{sql_num(r['order_date_key'])}, {sql_num(r['promised_date_key'])}, {sql_num(r['actual_delivery_date_key'])}, "
            f"{sql_date(r['order_date'])}, {sql_date(r['promised_date'])}, {sql_date(r['actual_delivery_date'])}, "
            f"{sql_num(r['ordered_qty'])}, {sql_num(r['delivered_qty'])}, {sql_num(r['unit_price'])}, "
            f"{sql_num(r['order_value'])}, {sql_num(r['delivered_value'])}, {sql_str(r['po_status'])}, "
            f"{sql_num(r['shipment_count'])}, {sql_num(r['is_split_shipment'])}, {sql_num(r['is_short_shipped'])}, "
            f"{sql_num(r['is_partial_shipment'])}, {sql_num(r['is_due_for_otif'])}, {sql_num(r['is_on_time'])}, "
            f"{sql_num(r['is_in_full'])}, {sql_num(r['is_otif'])}, {sql_num(r['is_early'])}, {sql_num(r['is_late'])}, "
            f"{sql_num(r['delivery_variance_days'])}, {sql_num(r['actual_lead_time_days'])}, {sql_str(r['delivery_timing_bucket'])});"
        )

    lines.append("\nCOMMIT;")
    OUT_SQL.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote pure-Oracle INSERT script: {OUT_SQL} ({len(lines)} lines)")
    return OUT_SQL


if __name__ == "__main__":
    generate_oracle_load_sql()
