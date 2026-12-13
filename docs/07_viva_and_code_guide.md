# Code Walkthrough & Viva Preparation Guide (P18)

## 1. Plain-English Pipeline Walkthrough (`src/clean_and_score.py`)
1. **Load Raw Data:** Reads `suppliers_raw.csv`, `products_raw.csv`, `warehouses_raw.csv`, and `purchase_orders_raw.csv` (keeping raw files untouched).
2. **Remove Exact Duplicates:** Detects `df_raw.duplicated(keep='first')`, logs removed rows into `dq_exceptions.csv` (`45` rows), and retains unique receipt records.
3. **Standardize Text & Dates:** Trims whitespace/casing on vendor/SKU codes, maps canonical supplier names (`512` dirty rows fixed), and parses 5 date formats (`DD/MM/YYYY`, `MM-DD-YYYY`, `DD-Mon-YYYY`, etc.) into ISO dates (`2,169` non-ISO strings standardized).
4. **Quarantine Invalid Records:** Rejects unknown master keys (`8`), `ordered_qty <= 0` or `received_qty < 0` (`14`), and `delivery_date < order_date` (`12`) into `dq_exceptions.csv` (`34` quarantined rows) and summarizes every rule in `data_quality_log.csv`.
5. **Roll Up Split Shipments to PO-Line Grain:** Groups valid receipts by `(po_number, po_line_number)`, summing `received_qty` and taking `MAX(actual_delivery_date)` so multi-installment deliveries (`208` lines) are evaluated as a single commitment.
6. **Classify Status & Compute OTIF Flags:** Splits missing dates into `OPEN_IN_TRANSIT` (`promised >= 2026-10-31`, excluded) vs. `OVERDUE_MISSING` (`promised < 2026-10-31`, failed SLA `is_otif=0`), scores `is_early`, `is_on_time`, `is_in_full`, `is_otif`, and calculates `Composite Score` + `DENSE_RANK` across all `20` suppliers.

---

## 2. 10 Viva Questions & Model Answers
1. **Why aggregate receipts to PO-line grain instead of calculating OTIF directly on raw rows?**  
   Because a split delivery has 2–3 receipt rows for one PO line; scoring raw rows double-counts the PO and marks valid partial installments as short-shipped failures. Grouping by `(po_number, po_line_number)` via `SUM(received_qty)` and `MAX(receipt_date)` evaluates the true commitment.
2. **How did you handle missing `actual_delivery_date` values?**  
   Using the snapshot cutoff `2026-10-31`: if `promised_date >= 2026-10-31`, it is `OPEN_IN_TRANSIT` and excluded from historical OTIF; if `promised_date < 2026-10-31`, it is `OVERDUE_MISSING`, counted as `is_otif=0` against the supplier, and logged in `dq_exceptions.csv`.
3. **How are early deliveries treated in OTIF and why flag them separately?**  
   Early arrivals (`actual_delivery_date < promised_date`) satisfy On-Time SLA (`is_on_time=1`), so they aren't penalized, while `is_early=1` flags `262` early lines (`$1.94M`) so warehouses can manage premature dock congestion and holding costs.
4. **What is your Composite Supplier Score formula and why those weights?**  
   `0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*min(100, FillRate%)`. Half the weight goes to OTIF (both right time and full quantity), while On-Time, In-Full, and capped Fill Rate break ties fairly without letting over-deliveries push scores past 100.
5. **Why cap Fill Rate at 100% in the Composite Score?**  
   Without `LEAST(100, FillRate%)`, a supplier over-shipping 120% on one order could mask a 70% short-shipment on another.
6. **What insight does `SUP-009` (Vanguard Microelectronics) demonstrate?**  
   Vanguard scores `86.41%` On-Time (looks good on dates) yet only `67.96%` In-Full (`60.19%` OTIF) due to 46 partial/short shipments—proving why OTIF is superior to On-Time tracking alone.
7. **Why is `DIM_DATE` joined actively to `promised_date_key` instead of `actual_delivery_date_key`?**  
   `OVERDUE_MISSING`, `OPEN_IN_TRANSIT`, and `CANCELLED` lines have NULL `actual_delivery_date`; joining actively on `promised_date_key` ensures overdue missing POs still roll up cleanly by due month in Power BI and SQL.
8. **How did you guarantee Python and SQL results match?**  
   By running `tests/test_pipeline_and_sql_parity.py` with `pytest`, loading the Star Schema CSVs into SQLite, running the exact scorecard view SQL, and asserting `abs(score_py - score_sql) <= 0.02` and identical `DENSE_RANK` for all 20 suppliers.
9. **Which window functions are used in your SQL scripts?**  
   `DENSE_RANK() OVER (ORDER BY composite_score DESC, ...)` for supplier ranking, `ROW_NUMBER()` for deduplication, `AVG() OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)` for 3-month rolling OTIF, and `LAG(otif_pct) OVER (ORDER BY year_month)` for month-over-month OTIF change.
10. **What data anomalies were quarantined vs. fixed in-place?**  
    Fixed in-place: `45` exact duplicates, `2,169` non-ISO date strings, `512` dirty vendor names. Quarantined (`34` rows): `8` invalid master keys, `14` negative/zero quantities, and `12` records with `actual_delivery_date < order_date`.
