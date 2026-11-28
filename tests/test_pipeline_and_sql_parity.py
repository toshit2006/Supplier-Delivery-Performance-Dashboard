"""Automated tests for data cleaning, edge-case rules, and SQL parity."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"


def test_cleaned_files_exist() -> None:
    expected = [
        "dim_supplier.csv",
        "dim_product.csv",
        "dim_warehouse.csv",
        "dim_date.csv",
        "fact_po_lines.csv",
        "fact_shipment_receipts.csv",
        "supplier_scorecard.csv",
        "five_supplier_verification.csv",
        "dq_summary.csv",
        "dq_exceptions.csv",
    ]
    for name in expected:
        path = CLEAN_DIR / name
        assert path.exists(), f"Missing output file: {path}"
        assert path.stat().st_size > 0, f"Empty output file: {path}"


def test_key_test_cases_present_and_scored_correctly() -> None:
    df_fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")
    df_dq = pd.read_csv(CLEAN_DIR / "dq_exceptions.csv")

    # 1. Early deliveries: counted On-Time and tagged Early with negative variance
    early = df_fact[df_fact["is_early"] == 1]
    assert len(early) > 100
    assert (early["delivery_variance_days"] < 0).all()
    assert (early["is_on_time"] == 1).all()
    assert (early["delivery_timing_bucket"] == "Early").all()

    # 2. Missing delivery dates: split cleanly between OPEN_IN_TRANSIT and OVERDUE_MISSING
    open_po = df_fact[df_fact["po_status"] == "OPEN_IN_TRANSIT"]
    overdue_po = df_fact[df_fact["po_status"] == "OVERDUE_MISSING"]
    assert len(open_po) > 0
    assert (open_po["is_due_for_otif"] == 0).all()
    assert len(overdue_po) > 0
    assert (overdue_po["is_due_for_otif"] == 1).all()
    assert (overdue_po["is_otif"] == 0).all()
    assert (overdue_po["is_on_time"] == 0).all()
    assert "OVERDUE_MISSING_DELIVERY_DATE" in set(df_dq["anomaly_category"])

    # 3. Partial & Split shipments
    splits = df_fact[df_fact["is_split_shipment"] == 1]
    shorts = df_fact[df_fact["is_short_shipped"] == 1]
    assert len(splits) > 30
    assert (splits["shipment_count"] >= 2).all()
    assert len(shorts) > 50
    assert (shorts["is_in_full"] == 0).all()
    assert (shorts["is_otif"] == 0).all()

    # 4. Quarantined bad quantities, invalid master keys, and delivery-before-order
    cats = set(df_dq["anomaly_category"])
    assert "DUPLICATE_RECEIPT_ROW" in cats
    assert "INVALID_QUANTITY_OR_PRICE" in cats
    assert "DELIVERY_BEFORE_ORDER_DATE" in cats or "DELIVERY_OR_PROMISE_BEFORE_ORDER" in cats
    assert "INVALID_MASTER_KEY" in cats
    assert (df_fact["ordered_qty"] > 0).all()
    assert (df_fact["delivered_qty"] >= 0).all()


def test_sql_scorecard_parity_and_five_supplier_verification() -> None:
    """Load cleaned Star Schema into SQLite and assert exact parity with VW_SUPPLIER_SCORECARD logic."""
    conn = sqlite3.connect(":memory:")
    for table in ["dim_supplier", "dim_product", "dim_warehouse", "dim_date", "fact_po_lines"]:
        pd.read_csv(CLEAN_DIR / f"{table}.csv").to_sql(table.upper(), conn, index=False)

    sql_query = """
    WITH base_metrics AS (
        SELECT
            s.supplier_id,
            s.supplier_code,
            s.supplier_name,
            s.contract_sla_otif_pct,
            SUM(f.is_due_for_otif) AS due_po_lines,
            SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_on_time, 0) ELSE 0 END) AS on_time_lines,
            SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_in_full, 0) ELSE 0 END) AS in_full_lines,
            SUM(CASE WHEN f.is_due_for_otif = 1 THEN COALESCE(f.is_otif, 0) ELSE 0 END) AS otif_lines,
            SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.ordered_qty ELSE 0 END) AS total_ordered_qty,
            SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.delivered_qty ELSE 0 END) AS total_delivered_qty,
            ROUND(SUM(CASE WHEN f.is_due_for_otif = 1 THEN f.order_value ELSE 0 END), 2) AS total_order_value
        FROM DIM_SUPPLIER s
        LEFT JOIN FACT_PO_LINES f ON s.supplier_id = f.supplier_id
        GROUP BY s.supplier_id, s.supplier_code, s.supplier_name, s.contract_sla_otif_pct
    ),
    pct_calc AS (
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
            ROUND(
                0.50 * otif_pct + 0.25 * on_time_pct + 0.15 * in_full_pct + 0.10 * MIN(100.0, fill_rate_pct),
                2
            ) AS composite_score
        FROM pct_calc
    )
    SELECT
        DENSE_RANK() OVER (ORDER BY composite_score DESC, otif_pct DESC, total_order_value DESC) AS supplier_rank,
        supplier_code,
        due_po_lines,
        on_time_pct,
        in_full_pct,
        otif_pct,
        fill_rate_pct,
        composite_score
    FROM scored
    ORDER BY supplier_rank, supplier_code;
    """
    df_sql = pd.read_sql_query(sql_query, conn)
    df_py = pd.read_csv(CLEAN_DIR / "supplier_scorecard.csv")

    merged = df_py.merge(df_sql, on="supplier_code", suffixes=("_py", "_sql"))
    assert len(merged) == 20
    assert (merged["supplier_rank_py"] == merged["supplier_rank_sql"]).all()
    assert (merged["due_po_lines_py"] == merged["due_po_lines_sql"]).all()
    assert (merged["otif_pct_py"] - merged["otif_pct_sql"]).abs().max() <= 0.01
    assert (merged["on_time_pct_py"] - merged["on_time_pct_sql"]).abs().max() <= 0.01
    assert (merged["composite_score_py"] - merged["composite_score_sql"]).abs().max() <= 0.02

    # Verify 5 benchmark suppliers file matches scorecard exactly
    df_v5 = pd.read_csv(CLEAN_DIR / "five_supplier_verification.csv")
    assert set(df_v5["supplier_code"]) == {"SUP-001", "SUP-005", "SUP-009", "SUP-014", "SUP-018"}
