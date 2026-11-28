# Demo Video Walkthrough Script (~60 Seconds)

- **0:00 – 0:08 | Title & Problem Statement:** Introduce Project 26 (*Supplier Delivery Performance Dashboard*), domain (Operations & Supply Chain), and core business problem: inconsistent spreadsheets hiding partial deliveries, overdue missing receipts, and SLA gaps.
- **0:08 – 0:16 | Star Schema & Oracle Architecture:** Show the Kimball Star Schema (`FACT_PO_LINES`, `FACT_SHIPMENT_RECEIPTS`, `DIM_SUPPLIER`, `DIM_PRODUCT`, `DIM_WAREHOUSE`, `DIM_DATE`) plus Oracle DDL, staging MERGE, and views (`VW_SUPPLIER_SCORECARD`).
- **0:16 – 0:26 | Python Cleaning & Key Test Cases:** Walk through ingestion of 2,653 raw rows -> deduplication (45), quarantine (34), date/text normalization -> 2,306 PO lines, highlighting Early (262), Overdue Missing (58), Open (38), and Split/Short Shipments (208/324).
- **0:26 – 0:36 | Dashboard Page 1 — Executive Overview:** Present 67.86% OTIF, 78.30% On-Time, 82.66% In-Full, $5.24M Value at Risk, 18-month OTIF trend, and delivery timing buckets.
- **0:36 – 0:46 | Dashboard Page 2 — Supplier Scorecard & Ranking:** Highlight the Composite Score formula (50% OTIF + 25% OT + 15% IF + 10% Fill Rate), Top Platinum performers (`SUP-001` 97.82) vs At-Risk (`SUP-018` 45.78), and the `SUP-009` Vanguard On-Time vs In-Full divergence.
- **0:46 – 0:54 | Dashboard Page 3 — Exceptions & 5-Supplier Verification:** Show Warehouse x Category heatmap, Overdue Missing audit, and 100% SQL-parity test pass (`pytest` 3/3 passed).
- **0:54 – 1:00 | Insights & Business Impact:** Summarize spend reallocation and SLA governance recommendations.
