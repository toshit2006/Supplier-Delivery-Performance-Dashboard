"""Clean raw Purchase Order receipts, enforce business rules, and compute OTIF & Supplier Scorecards.

Reads CSV files from `data/raw/`, applies data-quality validations, quarantines invalid
rows, rolls up split-shipment receipts to PO-line grain, builds conformed Star Schema
tables (`dim_*`, `fact_*`) in `data/cleaned/`, and outputs SQL-parity KPI scorecards.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

SNAPSHOT_DATE = pd.Timestamp("2026-10-31")
BENCHMARK_SUPPLIERS = ["SUP-001", "SUP-005", "SUP-009", "SUP-014", "SUP-018"]

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d-%b-%Y", "%Y/%m/%d")


def parse_mixed_date(val: object) -> tuple[pd.Timestamp | pd.NaT, bool]:
    """Parse multi-format date strings into Timestamp. Returns (timestamp, was_non_iso)."""
    if pd.isna(val):
        return pd.NaT, False
    text = str(val).strip()
    if not text:
        return pd.NaT, False
    for idx, fmt in enumerate(DATE_FORMATS):
        try:
            dt = datetime.strptime(text, fmt)
            return pd.Timestamp(dt.date()), (idx > 0)
        except ValueError:
            continue
    return pd.NaT, False


def classify_tier(score: float) -> str:
    """Map composite score (0-100) to Procurement Performance Tier."""
    if score >= 90.0:
        return "Platinum"
    if score >= 80.0:
        return "Gold"
    if score >= 65.0:
        return "Silver"
    return "At-Risk"


def classify_timing_bucket(po_status: str, variance_days: float | None) -> str:
    """Assign human-readable delivery timing category."""
    if po_status == "CANCELLED":
        return "Cancelled"
    if po_status == "OPEN_IN_TRANSIT":
        return "Open In-Transit"
    if po_status == "OVERDUE_MISSING":
        return "Overdue Missing Receipt"
    if variance_days is None or pd.isna(variance_days):
        return "Unknown"
    if variance_days < 0:
        return "Early"
    if variance_days == 0:
        return "Exact On-Time"
    if variance_days <= 3:
        return "Late (1-3d)"
    if variance_days <= 7:
        return "Late (4-7d)"
    return "Late (>7d)"


def build_dim_date(start_dt: date, end_dt: date) -> pd.DataFrame:
    """Create conformed calendar dimension table."""
    dates = pd.date_range(start=start_dt, end=end_dt, freq="D")
    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year_num": dates.year,
            "quarter_num": dates.quarter,
            "month_num": dates.month,
            "month_name": dates.strftime("%b"),
            "year_month": dates.strftime("%Y-%m"),
            "week_of_year": dates.isocalendar().week.astype(int).values,
            "is_weekend": np.where(dates.day_of_week >= 5, "Y", "N"),
        }
    )


def run_cleaning_and_scoring() -> dict[str, object]:
    """Execute end-to-end Python cleaning, scoring, and Star Schema CSV export."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    df_sup = pd.read_csv(RAW_DIR / "suppliers_raw.csv")
    df_prod = pd.read_csv(RAW_DIR / "products_raw.csv")
    df_wh = pd.read_csv(RAW_DIR / "warehouses_raw.csv")
    df_raw = pd.read_csv(RAW_DIR / "purchase_orders_raw.csv", dtype=str)

    raw_row_count = len(df_raw)
    dq_exceptions: list[dict] = []

    # 1. Exact duplicate receipt removal
    dup_mask = df_raw.duplicated(keep="first")
    for _, r in df_raw[dup_mask].iterrows():
        dq_exceptions.append(
            {
                "source_record_id": r["record_id"],
                "po_number": r["po_number"],
                "supplier_code": r.get("supplier_code", ""),
                "anomaly_category": "DUPLICATE_RECEIPT_ROW",
                "severity": "MEDIUM",
                "action_taken": "DEDUPLICATED",
                "raw_details": f"Exact duplicate of {r['po_number']} line {r['po_line_number']} inst {r['installment_no']}",
            }
        )
    df = df_raw[~dup_mask].copy()
    dedup_dropped = int(dup_mask.sum())

    # 2. Text normalization & numeric parsing
    df["supplier_code"] = df["supplier_code"].fillna("").str.strip().str.upper()
    df["sku_code"] = df["sku_code"].fillna("").str.strip().str.upper()
    df["warehouse_code"] = df["warehouse_code"].fillna("").str.strip().str.upper()
    df["po_number"] = df["po_number"].fillna("").str.strip().str.upper()
    df["po_line_number"] = pd.to_numeric(df["po_line_number"], errors="coerce").fillna(0).astype(int)
    df["installment_no"] = pd.to_numeric(df["installment_no"], errors="coerce").fillna(1).astype(int)
    df["ordered_qty"] = pd.to_numeric(df["ordered_qty"], errors="coerce")
    df["received_qty"] = pd.to_numeric(df["received_qty"], errors="coerce")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df["po_status_norm"] = df["po_status_raw"].fillna("").str.strip().str.upper()

    # Track text standardization count against canonical supplier names
    sup_name_map = dict(zip(df_sup["supplier_code"], df_sup["supplier_name"]))
    sup_id_map = dict(zip(df_sup["supplier_code"], df_sup["supplier_id"]))
    prod_id_map = dict(zip(df_prod["sku_code"], df_prod["product_id"]))
    wh_id_map = dict(zip(df_wh["warehouse_code"], df_wh["warehouse_id"]))

    dirty_name_mask = (
        df["supplier_code"].isin(sup_name_map)
        & (df["supplier_name_raw"].fillna("") != df["supplier_code"].map(sup_name_map))
    )
    dirty_names_standardized = int(dirty_name_mask.sum())

    # Parse dates & track non-ISO formats fixed
    parsed_order = df["order_date_raw"].apply(parse_mixed_date)
    parsed_prom = df["promised_date_raw"].apply(parse_mixed_date)
    parsed_actual = df["actual_delivery_date_raw"].apply(parse_mixed_date)

    df["order_date"] = [p[0] for p in parsed_order]
    df["promised_date"] = [p[0] for p in parsed_prom]
    df["actual_delivery_date"] = [p[0] for p in parsed_actual]
    non_iso_dates_fixed = int(
        sum(p[1] for p in parsed_order)
        + sum(p[1] for p in parsed_prom)
        + sum(p[1] for p in parsed_actual)
    )

    # 3. Validate Master Keys, Quantities, and Date Sequences
    keep_mask = pd.Series(True, index=df.index)

    invalid_key_mask = (
        ~df["supplier_code"].isin(sup_id_map)
        | ~df["sku_code"].isin(prod_id_map)
        | ~df["warehouse_code"].isin(wh_id_map)
    )
    for _, r in df[invalid_key_mask].iterrows():
        dq_exceptions.append(
            {
                "source_record_id": r["record_id"],
                "po_number": r["po_number"],
                "supplier_code": r["supplier_code"] or "MISSING",
                "anomaly_category": "INVALID_MASTER_KEY",
                "severity": "HIGH",
                "action_taken": "QUARANTINED",
                "raw_details": f"Unmapped key supplier={r['supplier_code']} sku={r['sku_code']} wh={r['warehouse_code']}",
            }
        )
    keep_mask &= ~invalid_key_mask

    invalid_qty_mask = (
        keep_mask
        & (
            df["ordered_qty"].isna()
            | (df["ordered_qty"] <= 0)
            | df["received_qty"].isna()
            | (df["received_qty"] < 0)
            | df["unit_price"].isna()
            | (df["unit_price"] <= 0)
        )
    )
    for _, r in df[invalid_qty_mask].iterrows():
        dq_exceptions.append(
            {
                "source_record_id": r["record_id"],
                "po_number": r["po_number"],
                "supplier_code": r["supplier_code"],
                "anomaly_category": "INVALID_QUANTITY_OR_PRICE",
                "severity": "HIGH",
                "action_taken": "QUARANTINED",
                "raw_details": f"ordered_qty={r['ordered_qty']}, received_qty={r['received_qty']}, unit_price={r['unit_price']}",
            }
        )
    keep_mask &= ~invalid_qty_mask

    invalid_date_mask = (
        keep_mask
        & (
            df["order_date"].isna()
            | df["promised_date"].isna()
            | (df["promised_date"] < df["order_date"])
            | (df["actual_delivery_date"].notna() & (df["actual_delivery_date"] < df["order_date"]))
        )
    )
    for _, r in df[invalid_date_mask].iterrows():
        dq_exceptions.append(
            {
                "source_record_id": r["record_id"],
                "po_number": r["po_number"],
                "supplier_code": r["supplier_code"],
                "anomaly_category": "DELIVERY_OR_PROMISE_BEFORE_ORDER",
                "severity": "HIGH",
                "action_taken": "QUARANTINED",
                "raw_details": f"order={r['order_date_raw']}, promised={r['promised_date_raw']}, actual={r['actual_delivery_date_raw']}",
            }
        )
    keep_mask &= ~invalid_date_mask

    df_valid = df[keep_mask].copy()
    quarantined_count = int((~keep_mask).sum())

    # Assign foreign keys
    df_valid["supplier_id"] = df_valid["supplier_code"].map(sup_id_map)
    df_valid["product_id"] = df_valid["sku_code"].map(prod_id_map)
    df_valid["warehouse_id"] = df_valid["warehouse_code"].map(wh_id_map)

    # 4. Aggregate receipts to PO-Line grain (handles split/partial installments accurately)
    grouped_rows: list[dict] = []
    receipt_rows_out: list[dict] = []

    df_valid = df_valid.sort_values(["po_number", "po_line_number", "installment_no", "record_id"]).reset_index(drop=True)

    po_line_key = 0
    receipt_key = 0

    for (po_num, line_no), grp in df_valid.groupby(["po_number", "po_line_number"], sort=True):
        po_line_key += 1
        first = grp.iloc[0]

        ordered_qty = int(first["ordered_qty"])
        unit_price = float(first["unit_price"])
        order_dt = first["order_date"]
        promised_dt = first["promised_date"]
        statuses = set(grp["po_status_norm"])

        has_actual_dates = grp["actual_delivery_date"].notna().any()
        delivered_qty = int(grp["received_qty"].sum())
        final_delivery_dt = grp["actual_delivery_date"].max() if has_actual_dates else pd.NaT

        if any(s.startswith("CANCEL") for s in statuses):
            po_status = "CANCELLED"
            shipment_count = 0
        elif pd.isna(final_delivery_dt):
            shipment_count = 0
            if promised_dt >= SNAPSHOT_DATE:
                po_status = "OPEN_IN_TRANSIT"
            else:
                po_status = "OVERDUE_MISSING"
                dq_exceptions.append(
                    {
                        "source_record_id": first["record_id"],
                        "po_number": po_num,
                        "supplier_code": first["supplier_code"],
                        "anomaly_category": "OVERDUE_MISSING_DELIVERY_DATE",
                        "severity": "MEDIUM",
                        "action_taken": "FLAGGED_SLA_FAIL",
                        "raw_details": f"Promised {promised_dt.strftime('%Y-%m-%d')} < cutoff {SNAPSHOT_DATE.strftime('%Y-%m-%d')} with null receipt date",
                    }
                )
        else:
            po_status = "COMPLETED"
            shipment_count = int((grp["received_qty"] > 0).sum())

        is_split = 1 if (po_status == "COMPLETED" and shipment_count > 1) else 0
        is_short = 1 if (po_status == "COMPLETED" and delivered_qty < ordered_qty) else 0
        is_partial = 1 if (is_split == 1 or is_short == 1) else 0
        is_due = 1 if po_status in ("COMPLETED", "OVERDUE_MISSING") else 0

        if po_status == "COMPLETED":
            variance_days = int((final_delivery_dt - promised_dt).days)
            lead_time_days = int((final_delivery_dt - order_dt).days)
            is_on_time = 1 if variance_days <= 0 else 0
            is_in_full = 1 if delivered_qty >= ordered_qty else 0
            is_otif = 1 if (is_on_time == 1 and is_in_full == 1) else 0
            is_early = 1 if variance_days < 0 else 0
            is_late = 1 if variance_days > 0 else 0
        elif po_status == "OVERDUE_MISSING":
            variance_days = int((SNAPSHOT_DATE - promised_dt).days)
            lead_time_days = None
            is_on_time = 0
            is_in_full = 0
            is_otif = 0
            is_early = 0
            is_late = 1
        else:
            variance_days = None
            lead_time_days = None
            is_on_time = None
            is_in_full = None
            is_otif = None
            is_early = 0
            is_late = 0

        order_val = round(ordered_qty * unit_price, 2)
        delivered_val = round(delivered_qty * unit_price, 2)
        timing_bucket = classify_timing_bucket(po_status, variance_days)

        grouped_rows.append(
            {
                "po_line_key": po_line_key,
                "po_number": po_num,
                "po_line_number": int(line_no),
                "supplier_id": int(first["supplier_id"]),
                "product_id": int(first["product_id"]),
                "warehouse_id": int(first["warehouse_id"]),
                "order_date_key": int(order_dt.strftime("%Y%m%d")),
                "promised_date_key": int(promised_dt.strftime("%Y%m%d")),
                "actual_delivery_date_key": int(final_delivery_dt.strftime("%Y%m%d")) if pd.notna(final_delivery_dt) else None,
                "order_date": order_dt.strftime("%Y-%m-%d"),
                "promised_date": promised_dt.strftime("%Y-%m-%d"),
                "actual_delivery_date": final_delivery_dt.strftime("%Y-%m-%d") if pd.notna(final_delivery_dt) else "",
                "ordered_qty": ordered_qty,
                "delivered_qty": delivered_qty,
                "unit_price": round(unit_price, 2),
                "order_value": order_val,
                "delivered_value": delivered_val,
                "po_status": po_status,
                "shipment_count": shipment_count,
                "is_split_shipment": is_split,
                "is_short_shipped": is_short,
                "is_partial_shipment": is_partial,
                "is_due_for_otif": is_due,
                "is_on_time": is_on_time,
                "is_in_full": is_in_full,
                "is_otif": is_otif,
                "is_early": is_early,
                "is_late": is_late,
                "delivery_variance_days": variance_days,
                "actual_lead_time_days": lead_time_days,
                "delivery_timing_bucket": timing_bucket,
            }
        )

        # Preserve shipment receipt child rows for drill-down into split deliveries
        if po_status == "COMPLETED":
            for _, rr in grp.iterrows():
                if rr["received_qty"] > 0 and pd.notna(rr["actual_delivery_date"]):
                    receipt_key += 1
                    receipt_rows_out.append(
                        {
                            "receipt_key": receipt_key,
                            "po_line_key": po_line_key,
                            "receipt_id": rr["record_id"],
                            "po_number": po_num,
                            "po_line_number": int(line_no),
                            "installment_no": int(rr["installment_no"]),
                            "receipt_date": rr["actual_delivery_date"].strftime("%Y-%m-%d"),
                            "received_qty": int(rr["received_qty"]),
                            "carrier_name": str(rr["carrier_name"]).strip(),
                        }
                    )

    df_fact = pd.DataFrame(grouped_rows)
    df_receipts = pd.DataFrame(receipt_rows_out)
    df_dq_exceptions = pd.DataFrame(dq_exceptions)
    df_dq_exceptions.insert(0, "dq_log_id", range(1, len(df_dq_exceptions) + 1))

    # Build Date Dimension covering min order date through max promised/cutoff year end
    min_dt = pd.to_datetime(df_fact["order_date"]).min().date()
    max_dt = max(pd.to_datetime(df_fact["promised_date"]).max().date(), date(2026, 12, 31))
    df_date = build_dim_date(min_dt, max_dt)

    # 5. Compute Supplier Scorecard (exact match to Oracle SQL View VW_SUPPLIER_SCORECARD)
    score_rows: list[dict] = []
    for _, sup in df_sup.iterrows():
        sid = int(sup["supplier_id"])
        sub_all = df_fact[df_fact["supplier_id"] == sid]
        sub_due = sub_all[sub_all["is_due_for_otif"] == 1]
        sub_comp = sub_all[sub_all["po_status"] == "COMPLETED"]
        sub_late_comp = sub_comp[sub_comp["is_late"] == 1]

        due_n = len(sub_due)
        comp_n = len(sub_comp)
        on_time_n = int(sub_due["is_on_time"].sum())
        in_full_n = int(sub_due["is_in_full"].sum())
        otif_n = int(sub_due["is_otif"].sum())
        early_n = int(sub_comp["is_early"].sum())
        late_n = int(sub_due["is_late"].sum())
        overdue_missing_n = int((sub_all["po_status"] == "OVERDUE_MISSING").sum())
        open_n = int((sub_all["po_status"] == "OPEN_IN_TRANSIT").sum())
        cancelled_n = int((sub_all["po_status"] == "CANCELLED").sum())
        split_n = int(sub_comp["is_split_shipment"].sum())
        short_n = int(sub_comp["is_short_shipped"].sum())
        partial_n = int(sub_comp["is_partial_shipment"].sum())

        tot_ord_qty = int(sub_due["ordered_qty"].sum())
        tot_del_qty = int(sub_due["delivered_qty"].sum())
        tot_ord_val = round(float(sub_due["order_value"].sum()), 2)
        tot_del_val = round(float(sub_due["delivered_value"].sum()), 2)
        at_risk_val = round(float(sub_due[sub_due["is_otif"] == 0]["order_value"].sum()), 2)

        ot_pct = round((on_time_n / due_n * 100.0) if due_n else 0.0, 2)
        if_pct = round((in_full_n / due_n * 100.0) if due_n else 0.0, 2)
        otif_pct = round((otif_n / due_n * 100.0) if due_n else 0.0, 2)
        raw_fill_pct = round((tot_del_qty / tot_ord_qty * 100.0) if tot_ord_qty else 0.0, 2)
        capped_fill_pct = min(100.0, raw_fill_pct)
        early_pct = round((early_n / comp_n * 100.0) if comp_n else 0.0, 2)
        late_pct = round((late_n / due_n * 100.0) if due_n else 0.0, 2)
        avg_var_days = round(float(sub_comp["delivery_variance_days"].mean()) if comp_n else 0.0, 2)
        avg_delay_days = round(float(sub_late_comp["delivery_variance_days"].mean()) if len(sub_late_comp) else 0.0, 2)
        avg_lead_days = round(float(sub_comp["actual_lead_time_days"].mean()) if comp_n else 0.0, 2)

        comp_score = round(
            0.50 * otif_pct + 0.25 * ot_pct + 0.15 * if_pct + 0.10 * capped_fill_pct,
            2,
        )
        score_rows.append(
            {
                "supplier_id": sid,
                "supplier_code": sup["supplier_code"],
                "supplier_name": sup["supplier_name"],
                "supplier_tier": sup["supplier_tier"],
                "region": sup["region"],
                "country": sup["country"],
                "contract_sla_otif_pct": float(sup["contract_sla_otif_pct"]),
                "lead_time_target_days": int(sup["lead_time_target_days"]),
                "total_po_lines": len(sub_all),
                "due_po_lines": due_n,
                "completed_po_lines": comp_n,
                "overdue_missing_lines": overdue_missing_n,
                "open_lines": open_n,
                "cancelled_lines": cancelled_n,
                "on_time_lines": on_time_n,
                "in_full_lines": in_full_n,
                "otif_lines": otif_n,
                "early_lines": early_n,
                "late_lines": late_n,
                "split_shipment_lines": split_n,
                "short_shipped_lines": short_n,
                "partial_or_split_lines": partial_n,
                "on_time_pct": ot_pct,
                "in_full_pct": if_pct,
                "otif_pct": otif_pct,
                "fill_rate_pct": raw_fill_pct,
                "early_pct": early_pct,
                "late_pct": late_pct,
                "avg_variance_days": avg_var_days,
                "avg_delay_days_when_late": avg_delay_days,
                "avg_actual_lead_time_days": avg_lead_days,
                "total_ordered_qty": tot_ord_qty,
                "total_delivered_qty": tot_del_qty,
                "total_order_value": tot_ord_val,
                "delivered_value": tot_del_val,
                "at_risk_value": at_risk_val,
                "sla_gap_pct": round(otif_pct - float(sup["contract_sla_otif_pct"]), 2),
                "composite_score": comp_score,
                "performance_tier": classify_tier(comp_score),
            }
        )

    df_scorecard = pd.DataFrame(score_rows)
    df_scorecard = df_scorecard.sort_values(
        by=["composite_score", "otif_pct", "total_order_value"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    # Deterministic DENSE_RANK matching Oracle SQL
    rank_keys = list(
        zip(df_scorecard["composite_score"], df_scorecard["otif_pct"], df_scorecard["total_order_value"])
    )
    ranks = []
    current_rank = 0
    prev_key = None
    for k in rank_keys:
        if k != prev_key:
            current_rank += 1
            prev_key = k
        ranks.append(current_rank)
    df_scorecard.insert(0, "supplier_rank", ranks)

    # 6. Five-Supplier Verification Table
    df_verify5 = df_scorecard[df_scorecard["supplier_code"].isin(BENCHMARK_SUPPLIERS)].copy()
    df_verify5["ot_formula_check"] = df_verify5.apply(
        lambda r: f"{int(r['on_time_lines'])} / {int(r['due_po_lines'])} * 100 = {r['on_time_pct']:.2f}%",
        axis=1,
    )
    df_verify5["otif_formula_check"] = df_verify5.apply(
        lambda r: f"{int(r['otif_lines'])} / {int(r['due_po_lines'])} * 100 = {r['otif_pct']:.2f}%",
        axis=1,
    )
    df_verify5["score_formula_check"] = df_verify5.apply(
        lambda r: (
            f"0.50*{r['otif_pct']:.2f} + 0.25*{r['on_time_pct']:.2f} + "
            f"0.15*{r['in_full_pct']:.2f} + 0.10*{min(100.0, r['fill_rate_pct']):.2f} = {r['composite_score']:.2f}"
        ),
        axis=1,
    )

    # 7. Data-Quality Summary Table
    dq_summary_rows = [
        {"metric": "Raw receipt rows ingested", "count": raw_row_count, "notes": "Source data/raw/purchase_orders_raw.csv"},
        {"metric": "Exact duplicate rows removed", "count": dedup_dropped, "notes": "Deduplicated prior to aggregation"},
        {"metric": "Rows quarantined (invalid master key)", "count": int(invalid_key_mask.sum()), "notes": "Missing/unknown supplier or SKU"},
        {"metric": "Rows quarantined (invalid qty/price)", "count": int(invalid_qty_mask.sum()), "notes": "ordered_qty <= 0 or received_qty < 0"},
        {"metric": "Rows quarantined (delivery/promise < order)", "count": int(invalid_date_mask.sum()), "notes": "Impossible chronological dates"},
        {"metric": "Total rows quarantined", "count": quarantined_count, "notes": "Logged in dq_exceptions.csv"},
        {"metric": "Valid receipt rows retained", "count": len(df_valid), "notes": "Clean receipt rows"},
        {"metric": "Non-ISO date strings standardized", "count": non_iso_dates_fixed, "notes": "Converted DD/MM/YYYY, MM-DD-YYYY, DD-Mon-YYYY -> YYYY-MM-DD"},
        {"metric": "Dirty supplier names canonicalized", "count": dirty_names_standardized, "notes": "Trimmed whitespace & normalized casing"},
        {"metric": "Clean PO lines produced", "count": len(df_fact), "notes": "Rolled up to (po_number, po_line_number) grain"},
        {"metric": "Completed PO lines", "count": int((df_fact["po_status"] == "COMPLETED").sum()), "notes": "Included in OTIF"},
        {"metric": "Overdue missing delivery PO lines", "count": int((df_fact["po_status"] == "OVERDUE_MISSING").sum()), "notes": "Flagged SLA fail (is_otif=0)"},
        {"metric": "Open in-transit PO lines", "count": int((df_fact["po_status"] == "OPEN_IN_TRANSIT").sum()), "notes": "Promised >= 2026-10-31; excluded from OTIF"},
        {"metric": "Cancelled PO lines", "count": int((df_fact["po_status"] == "CANCELLED").sum()), "notes": "Excluded from OTIF"},
        {"metric": "Early delivery PO lines", "count": int(df_fact["is_early"].sum()), "notes": "actual_delivery_date < promised_date"},
        {"metric": "Split multi-installment PO lines", "count": int(df_fact["is_split_shipment"].sum()), "notes": "2 or 3 receipt installments rolled up"},
        {"metric": "Short-shipped PO lines", "count": int(df_fact["is_short_shipped"].sum()), "notes": "delivered_qty < ordered_qty"},
    ]
    df_dq_summary = pd.DataFrame(dq_summary_rows)

    # Concise issue-rule-count audit table (data_quality_log.csv)
    df_dq_log = pd.DataFrame([
        {"issue": "Exact duplicate receipt rows", "rule_applied": "Deduplicate keep='first' and log duplicate entries", "rows_affected": dedup_dropped},
        {"issue": "Invalid or missing master keys", "rule_applied": "Quarantine rows with unmapped supplier/SKU/warehouse code", "rows_affected": int(invalid_key_mask.sum())},
        {"issue": "Negative or zero quantities/prices", "rule_applied": "Quarantine rows where ordered_qty <= 0, received_qty < 0, or price <= 0", "rows_affected": int(invalid_qty_mask.sum())},
        {"issue": "Impossible chronological dates", "rule_applied": "Quarantine rows where actual_delivery_date < order_date", "rows_affected": int(invalid_date_mask.sum())},
        {"issue": "Non-ISO date formats", "rule_applied": "Parse DD/MM/YYYY, MM-DD-YYYY, DD-Mon-YYYY to ISO YYYY-MM-DD", "rows_affected": non_iso_dates_fixed},
        {"issue": "Dirty supplier name casing/spaces", "rule_applied": "Trim whitespace & replace with canonical DIM_SUPPLIER name", "rows_affected": dirty_names_standardized},
        {"issue": "Overdue missing delivery date", "rule_applied": "Flag promised_date < 2026-10-31 with null receipt as SLA fail (is_otif=0)", "rows_affected": int((df_fact["po_status"] == "OVERDUE_MISSING").sum())},
        {"issue": "Multi-installment split shipments", "rule_applied": "Aggregate receipts to PO-line grain via SUM(qty) & MAX(date)", "rows_affected": int(df_fact["is_split_shipment"].sum())},
    ])

    # Write cleaned CSV outputs
    # Format integer nullable columns cleanly as Int64 for CSV readability
    int_nullable_cols = [
        "actual_delivery_date_key",
        "is_on_time",
        "is_in_full",
        "is_otif",
        "delivery_variance_days",
        "actual_lead_time_days",
    ]
    for col in int_nullable_cols:
        df_fact[col] = df_fact[col].astype("Int64")

    df_sup.to_csv(CLEAN_DIR / "dim_supplier.csv", index=False)
    df_prod.to_csv(CLEAN_DIR / "dim_product.csv", index=False)
    df_wh.to_csv(CLEAN_DIR / "dim_warehouse.csv", index=False)
    df_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    df_fact.to_csv(CLEAN_DIR / "fact_po_lines.csv", index=False)
    df_receipts.to_csv(CLEAN_DIR / "fact_shipment_receipts.csv", index=False)
    df_scorecard.to_csv(CLEAN_DIR / "supplier_scorecard.csv", index=False)
    df_verify5.to_csv(CLEAN_DIR / "five_supplier_verification.csv", index=False)
    df_dq_summary.to_csv(CLEAN_DIR / "dq_summary.csv", index=False)
    df_dq_log.to_csv(CLEAN_DIR / "data_quality_log.csv", index=False)
    df_dq_exceptions.to_csv(CLEAN_DIR / "dq_exceptions.csv", index=False)

    due_df = df_fact[df_fact["is_due_for_otif"] == 1]
    summary_stats = {
        "raw_rows": raw_row_count,
        "valid_receipt_rows": len(df_valid),
        "po_lines": len(df_fact),
        "due_po_lines": len(due_df),
        "overall_ot_pct": round(float(due_df["is_on_time"].mean() * 100.0), 2),
        "overall_if_pct": round(float(due_df["is_in_full"].mean() * 100.0), 2),
        "overall_otif_pct": round(float(due_df["is_otif"].mean() * 100.0), 2),
        "overall_fill_rate_pct": round(float(due_df["delivered_qty"].sum() / due_df["ordered_qty"].sum() * 100.0), 2),
        "total_due_value": round(float(due_df["order_value"].sum()), 2),
        "at_risk_value": round(float(due_df[due_df["is_otif"] == 0]["order_value"].sum()), 2),
    }
    print("Cleaning & Scoring complete:", summary_stats)
    return summary_stats


if __name__ == "__main__":
    run_cleaning_and_scoring()
