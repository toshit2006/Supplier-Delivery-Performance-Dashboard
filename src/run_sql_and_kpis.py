"""Build SQLite database from `sql/sqlite/schema.sql`, load cleaned CSVs, execute all queries
in `sql/sqlite/queries.sql`, export CSV results to `reports/sql_results/`, and write `reports/kpis.json`.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
DB_PATH = ROOT_DIR / "data" / "supplier_delivery.db"
SCHEMA_PATH = ROOT_DIR / "sql" / "sqlite" / "schema.sql"
QUERIES_PATH = ROOT_DIR / "sql" / "sqlite" / "queries.sql"
REPORTS_DIR = ROOT_DIR / "reports"
SQL_OUT_DIR = REPORTS_DIR / "sql_results"


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split queries.sql into (query_name, sql_statement) blocks using `-- Q*:` headers."""
    blocks = []
    cur_name = None
    cur_lines: list[str] = []
    for line in sql_text.splitlines():
        if line.startswith("-- Q"):
            if cur_name and cur_lines:
                stmt = "\n".join(cur_lines).strip().rstrip(";")
                if stmt:
                    blocks.append((cur_name, stmt))
            cur_name = line.split(":", 1)[0].replace("-- ", "").strip()
            cur_lines = []
        else:
            cur_lines.append(line)
    if cur_name and cur_lines:
        stmt = "\n".join(cur_lines).strip().rstrip(";")
        if stmt:
            blocks.append((cur_name, stmt))
    return blocks


def run_sql_pipeline() -> dict[str, object]:
    """Create SQLite DB, load cleaned Star Schema tables, run queries, and write reports."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    SQL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        table_files = [
            ("DIM_SUPPLIER", "dim_supplier.csv"),
            ("DIM_PRODUCT", "dim_product.csv"),
            ("DIM_WAREHOUSE", "dim_warehouse.csv"),
            ("DIM_DATE", "dim_date.csv"),
            ("FACT_PO_LINES", "fact_po_lines.csv"),
            ("FACT_SHIPMENT_RECEIPTS", "fact_shipment_receipts.csv"),
            ("ETL_DATA_QUALITY_LOG", "dq_exceptions.csv"),
        ]
        for tbl, fname in table_files:
            df = pd.read_csv(CLEAN_DIR / fname)
            df.to_sql(tbl, conn, if_exists="append", index=False)

        named_queries = parse_named_queries(QUERIES_PATH.read_text(encoding="utf-8"))
        query_outputs: dict[str, pd.DataFrame] = {}
        for qname, sql_stmt in named_queries:
            res_df = pd.read_sql_query(sql_stmt, conn)
            res_df.to_csv(SQL_OUT_DIR / f"{qname}.csv", index=False)
            query_outputs[qname] = res_df

        # Build reports/kpis.json from verified SQL + Python metrics
        q1 = query_outputs["Q1_executive_kpis"].iloc[0].to_dict()
        q2 = query_outputs["Q2_supplier_scorecard"]
        fact = pd.read_csv(CLEAN_DIR / "fact_po_lines.csv")
        kpis = {
            "snapshot_cutoff_date": "2026-10-31",
            "total_po_lines": int(len(fact)),
            "due_po_lines": int(q1["due_po_lines"]),
            "completed_po_lines": int((fact["po_status"] == "COMPLETED").sum()),
            "overdue_missing_lines": int((fact["po_status"] == "OVERDUE_MISSING").sum()),
            "open_in_transit_lines": int((fact["po_status"] == "OPEN_IN_TRANSIT").sum()),
            "cancelled_lines": int((fact["po_status"] == "CANCELLED").sum()),
            "early_delivery_lines": int(fact["is_early"].sum()),
            "split_shipment_lines": int(fact["is_split_shipment"].sum()),
            "short_shipped_lines": int(fact["is_short_shipped"].sum()),
            "on_time_pct": float(q1["on_time_pct"]),
            "in_full_pct": float(q1["in_full_pct"]),
            "otif_pct": float(q1["otif_pct"]),
            "fill_rate_pct": float(q1["fill_rate_pct"]),
            "total_due_value": float(q1["total_due_value"]),
            "at_risk_value": float(q1["at_risk_value"]),
            "top_supplier": {
                "code": str(q2.iloc[0]["supplier_code"]),
                "name": str(q2.iloc[0]["supplier_name"]),
                "composite_score": float(q2.iloc[0]["composite_score"]),
                "otif_pct": float(q2.iloc[0]["otif_pct"]),
            },
            "bottom_supplier": {
                "code": str(q2.iloc[-1]["supplier_code"]),
                "name": str(q2.iloc[-1]["supplier_name"]),
                "composite_score": float(q2.iloc[-1]["composite_score"]),
                "otif_pct": float(q2.iloc[-1]["otif_pct"]),
            },
            "tier_counts": q2["performance_tier"].value_counts().to_dict(),
        }
        (REPORTS_DIR / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
        print(f"SQLite DB built & {len(named_queries)} queries exported to {SQL_OUT_DIR}")
        return kpis
    finally:
        conn.close()


if __name__ == "__main__":
    run_sql_pipeline()
