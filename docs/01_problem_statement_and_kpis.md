# Project 26: Supplier Delivery Performance Dashboard — Problem Statement & KPI Definitions

## 1. Problem Statement
Manufacturing and retail supply chains depend on reliable inbound supplier deliveries to maintain production schedules, optimize safety stock, and prevent stock-outs. Currently, procurement teams track Purchase Orders (POs) across fragmented spreadsheets with inconsistent date formats, duplicate receipt logs, unrecorded split deliveries, and missing receipt confirmations. Without standardized **On-Time In-Full (OTIF)** metrics and supplier scorecards, buyers cannot objectively identify underperforming vendors, quantify financial value at risk, or enforce Service Level Agreements (SLAs).

### Objective
Build an end-to-end **Supplier Delivery Performance Analytics Pipeline & Dashboard** using **Python**, **Oracle SQL**, and **Power BI** that:
1. Cleans, standardizes, and reconciles messy raw Purchase Order & Shipment Receipt records, quarantining data-quality errors.
2. Evaluates delivery performance accurately across critical procurement edge cases: **early deliveries**, **missing delivery dates (open vs. overdue)**, and **partial/split shipments**.
3. Implements a normalized **Star Schema** in Oracle SQL with analytical views and window-function supplier rankings.
4. Delivers an interactive **Supplier Scorecard & Ranking Dashboard** with documented scoring logic, slicers, and drill-downs.

---

## 2. Scope, Grain & Snapshot Cutoff
- **Analysis Window:** `2025-05-01` to `2026-10-31` (18 months)
- **Report Snapshot Cutoff Date:** `2026-10-31`
- **Analytical Grain:** **Purchase Order Line (`po_number` + `po_line_number`)**, rolled up from individual shipment receipt events (`FACT_SHIPMENT_RECEIPTS`) so split deliveries are evaluated accurately as a single PO-line commitment.
- **Included vs. Excluded Statuses:**
  - `COMPLETED`: Delivered (either full or partial); **included** in Due PO OTIF denominator (`is_due_for_otif = 1`).
  - `OVERDUE_MISSING`: `actual_delivery_date IS NULL` and `promised_delivery_date < 2026-10-31`; **included** in Due PO OTIF denominator as **Failed (`is_on_time = 0`, `is_in_full = 0`, `is_otif = 0`)** and flagged in Data Quality Exceptions.
  - `OPEN_IN_TRANSIT`: `actual_delivery_date IS NULL` and `promised_delivery_date >= 2026-10-31`; **excluded** from OTIF denominator, tracked under Open PO Pipeline.
  - `CANCELLED`: Cancelled before fulfillment; **excluded** from OTIF denominator, tracked under Cancellation Rate.

---

## 3. Edge-Case Business Rules (Key Test Cases)

| Test Case | Raw Condition | Business Rule Applied |
| :--- | :--- | :--- |
| **Early Deliveries** | `final_delivery_date < promised_delivery_date` | Counted as **On-Time (`is_on_time = 1`)** with `delivery_variance_days < 0`. Flagged separately in `delivery_timing_bucket = 'Early'` and `is_early = 1` so warehouse teams can monitor premature receiving & holding costs. |
| **Missing Delivery Dates (Open)** | `actual_delivery_date IS NULL` AND `promised_delivery_date >= '2026-10-31'` | Classified as `OPEN_IN_TRANSIT`. Excluded from historical OTIF SLA calculation (`is_due_for_otif = 0`). |
| **Missing Delivery Dates (Overdue)** | `actual_delivery_date IS NULL` AND `promised_delivery_date < '2026-10-31'` | Classified as `OVERDUE_MISSING`. Counted against supplier SLA (`is_due_for_otif = 1`, `is_on_time = 0`, `is_in_full = 0`, `is_otif = 0`) and logged in `ETL_DATA_QUALITY_LOG`. |
| **Partial Shipment (Under-Delivered)** | Single or multiple receipts where `SUM(received_qty) < ordered_qty` | `is_partial_shipment = 1`, `is_in_full = 0`, `is_otif = 0`. Partial delivered value and quantity shortfall (`ordered_qty - delivered_qty`) are recorded. |
| **Split Shipment (Multi-Installment)** | Multiple receipt rows for one `(po_number, po_line_number)` | Receipts aggregated to PO-Line grain: `delivered_qty = SUM(received_qty)` and `final_delivery_date = MAX(receipt_date)`. `is_in_full = 1` if `delivered_qty >= ordered_qty`; `is_on_time = 1` if `final_delivery_date <= promised_delivery_date`. |
| **Data-Quality Rejects** | Negative/zero `ordered_qty`, negative `received_qty`, `delivery_date < order_date`, unknown foreign keys, exact duplicate receipts | Deduplicated or quarantined to `dq_exceptions.csv` / `ETL_DATA_QUALITY_LOG` prior to fact loading. |

---

## 4. Mathematical KPI Definitions

Let $N_{\text{due}}$ be the count of PO lines where `is_due_for_otif = 1` (i.e., `COMPLETED` or `OVERDUE_MISSING`).

1. **On-Time Delivery Rate (OT %)**
   $$\text{OT\%} = \frac{\sum \text{is\_on\_time}}{N_{\text{due}}} \times 100$$

2. **In-Full Delivery Rate (IF %)**
   $$\text{IF\%} = \frac{\sum \text{is\_in\_full}}{N_{\text{due}}} \times 100$$

3. **On-Time In-Full Rate (OTIF %)** — *Primary Procurement SLA*
   $$\text{OTIF\%} = \frac{\sum \text{is\_otif}}{N_{\text{due}}} \times 100$$
   where $\text{is\_otif} = 1$ if and only if $\text{is\_on\_time} = 1$ AND $\text{is\_in\_full} = 1$.

4. **Quantity Fill Rate (%)** — *Capped at 100% in Composite Score*
   $$\text{Fill Rate\%} = \min\left(100,\; \frac{\sum_{\text{due}} \text{delivered\_qty}}{\sum_{\text{due}} \text{ordered\_qty}} \times 100\right)$$

5. **Early Delivery Rate (%) & Late Delivery Rate (%)**
   $$\text{Early\%} = \frac{\sum \text{is\_early}}{N_{\text{completed}}} \times 100, \qquad \text{Late\%} = \frac{\sum \text{is\_late}}{N_{\text{due}}} \times 100$$

6. **Delivery Schedule Variance (Days)**
   $$\text{delivery\_variance\_days} = \text{final\_delivery\_date} - \text{promised\_delivery\_date}$$
   - Negative (`< 0`): Days Early
   - Zero (`= 0`): Exact On-Time
   - Positive (`> 0`): Days Late

7. **Actual Lead Time (Days)**
   $$\text{actual\_lead\_time\_days} = \text{final\_delivery\_date} - \text{order\_date}$$

8. **Order Value at Risk (Late / Shortfall Value)**
   $$\text{At-Risk Value} = \sum_{\text{is\_otif}=0,\, \text{is\_due}=1} \text{order\_value}$$

---

## 5. Supplier Composite Scorecard & Ranking Definition

To rank suppliers fairly on both **timeliness** and **quantity completeness**, every supplier receives a **Composite Performance Score (0–100)**:

$$\text{Composite Score} = (0.50 \times \text{OTIF\%}) + (0.25 \times \text{OT\%}) + (0.15 \times \text{IF\%}) + (0.10 \times \text{Capped Fill Rate\%})$$

### Rationale for Weights
- **50% OTIF %:** Rewards holistic delivery execution (both right time and right quantity together).
- **25% On-Time %:** Differentiates suppliers who deliver on schedule even when minor quantity backorders occur.
- **15% In-Full %:** Rewards complete fulfillment without short-shipping.
- **10% Fill Rate %:** Captures volume accuracy (a 98% fill rate outperforms a 50% fill rate even when both fail strict `is_in_full`).

### Supplier Performance Tiers
| Tier | Composite Score Range | Procurement Action |
| :--- | :--- | :--- |
| **Platinum** | $\ge 90.0$ | Preferred volume allocation; candidate for multi-year contract |
| **Gold** | $80.0 - 89.9$ | Meets standard expectations; routine quarterly review |
| **Silver** | $65.0 - 79.9$ | Watchlist; root-cause analysis on late/partial deliveries |
| **At-Risk** | $< 65.0$ | Corrective Action Plan (CAP) or dual-sourcing contingency |

### Deterministic Tie-Breaking Ranking Rule
```sql
DENSE_RANK() OVER (
    ORDER BY composite_score DESC, otif_pct DESC, total_order_value DESC
)
```
