# Executive Insights & Procurement Recommendations

## 1. Portfolio Performance Baseline
Across **2,203 due Purchase Order lines** totaling **\$16,850,773.05** (`2025-05-01` to `2026-10-31`):
- **On-Time Delivery Rate (OT %):** `78.30%` (`1,725 / 2,203`)
- **In-Full Delivery Rate (IF %):** `82.66%` (`1,821 / 2,203`)
- **On-Time In-Full Rate (OTIF %):** **`67.86%`** (`1,495 / 2,203`) — materially below the `85%–92%` contract SLA targets
- **Quantity Fill Rate:** `93.84%`
- **Order Value at Risk (Non-OTIF Spend):** **`$5,244,369.55`** (`31.12%` of due procurement spend)

---

## 2. Key Analytical Insights

### Insight 1: Bottom-4 "At-Risk" Suppliers Drive 35.3% of All Spend at Risk
Four chronic underperformers (`SUP-019` MetroBox Packaging, `SUP-014` Horizon Freight & Supply, `SUP-020` Atlas Raw Materials, and `SUP-018` Summit Industrial Corp) score below `55` on the Composite Scorecard (`33.73%–39.45%` OTIF) and generate **\$1,850,495.65** in non-OTIF spend—over one-third of total portfolio risk from just 20% of suppliers. **Horizon Freight & Supply (`SUP-014`)** alone carries **\$512,693.30** in at-risk value and **12 overdue missing receipts**.

### Insight 2: Why OTIF Exposes Hidden Short-Shipping (`SUP-009` Vanguard Microelectronics)
Traditional On-Time tracking rates **Vanguard Microelectronics (`SUP-009`)** favorably at **`86.41%` On-Time**. However, its **In-Full rate drops to `67.96%`** because `46` PO lines suffered partial/short deliveries, pulling its **OTIF down to `60.19%`** (Rank #13, Silver tier, **\$316,208.00** at risk). Measuring OTIF alongside On-Time prevents partial-shipment masking.

### Insight 3: Severe Delay Tail (>7 Days Late) & Unclosed Overdue Receipts
Of the `420` late completed lines, **`219` lines (`52.1%`) arrived more than 7 days late** (**\$1,669,491.60** spend), creating disproportionate safety-stock depletion risk compared to minor 1–3 day delays (`88` lines). Additionally, **`58` overdue PO lines (`$412,379.40`)** have no confirmed delivery receipt past their promised date, indicating weak ASN/receiving closure discipline.

### Insight 4: Early Deliveries Represent 12.2% of Completed Volume
**`262` PO lines (`$1,940,134.40`)** arrived ahead of schedule, heavily concentrated in top suppliers such as **Apex Precision Metals (`SUP-001`, 27 early lines)** and **NovaPack Logistics (`SUP-005`, 18 early lines)**. While compliant with On-Time SLA rules, unscheduled early arrivals increase dock congestion and premature working-capital holding costs.

### Insight 5: Category & Warehouse Bottlenecks
- **Industrial Fasteners (`64.90%` OTIF)** and **Raw Metals & Alloys (`66.35%` OTIF)** record the lowest SLA compliance, while **Electronic Components** carries the highest financial exposure (**\$1,473,436.40** at risk).
- **Dallas Logistics Center (`66.67%` OTIF, `$1,462,454.15` at risk)** and **Mumbai Central Hub (`67.06%` OTIF, `$1,287,459.70` at risk)** lag behind **Bengaluru Tech DC (`69.17%` OTIF)** and **Frankfurt Euro Hub (`68.65%` OTIF)**.
- **Summer Dip (May–Aug 2026):** Monthly OTIF slid from `74.53%` (Feb 2026) to `59.70%` (Aug 2026) before partially recovering to `68.70%` in Oct 2026.

---

## 3. Actionable Procurement Recommendations
1. **Reallocate 30%–40% of At-Risk Spend (`~$700K+`):** Shift volume from `SUP-018` Summit Industrial (`33.73%` OTIF) and `SUP-020` Atlas Raw Materials (`36.54%` OTIF) to Platinum suppliers (`SUP-001` Apex `97.09%`, `SUP-002` Nordic Alloy `93.28%`, `SUP-004` PrecisionPack `88.60%`).
2. **Enforce Backorder Closure & Fill-Rate Penalties on `SUP-009`:** Add explicit In-Full SLA penalties (`>= 95%` fill rate) for Vanguard Microelectronics to eliminate chronic partial shipments.
3. **Weekly Overdue Missing Receipt Escalation (`58` PO Lines):** Automate alerts via Oracle `VW_DELIVERY_EXCEPTIONS` for any PO line >2 days past promised date with no receipt (`SUP-014` priority audit).
4. **Introduce +-2 Day Delivery Windows:** Establish strict receiving-slot tolerance on Strategic suppliers (`SUP-001`, `SUP-005`) so early arrivals do not overload warehouse staging bays.
