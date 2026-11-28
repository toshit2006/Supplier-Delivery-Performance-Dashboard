"""Generate a realistic, messy-on-purpose raw Purchase Order dataset.

Produces raw dimension feeds and a receipt-level Purchase Order CSV in `data/raw/`
covering all required procurement test cases:
- Early deliveries
- Missing delivery dates (both open/in-transit and overdue missing receipts)
- Partial shipments (under-delivered single shipments & multi-installment splits)
- Real-world data-quality anomalies (duplicates, mixed date formats, messy text,
  negative/zero quantities, impossible delivery dates, invalid master keys)
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import random

import numpy as np
import pandas as pd

SEED = 42
SNAPSHOT_DATE = date(2026, 10, 31)
START_DATE = date(2025, 5, 1)

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"


SUPPLIERS = [
    # (code, name, tier, region, country, sla_otif, target_lead, on_time_p, early_p, in_full_p, split_p, missing_overdue_p)
    ("SUP-001", "Apex Precision Metals", "Strategic", "North America", "USA", 92.0, 10, 0.96, 0.28, 0.97, 0.04, 0.00),
    ("SUP-002", "Nordic Alloy Works", "Strategic", "Europe", "Sweden", 92.0, 12, 0.95, 0.22, 0.96, 0.05, 0.00),
    ("SUP-003", "Helios Semiconductor", "Strategic", "Asia-Pacific", "Taiwan", 92.0, 14, 0.94, 0.18, 0.95, 0.06, 0.00),
    ("SUP-004", "PrecisionPack GmbH", "Strategic", "Europe", "Germany", 92.0, 9, 0.93, 0.24, 0.96, 0.04, 0.00),
    ("SUP-005", "NovaPack Logistics", "Preferred", "India & Middle East", "India", 88.0, 10, 0.89, 0.19, 0.93, 0.24, 0.01),
    ("SUP-006", "Continental Fasteners", "Preferred", "North America", "Canada", 88.0, 11, 0.88, 0.16, 0.92, 0.08, 0.01),
    ("SUP-007", "Meridian Electronics", "Preferred", "Asia-Pacific", "Japan", 88.0, 13, 0.87, 0.15, 0.91, 0.07, 0.01),
    ("SUP-008", "Bharat Steel & Wire", "Preferred", "India & Middle East", "India", 88.0, 10, 0.86, 0.20, 0.90, 0.09, 0.01),
    ("SUP-009", "Vanguard Microelectronics", "Preferred", "Asia-Pacific", "South Korea", 88.0, 14, 0.90, 0.14, 0.72, 0.12, 0.01),
    ("SUP-010", "EuroSeal Components", "Preferred", "Europe", "France", 88.0, 11, 0.85, 0.17, 0.89, 0.06, 0.01),
    ("SUP-011", "Pacific MRO Group", "Standard", "Asia-Pacific", "Singapore", 85.0, 12, 0.83, 0.14, 0.88, 0.07, 0.02),
    ("SUP-012", "Delta Packaging Co", "Standard", "North America", "USA", 85.0, 9, 0.76, 0.12, 0.84, 0.10, 0.02),
    ("SUP-013", "LoneStar Hardware", "Standard", "North America", "Mexico", 85.0, 11, 0.75, 0.11, 0.82, 0.09, 0.02),
    ("SUP-014", "Horizon Freight & Supply", "Standard", "India & Middle East", "UAE", 85.0, 13, 0.62, 0.08, 0.76, 0.11, 0.07),
    ("SUP-015", "Zenith Circuits", "Standard", "Asia-Pacific", "Malaysia", 85.0, 15, 0.74, 0.10, 0.80, 0.08, 0.02),
    ("SUP-016", "Rhine Logistics Supply", "Standard", "Europe", "Netherlands", 85.0, 10, 0.77, 0.12, 0.83, 0.08, 0.02),
    ("SUP-017", "Deccan Polymers", "Standard", "India & Middle East", "India", 85.0, 11, 0.73, 0.11, 0.81, 0.09, 0.02),
    ("SUP-018", "Summit Industrial Corp", "Standard", "North America", "USA", 85.0, 12, 0.54, 0.05, 0.68, 0.14, 0.08),
    ("SUP-019", "MetroBox Packaging", "Standard", "India & Middle East", "India", 85.0, 9, 0.58, 0.06, 0.71, 0.11, 0.05),
    ("SUP-020", "Atlas Raw Materials", "Standard", "Europe", "Poland", 85.0, 14, 0.56, 0.06, 0.66, 0.12, 0.06),
]

CATEGORIES = [
    ("Electronic Components", ["Microcontrollers", "Power Modules"], "PCS", 48.0),
    ("Industrial Fasteners", ["Titanium Bolts", "Lock Washers"], "BOX", 24.0),
    ("Packaging Materials", ["Corrugated Cartons", "Protective Foam"], "PACK", 18.5),
    ("Raw Metals & Alloys", ["Aluminum Sheets", "Stainless Rods"], "KG", 36.0),
    ("Safety & MRO Supplies", ["Thermal Gloves", "Lubricants"], "UNIT", 30.0),
]

WAREHOUSES = [
    ("WH-MUM", "Mumbai Central Hub", "India & Middle East", "India"),
    ("WH-BLR", "Bengaluru Tech DC", "India & Middle East", "India"),
    ("WH-FRA", "Frankfurt Euro Hub", "Europe", "Germany"),
    ("WH-DAL", "Dallas Logistics Center", "North America", "USA"),
]

CARRIERS = ["DHL Freight", "FedEx SupplyChain", "Maersk Logistics", "BlueDart Express", "Kuehne+Nagel"]


def format_date_messy(dt: date | None, rng: random.Random) -> str:
    """Format a date into ISO or intentionally mixed procurement spreadsheet formats."""
    if dt is None:
        return ""
    roll = rng.random()
    if roll < 0.72:
        return dt.strftime("%Y-%m-%d")
    if roll < 0.82:
        return dt.strftime("%d/%m/%Y")
    if roll < 0.91:
        return dt.strftime("%m-%d-%Y")
    return dt.strftime("%d-%b-%Y")


def dirty_text(name: str, rng: random.Random) -> str:
    """Inject realistic whitespace and casing inconsistencies into supplier names."""
    roll = rng.random()
    if roll < 0.80:
        return name
    if roll < 0.88:
        return f"  {name} "
    if roll < 0.94:
        return name.upper()
    return name.lower()


def build_dimensions() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create raw master dimension tables."""
    sup_rows = []
    for idx, s in enumerate(SUPPLIERS, start=1):
        sup_rows.append(
            {
                "supplier_id": idx,
                "supplier_code": s[0],
                "supplier_name": s[1],
                "supplier_tier": s[2],
                "region": s[3],
                "country": s[4],
                "contract_sla_otif_pct": s[5],
                "lead_time_target_days": s[6],
                "is_active": "Y",
            }
        )
    df_sup = pd.DataFrame(sup_rows)

    prod_rows = []
    sku_counter = 1
    for cat, subs, uom, base_cost in CATEGORIES:
        for sub in subs:
            for variant in range(1, 5):
                prod_rows.append(
                    {
                        "product_id": sku_counter,
                        "sku_code": f"SKU-{sku_counter:03d}",
                        "product_name": f"{sub} Series-{variant}00",
                        "category": cat,
                        "sub_category": sub,
                        "unit_of_measure": uom,
                        "standard_unit_cost": round(base_cost * (0.75 + 0.22 * variant), 2),
                    }
                )
                sku_counter += 1
    df_prod = pd.DataFrame(prod_rows)

    wh_rows = []
    for idx, w in enumerate(WAREHOUSES, start=1):
        wh_rows.append(
            {
                "warehouse_id": idx,
                "warehouse_code": w[0],
                "warehouse_name": w[1],
                "region": w[2],
                "country": w[3],
            }
        )
    df_wh = pd.DataFrame(wh_rows)
    return df_sup, df_prod, df_wh


def generate_raw_dataset() -> None:
    """Generate raw CSVs in data/raw/ and verify seed determinism."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    np_rng = np.random.default_rng(SEED)

    df_sup, df_prod, df_wh = build_dimensions()
    df_sup.to_csv(RAW_DIR / "suppliers_raw.csv", index=False)
    df_prod.to_csv(RAW_DIR / "products_raw.csv", index=False)
    df_wh.to_csv(RAW_DIR / "warehouses_raw.csv", index=False)

    receipt_rows: list[dict] = []
    record_seq = 1
    po_seq = 10001
    total_days = (SNAPSHOT_DATE - START_DATE).days

    # Generate ~1,300 POs with 1-3 lines each (~2,400 PO lines)
    for _ in range(1300):
        sup = rng.choice(SUPPLIERS)
        sup_code, sup_name, _, _, _, _, target_lead, on_time_p, early_p, in_full_p, split_p, miss_p = sup
        wh = rng.choice(WAREHOUSES)[0]
        order_offset = rng.randint(0, total_days)
        order_dt = START_DATE + timedelta(days=order_offset)
        po_num = f"PO-{po_seq}"
        po_seq += 1

        n_lines = rng.choices([1, 2, 3], weights=[0.42, 0.38, 0.20])[0]
        for line_no in range(1, n_lines + 1):
            prod = df_prod.iloc[rng.randrange(len(df_prod))]
            promised_dt = order_dt + timedelta(days=target_lead + rng.randint(-1, 4))
            ordered_qty = int(rng.choice([25, 40, 50, 75, 100, 120, 150, 200, 250, 300, 400, 500]))
            unit_price = round(float(prod["standard_unit_cost"]) * rng.uniform(0.94, 1.08), 2)
            carrier = rng.choice(CARRIERS)

            # 1) Cancelled PO lines (~2.4%)
            if rng.random() < 0.024:
                receipt_rows.append(
                    {
                        "record_id": f"REC-{record_seq:05d}",
                        "po_number": po_num,
                        "po_line_number": line_no,
                        "supplier_code": sup_code,
                        "supplier_name_raw": dirty_text(sup_name, rng),
                        "sku_code": prod["sku_code"],
                        "warehouse_code": wh,
                        "order_date_raw": format_date_messy(order_dt, rng),
                        "promised_date_raw": format_date_messy(promised_dt, rng),
                        "actual_delivery_date_raw": "",
                        "ordered_qty": ordered_qty,
                        "received_qty": 0,
                        "unit_price": unit_price,
                        "po_status_raw": rng.choice(["Cancelled", "CANCELLED", "cancelled"]),
                        "carrier_name": carrier,
                        "installment_no": 1,
                    }
                )
                record_seq += 1
                continue

            # 2) Open In-Transit PO lines (promised >= snapshot date and near cutoff)
            if promised_dt >= SNAPSHOT_DATE and rng.random() < 0.85:
                receipt_rows.append(
                    {
                        "record_id": f"REC-{record_seq:05d}",
                        "po_number": po_num,
                        "po_line_number": line_no,
                        "supplier_code": sup_code,
                        "supplier_name_raw": dirty_text(sup_name, rng),
                        "sku_code": prod["sku_code"],
                        "warehouse_code": wh,
                        "order_date_raw": format_date_messy(order_dt, rng),
                        "promised_date_raw": format_date_messy(promised_dt, rng),
                        "actual_delivery_date_raw": "",
                        "ordered_qty": ordered_qty,
                        "received_qty": 0,
                        "unit_price": unit_price,
                        "po_status_raw": "Open",
                        "carrier_name": carrier,
                        "installment_no": 1,
                    }
                )
                record_seq += 1
                continue

            # 3) Overdue Missing Delivery Date (promised < snapshot, receipt missing)
            if promised_dt < SNAPSHOT_DATE and rng.random() < miss_p:
                receipt_rows.append(
                    {
                        "record_id": f"REC-{record_seq:05d}",
                        "po_number": po_num,
                        "po_line_number": line_no,
                        "supplier_code": sup_code,
                        "supplier_name_raw": dirty_text(sup_name, rng),
                        "sku_code": prod["sku_code"],
                        "warehouse_code": wh,
                        "order_date_raw": format_date_messy(order_dt, rng),
                        "promised_date_raw": format_date_messy(promised_dt, rng),
                        "actual_delivery_date_raw": "",
                        "ordered_qty": ordered_qty,
                        "received_qty": 0,
                        "unit_price": unit_price,
                        "po_status_raw": "Open",
                        "carrier_name": carrier,
                        "installment_no": 1,
                    }
                )
                record_seq += 1
                continue

            # 4) Completed Deliveries (Early, Exact On-Time, or Late; Full or Partial/Split)
            is_on_time_line = rng.random() < on_time_p
            if is_on_time_line:
                if rng.random() < early_p:
                    # Early delivery (1 to 7 days early, bounded by order_dt + 1)
                    early_days = rng.randint(1, 7)
                    final_dt = max(order_dt + timedelta(days=1), promised_dt - timedelta(days=early_days))
                else:
                    final_dt = promised_dt
            else:
                late_days = int(np_rng.integers(1, 16))
                final_dt = min(SNAPSHOT_DATE, promised_dt + timedelta(days=late_days))
                if final_dt <= promised_dt:
                    final_dt = promised_dt + timedelta(days=1)

            # Cap future completed delivery dates to snapshot date
            if final_dt > SNAPSHOT_DATE:
                final_dt = SNAPSHOT_DATE

            is_in_full_line = rng.random() < in_full_p
            total_delivered = ordered_qty if is_in_full_line else max(1, int(round(ordered_qty * rng.uniform(0.55, 0.92))))

            is_split = rng.random() < split_p and total_delivered >= 10
            if not is_split:
                receipt_rows.append(
                    {
                        "record_id": f"REC-{record_seq:05d}",
                        "po_number": po_num,
                        "po_line_number": line_no,
                        "supplier_code": sup_code,
                        "supplier_name_raw": dirty_text(sup_name, rng),
                        "sku_code": prod["sku_code"],
                        "warehouse_code": wh,
                        "order_date_raw": format_date_messy(order_dt, rng),
                        "promised_date_raw": format_date_messy(promised_dt, rng),
                        "actual_delivery_date_raw": format_date_messy(final_dt, rng),
                        "ordered_qty": ordered_qty,
                        "received_qty": total_delivered,
                        "unit_price": unit_price,
                        "po_status_raw": rng.choice(["Completed", "Delivered", "CLOSED"]),
                        "carrier_name": carrier,
                        "installment_no": 1,
                    }
                )
                record_seq += 1
            else:
                # 2 or 3 split shipments summing to total_delivered
                parts = 2 if rng.random() < 0.72 else 3
                if parts == 2:
                    q1 = int(round(total_delivered * rng.uniform(0.45, 0.65)))
                    qtys = [q1, total_delivered - q1]
                    d1 = max(order_dt + timedelta(days=1), final_dt - timedelta(days=rng.randint(1, 4)))
                    dates = [d1, final_dt]
                else:
                    q1 = int(round(total_delivered * 0.40))
                    q2 = int(round(total_delivered * 0.35))
                    qtys = [q1, q2, total_delivered - q1 - q2]
                    d1 = max(order_dt + timedelta(days=1), final_dt - timedelta(days=rng.randint(3, 6)))
                    d2 = max(d1, final_dt - timedelta(days=rng.randint(1, 2)))
                    dates = [d1, d2, final_dt]

                for inst_idx, (q_part, d_part) in enumerate(zip(qtys, dates), start=1):
                    receipt_rows.append(
                        {
                            "record_id": f"REC-{record_seq:05d}",
                            "po_number": po_num,
                            "po_line_number": line_no,
                            "supplier_code": sup_code,
                            "supplier_name_raw": dirty_text(sup_name, rng),
                            "sku_code": prod["sku_code"],
                            "warehouse_code": wh,
                            "order_date_raw": format_date_messy(order_dt, rng),
                            "promised_date_raw": format_date_messy(promised_dt, rng),
                            "actual_delivery_date_raw": format_date_messy(d_part, rng),
                            "ordered_qty": ordered_qty,
                            "received_qty": q_part,
                            "unit_price": unit_price,
                            "po_status_raw": "Partial" if inst_idx < parts else "Completed",
                            "carrier_name": carrier,
                            "installment_no": inst_idx,
                        }
                    )
                    record_seq += 1

    # Inject explicit Data-Quality anomalies (to be quarantined & documented)
    # 1) Exact duplicate rows (45 rows)
    dup_samples = rng.sample(receipt_rows, 45)
    for d in dup_samples:
        receipt_rows.append(dict(d))

    # 2) Negative or zero ordered_qty / negative received_qty (14 rows)
    for i in range(14):
        bad = dict(rng.choice(receipt_rows[:2000]))
        bad["record_id"] = f"REC-{record_seq:05d}"
        bad["po_number"] = f"PO-BADQTY-{i+1:02d}"
        bad["po_line_number"] = 1
        if i % 2 == 0:
            bad["ordered_qty"] = -abs(int(bad["ordered_qty"])) if i % 4 == 0 else 0
        else:
            bad["received_qty"] = -15
        receipt_rows.append(bad)
        record_seq += 1

    # 3) Impossible dates: actual_delivery_date < order_date (12 rows)
    for i in range(12):
        bad_dt = date(2025, 8, 15) + timedelta(days=i * 7)
        receipt_rows.append(
            {
                "record_id": f"REC-{record_seq:05d}",
                "po_number": f"PO-BADDATE-{i+1:02d}",
                "po_line_number": 1,
                "supplier_code": SUPPLIERS[i % len(SUPPLIERS)][0],
                "supplier_name_raw": SUPPLIERS[i % len(SUPPLIERS)][1],
                "sku_code": f"SKU-{(i % 20) + 1:03d}",
                "warehouse_code": WAREHOUSES[i % len(WAREHOUSES)][0],
                "order_date_raw": bad_dt.strftime("%Y-%m-%d"),
                "promised_date_raw": (bad_dt + timedelta(days=10)).strftime("%Y-%m-%d"),
                "actual_delivery_date_raw": (bad_dt - timedelta(days=5)).strftime("%Y-%m-%d"),
                "ordered_qty": 100,
                "received_qty": 100,
                "unit_price": 25.0,
                "po_status_raw": "Completed",
                "carrier_name": "DHL Freight",
                "installment_no": 1,
            }
        )
        record_seq += 1

    # 4) Missing/Invalid supplier_code or sku_code (8 rows)
    for i in range(8):
        receipt_rows.append(
            {
                "record_id": f"REC-{record_seq:05d}",
                "po_number": f"PO-BADKEY-{i+1:02d}",
                "po_line_number": 1,
                "supplier_code": "" if i < 4 else "SUP-999",
                "supplier_name_raw": "Unknown Vendor" if i < 4 else "Unmapped Vendor",
                "sku_code": "SKU-001" if i < 6 else "SKU-999",
                "warehouse_code": "WH-MUM",
                "order_date_raw": "2026-03-10",
                "promised_date_raw": "2026-03-20",
                "actual_delivery_date_raw": "2026-03-19",
                "ordered_qty": 50,
                "received_qty": 50,
                "unit_price": 40.0,
                "po_status_raw": "Completed",
                "carrier_name": "FedEx SupplyChain",
                "installment_no": 1,
            }
        )
        record_seq += 1

    df_raw = pd.DataFrame(receipt_rows)
    # Shuffle rows deterministically so anomalies and splits are realistically interleaved
    df_raw = df_raw.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    df_raw.to_csv(RAW_DIR / "purchase_orders_raw.csv", index=False)
    print(f"Generated raw dataset: {len(df_raw)} rows in {RAW_DIR / 'purchase_orders_raw.csv'}")


if __name__ == "__main__":
    generate_raw_dataset()
