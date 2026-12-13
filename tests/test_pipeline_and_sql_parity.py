"""Automated verification tests for data integrity, edge cases, referential integrity, and SQL parity.

Exports `reports/test_results.csv` with PASS/FAIL per test case.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
REPORTS_DIR = ROOT_DIR / "reports"
TEST_RESULTS_CSV = REPORTS_DIR / "test_results.csv"


def _record_result(name: str, passed: bool, details: str) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    row = {"test_case": name, "status": "PASS" if passed else "FAIL", "details": details}
    if TEST_RESULTS_CSV.exists():
        df = pd.read_csv(TEST_RESULTS_CSV)
        df = df[df["test_case"] != name]
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    else:
        df = pd.DataFrame([row])
    df.to_csv(TEST_RESULTS_CSV, index=False)
    print(f"[{row['status']}] {name}: {details}")


def test_cleaned_files_and_required_columns_exist() -> None:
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
        "data_quality_log.csv",
        "dq_exceptions.csv",
    ]
    missing = [f for f in expected if not (CLEAN_DIR / f).exists() or (CLEAN_DIR / f).stat().st_size == 0]
    passed = len(missing) == 0
    _record_result("cleaned_files_exist", passed, f"Verified {len(expected)} cleaned CSV deliverables")
    assert passed, f"Missing or empty cleaned files: {missing}"


def test_no_duplicate_keys_nulls_or_invalid_ranges() -> None:
    df_fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")
    df_sup = pd.read_csv(CLEAN_DIR / "dim_supplier.csv")
    df_prod = pd.read_csv(CLEAN_DIR / "dim_product.csv")
    df_wh = pd.read_csv(CLEAN_DIR / "dim_warehouse.csv")
    df_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    no_dup_pk = df_fact["po_line_key"].is_unique
    no_dup_nat = not df_fact.duplicated(subset=["po_number", "po_line_number"]).any()
    req_cols = ["po_line_key", "po_number", "supplier_id", "product_id", "warehouse_id", "ordered_qty", "delivered_qty", "order_value", "po_status"]
    no_missing_req = not df_fact[req_cols].isna().any().any()
    valid_ranges = bool((df_fact["ordered_qty"] > 0).all() and (df_fact["delivered_qty"] >= 0).all() and (df_fact["unit_price"] > 0).all())

    # Referential integrity: every fact row has a matching dimension row
    ri_sup = df_fact["supplier_id"].isin(df_sup["supplier_id"]).all()
    ri_prod = df_fact["product_id"].isin(df_prod["product_id"]).all()
    ri_wh = df_fact["warehouse_id"].isin(df_wh["warehouse_id"]).all()
    ri_ord = df_fact["order_date_key"].isin(df_date["date_key"]).all()
    ri_prom = df_fact["promised_date_key"].isin(df_date["date_key"]).all()
    ri_ok = bool(ri_sup and ri_prod and ri_wh and ri_ord and ri_prom)

    passed = bool(no_dup_pk and no_dup_nat and no_missing_req and valid_ranges and ri_ok)
    _record_result("keys_nulls_ranges_and_referential_integrity", passed, f"Checked {len(df_fact)} PO lines across 4 dimensions")
    assert passed


def test_key_test_cases_present_and_scored_correctly() -> None:
    df_fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")
    df_dq = pd.read_csv(CLEAN_DIR / "dq_exceptions.csv")

    early = df_fact[df_fact["is_early"] == 1]
    open_po = df_fact[df_fact["po_status"] == "OPEN_IN_TRANSIT"]
    overdue_po = df_fact[df_fact["po_status"] == "OVERDUE_MISSING"]
    splits = df_fact[df_fact["is_split_shipment"] == 1]
    shorts = df_fact[df_fact["is_short_shipped"] == 1]
    cats = set(df_dq["anomaly_category"])

    checks = [
        len(early) > 100 and (early["delivery_variance_days"] < 0).all() and (early["is_on_time"] == 1).all(),
        len(open_po) > 0 and (open_po["is_due_for_otif"] == 0).all(),
        len(overdue_po) > 0 and (overdue_po["is_due_for_otif"] == 1).all() and (overdue_po["is_otif"] == 0).all(),
        len(splits) > 30 and (splits["shipment_count"] >= 2).all(),
        len(shorts) > 50 and (shorts["is_in_full"] == 0).all() and (shorts["is_otif"] == 0).all(),
        "DUPLICATE_RECEIPT_ROW" in cats and "INVALID_QUANTITY_OR_PRICE" in cats and "INVALID_MASTER_KEY" in cats,
    ]
    passed = all(checks)
    _record_result(
        "procurement_edge_cases",
        passed,
        f"Early={len(early)}, OverdueMissing={len(overdue_po)}, Open={len(open_po)}, Split={len(splits)}, Short={len(shorts)}",
    )
    assert passed


def test_sql_scorecard_parity_and_totals() -> None:
    """Verify SQL totals, supplier scorecard parity, 5-supplier verification, and SQL query CSV exports."""
    db_path = ROOT_DIR / "data" / "supplier_delivery.db"
    assert db_path.exists(), "Run src/run_sql_and_kpis.py first to build SQLite DB"

    conn = sqlite3.connect(db_path)
    try:
        q_tot = pd.read_sql_query(
            "SELECT COUNT(*) AS n, ROUND(SUM(order_value), 2) AS val FROM FACT_PO_LINES WHERE is_due_for_otif = 1",
            conn,
        )
    finally:
        conn.close()

    df_fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")
    due = df_fact[df_fact["is_due_for_otif"] == 1]
    py_total_val = round(float(due["order_value"].sum()), 2)
    sql_total_val = float(q_tot.iloc[0]["val"])

    df_py = pd.read_csv(CLEAN_DIR / "supplier_scorecard.csv")
    df_sql = pd.read_csv(REPORTS_DIR / "sql_results" / "Q2_supplier_scorecard.csv")
    merged = df_py.merge(df_sql, on="supplier_code", suffixes=("_py", "_sql"))

    df_v5 = pd.read_csv(CLEAN_DIR / "five_supplier_verification.csv")
    kpis = json.loads((REPORTS_DIR / "kpis.json").read_text(encoding="utf-8"))

    passed = bool(
        abs(py_total_val - sql_total_val) <= 0.01
        and len(merged) == 20
        and (merged["supplier_rank_py"] == merged["supplier_rank_sql"]).all()
        and (merged["composite_score_py"] - merged["composite_score_sql"]).abs().max() <= 0.02
        and set(df_v5["supplier_code"]) == {"SUP-001", "SUP-005", "SUP-009", "SUP-014", "SUP-018"}
        and abs(kpis["otif_pct"] - round(float(due["is_otif"].mean() * 100.0), 2)) <= 0.01
    )
    _record_result(
        "python_sql_parity_and_5_suppliers",
        passed,
        f"DueTotal=${py_total_val:,.2f} == SQL(${sql_total_val:,.2f}); max score diff={(merged['composite_score_py'] - merged['composite_score_sql']).abs().max():.4f}",
    )
    assert passed
