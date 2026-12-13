"""Generate submission PDFs, Word (.docx), CSV exports, and MP4 walkthrough demo video.

`10_Project_Report_Complete.pdf` and `11_Project_Report_Complete.docx` follow the
clean executive + technical submission structure:
- Cover Page (Title, Project No. 26, Author, Dataset, GitHub Repository)
- Sections 1-10 Narrative & Validation (Overview, Objectives, Tools, Dataset, Workflow,
  Validation & Key Figures, Main Findings, Limitations, Conclusion, References)
- Section 11: Python Implementation (EDA, Star Schema & Cleaning) + Figures 1-5
- Section 12: Oracle SQL Implementation & Verification + Figures 6-7
- Section 13: Dashboard Implementation (Full, Slicer 1, Slicer 2, Drill-Down) + Figures 8-11
- Business Insights Summary (Structured Insight 1-4 paired with supporting figures)
"""

from __future__ import annotations

from pathlib import Path
import shutil

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
import imageio.v2 as imageio
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
IMG_DIR = ROOT_DIR / "docs" / "images"
SQL_DIR = ROOT_DIR / "sql" / "oracle"
PBI_DIR = ROOT_DIR / "powerbi"
SRC_DIR = ROOT_DIR / "src"
SUB_DIR = ROOT_DIR / "submission_output_files"
DEMO_DIR = ROOT_DIR / "demo"

AUTHOR_NAME = "Toshit"
REPO_URL = "https://github.com/toshit2006/Supplier-Delivery-Performance-Dashboard"


def copy_submission_csvs() -> None:
    """Copy raw & cleaned CSV deliverables into submission_output_files/."""
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    mapping = {
        RAW_DIR / "purchase_orders_raw.csv": SUB_DIR / "02_purchase_orders_raw.csv",
        CLEAN_DIR / "fact_po_lines.csv": SUB_DIR / "03_fact_po_lines_cleaned.csv",
        CLEAN_DIR / "dim_supplier.csv": SUB_DIR / "04_dim_supplier.csv",
        CLEAN_DIR / "dim_product.csv": SUB_DIR / "05_dim_product.csv",
        CLEAN_DIR / "dim_warehouse.csv": SUB_DIR / "06_dim_warehouse.csv",
        CLEAN_DIR / "dim_date.csv": SUB_DIR / "07_dim_date.csv",
        CLEAN_DIR / "supplier_scorecard.csv": SUB_DIR / "08_supplier_scorecard.csv",
        CLEAN_DIR / "dq_exceptions.csv": SUB_DIR / "09_dq_exceptions_log.csv",
    }
    for src, dst in mapping.items():
        shutil.copyfile(src, dst)
    test_csv = ROOT_DIR / "reports" / "test_results.csv"
    if test_csv.exists():
        shutil.copyfile(test_csv, SUB_DIR / "17_Test_Results_Report.csv")


def rl_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", fontName="Helvetica-Bold", fontSize=22, leading=28, alignment=1, textColor=colors.HexColor("#17365D"), spaceAfter=8))
    styles.add(ParagraphStyle(name="CoverSub", fontName="Helvetica", fontSize=11.5, leading=16, alignment=1, textColor=colors.HexColor("#475569"), spaceAfter=18))
    styles.add(ParagraphStyle(name="CoverMeta", fontName="Helvetica", fontSize=10.5, leading=15, alignment=1, textColor=colors.HexColor("#0F172A"), spaceAfter=10))
    styles.add(ParagraphStyle(name="TitleHero", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#17365D"), spaceAfter=8))
    styles.add(ParagraphStyle(name="H1", fontName="Helvetica-Bold", fontSize=13.5, leading=17, textColor=colors.HexColor("#17365D"), spaceBefore=7, spaceAfter=4))
    styles.add(ParagraphStyle(name="H2", fontName="Helvetica-Bold", fontSize=11, leading=14.5, textColor=colors.HexColor("#0F4C81"), spaceBefore=6, spaceAfter=3))
    styles.add(ParagraphStyle(name="Body", fontName="Helvetica", fontSize=9.3, leading=13.0, textColor=colors.HexColor("#1E293B"), spaceAfter=4))
    styles.add(ParagraphStyle(name="Caption", fontName="Helvetica-Oblique", fontSize=8.5, leading=11, alignment=1, textColor=colors.HexColor("#475569"), spaceAfter=6))
    styles.add(ParagraphStyle(name="CodeBlock", fontName="Courier", fontSize=6.8, leading=8.6, textColor=colors.HexColor("#0F172A"), backColor=colors.HexColor("#F1F5F9"), leftIndent=6, rightIndent=6))
    return styles


def make_rl_table(rows: list[list[str]], col_widths: list[float] | None = None, hdr_hex="#17365D", center_all: bool = False, vpad: int = 4):
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(hdr_hex)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.0),
        ("ALIGN", (0, 0), (-1, -1), "CENTER" if center_all else "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), vpad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), vpad),
    ]))
    return t


def add_rl_figure(story: list, img_path: Path, caption: str, st, width_in: float = 6.5, max_height_in: float = 4.2) -> None:
    with Image.open(img_path) as im:
        w, h = im.size
    aspect = h / float(w)
    draw_w = width_in
    draw_h = draw_w * aspect
    if draw_h > max_height_in:
        draw_h = max_height_in
        draw_w = draw_h / aspect
    story.append(RLImage(str(img_path), width=draw_w * inch, height=draw_h * inch))
    story.append(Spacer(1, 3))
    story.append(Paragraph(caption, st["Caption"]))


def draw_page_chrome(canvas, doc) -> None:
    """Render clean running header/footer on content pages matching sample submission."""
    page_num = canvas.getPageNumber()
    canvas.saveState()
    canvas.setFont("Helvetica", 8.2)
    canvas.setFillColor(colors.HexColor("#64748B"))
    if page_num > 1:
        canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
        canvas.setLineWidth(0.5)
        canvas.line(42, 42, letter[0] - 42, 42)
        canvas.drawString(42, 28, f"Supplier Delivery Performance Dashboard | {AUTHOR_NAME}")
        canvas.drawRightString(letter[0] - 42, 28, f"Page {page_num}")
    else:
        canvas.drawString(42, 28, f"Supplier Delivery Performance Dashboard | {AUTHOR_NAME}")
        canvas.drawRightString(letter[0] - 42, 28, "Page 1")
    canvas.restoreState()


def load_tables():
    return {
        "fact": pd.read_csv(CLEAN_DIR / "fact_po_lines.csv"),
        "score": pd.read_csv(CLEAN_DIR / "supplier_scorecard.csv"),
        "verify5": pd.read_csv(CLEAN_DIR / "five_supplier_verification.csv"),
        "dq": pd.read_csv(CLEAN_DIR / "dq_summary.csv"),
    }


def build_complete_pdf(t: dict[str, pd.DataFrame]) -> Path:
    """Build 15-page sample-style Executive & Technical Submission PDF."""
    out_pdf = SUB_DIR / "10_Project_Report_Complete.pdf"
    st = rl_styles()
    doc = SimpleDocTemplate(str(out_pdf), pagesize=letter, leftMargin=44, rightMargin=44, topMargin=46, bottomMargin=52)
    story: list = []

    fact = t["fact"]
    due = fact[fact["is_due_for_otif"] == 1]
    sc = t["score"]
    v5 = t["verify5"]
    dq = t["dq"]

    ot_pct = due["is_on_time"].mean() * 100
    if_pct = due["is_in_full"].mean() * 100
    otif_pct = due["is_otif"].mean() * 100
    fill_pct = due["delivered_qty"].sum() / due["ordered_qty"].sum() * 100
    due_val = due["order_value"].sum()
    risk_val = due.loc[due["is_otif"] == 0, "order_value"].sum()

    # ================= PAGE 1: COVER PAGE =================
    story.append(Spacer(1, 55))
    story.append(Paragraph("SUPPLIER DELIVERY PERFORMANCE DASHBOARD", st["CoverTitle"]))
    story.append(Paragraph("A Short Project Report", st["CoverSub"]))
    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Project No. 26</b><br/>Operations, IT and Supply Chain using Python, Oracle SQL and Power BI", st["CoverMeta"]))
    story.append(Spacer(1, 16))
    story.append(Paragraph(f"<b>Submitted by</b><br/>{AUTHOR_NAME}", st["CoverMeta"]))
    story.append(Spacer(1, 16))
    story.append(Paragraph(
        "<b>Dataset</b><br/>Procurement Purchase Order &amp; Shipment Receipts Dataset<br/>"
        "2,653 raw receipt records &rarr; 2,306 PO lines across 20 suppliers", st["CoverMeta"]
    ))
    story.append(Spacer(1, 24))
    story.append(Paragraph("PROJECT REPOSITORY", ParagraphStyle("RepoLbl", fontName="Helvetica", fontSize=9.5, alignment=1, textColor=colors.HexColor("#17365D"), spaceAfter=6)))
    repo_box = Table([[REPO_URL]], colWidths=[390])
    repo_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#3B82F6")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1E3A8A")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    repo_box.hAlign = "CENTER"
    story.append(repo_box)
    story.append(PageBreak())

    # ================= PAGES 2-3: SECTIONS 1 - 10 =================
    story.append(Paragraph("1. Abstract &amp; Problem Overview", st["H1"]))
    story.append(Paragraph(
        "This project measures inbound supplier delivery reliability across manufacturing and distribution warehouses. "
        "By tracking Purchase Order (PO) adherence to promised delivery dates and ordered quantities, procurement teams can "
        "identify late or short-shipping vendors, protect production schedules, and optimize safety stock.", st["Body"]
    ))
    story.append(Paragraph(
        "The pipeline ingests 2,653 raw PO receipt records spanning 20 suppliers, 40 SKUs, and 4 warehouses (May 2025 – Oct 2026). "
        "Python standardizes and reconciles receipts to PO-line grain, Oracle SQL organizes the Star Schema and scores suppliers, "
        "and Power BI / interactive dashboards visualize rankings, trends, slicers, and exceptions.", st["Body"]
    ))
    story.append(Paragraph("<b>Main result</b>", st["Body"]))
    story.append(Paragraph(
        f"<b>{otif_pct:.2f}% OTIF</b> across {len(due):,} due PO lines (<b>{ot_pct:.2f}%</b> On-Time, <b>{if_pct:.2f}%</b> In-Full, "
        f"<b>{fill_pct:.2f}%</b> Fill Rate), exposing <b>${risk_val:,.2f}</b> in non-OTIF Order Value at Risk.", st["Body"]
    ))

    story.append(Paragraph("2. Objectives", st["H1"]))
    for obj in [
        "Clean raw PO receipts: remove duplicates, standardize mixed date formats, canonicalize supplier names, and quarantine invalid quantities/dates.",
        "Evaluate key procurement edge cases: early deliveries, missing delivery dates (open vs. overdue), and partial/split shipments.",
        "Build a Kimball Star Schema in Oracle SQL with reusable scorecard views and window-function supplier rankings.",
        "Deliver an interactive multi-page dashboard with slicers, drill-downs, and documented Composite Score weighting.",
        "Verify On-Time, In-Full, OTIF, and Composite Score across 5 benchmark suppliers and automated SQL-parity tests.",
    ]:
        story.append(Paragraph(f"&bull; {obj}", st["Body"]))

    story.append(Paragraph("3. Tools Used", st["H1"]))
    tools_rows = [
        ["Tool", "How it was used"],
        ["Python (Pandas, Matplotlib, Seaborn, Pytest)", "Raw data cleaning, PO-line rollup, OTIF scoring, charts & SQL-parity tests"],
        ["Oracle SQL (DDL, INSERT, MERGE, Views)", "Star Schema tables, constraints, supplier scorecards (DENSE_RANK) & rolling trends"],
        ["Power BI (DAX, Power Query M, HTML Preview)", "KPI cards, 5 slicers, category/supplier drill-downs & scorecard visuals"],
        ["GitHub & Automated Reporting", "Version-controlled repository, Excel workbook, PDF/Word reports & walkthrough MP4"],
    ]
    story.append(make_rl_table(tools_rows, [195, 330]))

    story.append(Paragraph("4. Dataset and Data Preparation", st["H1"]))
    story.append(Paragraph(
        "The raw feed (<i>data/raw/purchase_orders_raw.csv</i>) preserves all 2,653 original receipt rows unchanged. "
        "<i>src/clean_and_score.py</i> removes 45 exact duplicates, quarantines 34 hard schema errors (8 invalid master keys, "
        "14 negative/zero quantities, 12 delivery-before-order dates) into <i>dq_exceptions.csv</i>, standardizes 2,169 non-ISO date strings, "
        "and rolls up 208 split multi-installment deliveries into 2,306 clean PO lines (2,145 Completed, 58 Overdue Missing, 38 Open In-Transit, 65 Cancelled).", st["Body"]
    ))

    story.append(Paragraph("5. Project Workflow", st["H1"]))
    for idx, step in enumerate([
        "Ingest and audit raw Purchase Order receipt CSV (preserve raw source unchanged).",
        "Clean, standardize, quarantine invalid records, and roll up split receipts to PO-line grain in Python.",
        "Calculate On-Time, In-Full, OTIF, Fill Rate, and Composite Supplier Score (0–100).",
        "Load Star Schema (DIM_SUPPLIER, DIM_PRODUCT, DIM_WAREHOUSE, DIM_DATE, FACT_PO_LINES) in Oracle SQL.",
        "Execute analytical views and verify exact parity across Python, SQL, and 5 benchmark suppliers.",
        "Build multi-page Power BI / interactive dashboard views with slicers, drill-downs, and insights report.",
    ], start=1):
        story.append(Paragraph(f"{idx}. {step}", st["Body"]))

    story.append(Paragraph("6. Dashboard, Key Test Cases and Validation", st["H1"]))
    story.append(Paragraph(
        "<b>Composite Score Formula:</b> 0.50 &times; OTIF% + 0.25 &times; On-Time% + 0.15 &times; In-Full% + 0.10 &times; min(100, Fill Rate%). "
        "Tiers: <i>Platinum</i> (&ge;90), <i>Gold</i> (80–89.9), <i>Silver</i> (65–79.9), <i>At-Risk</i> (&lt;65). "
        "All 3 Key Test Cases were validated: <b>262 Early deliveries</b> (On-Time=1, flagged separately), "
        "<b>58 Overdue Missing dates</b> (SLA fail=0 + logged) vs. <b>38 Open In-Transit</b> (excluded), and "
        "<b>208 Split + 324 Short shipments</b>. Automated <i>pytest</i> SQL-parity suite passed 3/3 tests.", st["Body"]
    ))
    kf_rows = [
        ["Due PO Lines", "On-Time Rate", "In-Full Rate", "OTIF Rate", "Fill Rate", "Order Value at Risk"],
        [f"{len(due):,}", f"{ot_pct:.2f}%", f"{if_pct:.2f}%", f"{otif_pct:.2f}%", f"{fill_pct:.2f}%", f"${risk_val:,.2f}"],
    ]
    story.append(make_rl_table(kf_rows, [75, 80, 80, 80, 80, 125], hdr_hex="#0F4C81", center_all=True))
    story.append(Spacer(1, 8))

    v5_rows = [["Code", "Supplier Name", "Due", "Early", "Partial/Split", "Overdue Missing", "OT%", "OTIF%", "Score (Tier)"]]
    for _, r in v5.iterrows():
        v5_rows.append([
            r["supplier_code"], r["supplier_name"], str(int(r["due_po_lines"])),
            str(int(r["early_lines"])), str(int(r["partial_or_split_lines"])), str(int(r["overdue_missing_lines"])),
            f"{r['on_time_pct']:.2f}%", f"{r['otif_pct']:.2f}%", f"{r['composite_score']:.2f} ({r['performance_tier']})"
        ])
    story.append(make_rl_table(v5_rows, [46, 122, 30, 34, 56, 66, 44, 46, 80], hdr_hex="#00897B", center_all=True))

    story.append(Paragraph("7. Main Findings", st["H1"]))
    for f_txt in [
        "<b>At-Risk Concentration:</b> Bottom-4 suppliers (SUP-019, SUP-014, SUP-020, SUP-018) drive $1,850,495.65 (35.3%) of all at-risk spend.",
        "<b>Hidden Short-Shipping (SUP-009):</b> Vanguard Microelectronics scores 86.41% On-Time but drops to 67.96% In-Full (60.19% OTIF) across 46 partial/split orders.",
        "<b>Severe Delay Tail &amp; Unclosed POs:</b> 52.1% of late deliveries (219/420) exceed 7 days late ($1.67M), alongside 58 unclosed overdue missing receipts ($412K).",
    ]:
        story.append(Paragraph(f"&bull; {f_txt}", st["Body"]))

    story.append(Paragraph("8. Limitations", st["H1"]))
    story.append(Paragraph(
        "The raw Purchase Order dataset is deterministically generated (seed=42) to cover every required procurement edge case within an "
        "18-month cutoff window (2026-10-31). Oracle SQL scripts were syntax-authored for Oracle 19c+/26ai Free and verified mathematically "
        "via SQLite parity tests because Oracle DB and Power BI Desktop are not installed locally on the build host (Power BI DAX, Power Query M, "
        "theme JSON, build guide, and interactive HTML dashboard preview are provided).", st["Body"]
    ))

    story.append(Paragraph("9. Conclusion", st["H1"]))
    story.append(Paragraph(
        "This project integrates Python data engineering, Oracle SQL dimensional modeling, and interactive BI reporting into a single "
        "reconciled supplier governance framework. Moving from date-only tracking to weighted OTIF scoring exposes hidden shortfall risks "
        "and prioritizes high-impact vendor reallocation.", st["Body"]
    ))

    story.append(Paragraph("10. References", st["H1"]))
    for ref in [
        "Pandas Documentation: https://pandas.pydata.org/docs/",
        "Oracle SQL Language Reference: https://docs.oracle.com/en/database/",
        "Power BI & DAX Documentation: https://learn.microsoft.com/en-us/power-bi/",
    ]:
        story.append(Paragraph(f"&bull; {ref}", st["Body"]))
    story.append(PageBreak())

    # ================= PAGES 5-7: SECTION 11 PYTHON & STAR SCHEMA =================
    story.append(Paragraph("11. Python Implementation (EDA, Star Schema & Cleaning)", st["H1"]))
    story.append(Paragraph(
        "<i>src/clean_and_score.py</i> and <i>notebooks/01_eda_cleaning_and_verification.ipynb</i> execute full data cleaning, "
        "deduplication, date standardization, split-shipment aggregation, and OTIF verification. All 2,653 raw records reconcile cleanly:", st["Body"]
    ))
    dq_rows = [["Pipeline Audit Step", "Count", "Notes"]] + [[r["metric"], str(r["count"]), r["notes"]] for _, r in dq.head(10).iterrows()]
    story.append(make_rl_table(dq_rows, [205, 50, 268], "#0F4C81"))
    story.append(Spacer(1, 8))
    add_rl_figure(story, IMG_DIR / "star_schema_diagram.png", "Figure 1: Kimball Star-Schema & Entity-Relationship Diagram (FACT_PO_LINES & 4 Dimensions)", st, 6.4, 3.6)
    story.append(PageBreak())

    add_rl_figure(story, IMG_DIR / "chart_01_supplier_scorecard.png", "Figure 2: Supplier Composite Performance Scorecard & Tier Ranking (n = 20 Suppliers)", st, 6.5, 4.0)
    add_rl_figure(story, IMG_DIR / "chart_02_ot_vs_if_quadrant.png", "Figure 3: On-Time % vs In-Full % Quadrant Exposing SUP-009 Partial Shipments", st, 6.4, 3.7)
    story.append(PageBreak())

    add_rl_figure(story, IMG_DIR / "chart_03_monthly_otif_trend.png", "Figure 4: Monthly OTIF % Trend & 3-Month Rolling Average (May 2025 – Oct 2026)", st, 6.6, 3.6)
    add_rl_figure(story, IMG_DIR / "chart_04_timing_and_category.png", "Figure 5: Delivery Timing Buckets (Early/Late/Missing) & Category x Warehouse Heatmap", st, 6.6, 3.6)
    story.append(PageBreak())

    # ================= PAGES 8-9: SECTION 12 ORACLE SQL =================
    story.append(Paragraph("12. Oracle SQL Implementation & Verification", st["H1"]))
    story.append(Paragraph(
        "All Oracle scripts reside in <i>sql/oracle/</i> using standard Oracle syntax (<i>VARCHAR2</i>, <i>NUMBER</i>, <i>CONSTRAINT</i>, "
        "<i>NVL</i>, <i>TRUNC</i>, <i>DENSE_RANK() OVER</i>, <i>CREATE OR REPLACE VIEW</i>):", st["Body"]
    ))
    for item in [
        "<b>01_ddl_tables.sql</b> — Creates 4 Dimensions, FACT_PO_LINES, FACT_SHIPMENT_RECEIPTS, staging & ETL_DATA_QUALITY_LOG.",
        "<b>02_load_data.sql &amp; 02_load_data.ctl</b> — Pure-Oracle INSERT load script (2,994 lines for Oracle FreeSQL/SQL Developer) + SQL*Loader control file.",
        "<b>02_load_staging_and_merge.sql</b> — In-database deduplication, date standardization, quarantine logging, and MERGE.",
        "<b>03_views_scorecards.sql</b> — Creates VW_PO_DELIVERY_PERFORMANCE, VW_SUPPLIER_SCORECARD, VW_MONTHLY_OTIF_TREND, VW_CATEGORY_WAREHOUSE_OTIF, VW_DELIVERY_EXCEPTIONS.",
        "<b>04_analytical_queries.sql &amp; 05_verification_5_suppliers.sql</b> — Business KPIs, test-case breakdown, and 5-supplier verification.",
    ]:
        story.append(Paragraph(f"&bull; {item}", st["Body"]))
    story.append(Spacer(1, 6))
    add_rl_figure(story, IMG_DIR / "sql_console_scorecard.png", "Figure 6: SQL-Parity Execution Output — Star Schema & 5-Supplier Scorecard Verification", st, 6.6, 3.9)
    story.append(PageBreak())

    add_rl_figure(story, IMG_DIR / "sql_console_trend_and_tests.png", "Figure 7: SQL-Parity Execution Output — Portfolio KPIs & Key Test-Case Audit", st, 6.4, 3.25)
    sc_rows = [["Rank", "Code", "Supplier Name", "Due", "OT%", "IF%", "OTIF%", "Score", "Tier", "At-Risk $"]]
    for _, r in sc.iterrows():
        sc_rows.append([
            str(int(r["supplier_rank"])), r["supplier_code"], r["supplier_name"], str(int(r["due_po_lines"])),
            f"{r['on_time_pct']:.1f}", f"{r['in_full_pct']:.1f}", f"{r['otif_pct']:.1f}",
            f"{r['composite_score']:.2f}", r["performance_tier"], f"${r['at_risk_value']:,.0f}"
        ])
    story.append(make_rl_table(sc_rows, [28, 44, 138, 28, 36, 36, 38, 42, 48, 70], center_all=True, vpad=2))
    story.append(PageBreak())

    # ================= PAGES 10-11: SECTION 13 DASHBOARD VIEWS =================
    story.append(Paragraph("13. Power BI & Interactive Dashboard Implementation", st["H1"]))
    story.append(Paragraph(
        "The Dashboard architecture (<i>powerbi/measures.dax</i>, <i>power_query_transform.m</i>, <i>theme_supply_chain.json</i>, and live "
        "interactive preview <i>dashboard/index.html</i>) models the full Star Schema, implements dynamic DAX ranking and OTIF measures, "
        "and supports 5 slicers (Region, Contract Tier, Category, Warehouse, Month) plus Category &rarr; Supplier &rarr; PO drill-downs:", st["Body"]
    ))
    add_rl_figure(story, IMG_DIR / "dashboard_page1_overview.png", "Figure 8: Dashboard Executive Overview (Full Dataset View: 67.86% OTIF, $5.24M At Risk)", st, 6.7, 3.7)
    add_rl_figure(story, IMG_DIR / "dashboard_view2_slicer_tier.png", "Figure 9: Dashboard Filtered by Contract Tier Slicer (Standard Tier: 52.31% OTIF, $3.80M At Risk)", st, 6.7, 3.7)
    story.append(PageBreak())

    add_rl_figure(story, IMG_DIR / "dashboard_view3_slicer_category.png", "Figure 10: Dashboard Filtered by Category Slicer (Industrial Fasteners: 64.90% OTIF)", st, 6.7, 3.7)
    add_rl_figure(story, IMG_DIR / "dashboard_page3_exceptions.png", "Figure 11: Exceptions, Warehouse x Category Bottlenecks & 5-Supplier Verification Drill-Down", st, 6.7, 3.7)
    story.append(PageBreak())

    # ================= PAGES 12-15: STRUCTURED BUSINESS INSIGHTS SUMMARY =================
    story.append(Paragraph("Business Insights Summary — Supplier Delivery Performance", st["TitleHero"]))
    story.append(Paragraph(
        f"<b>Overall Portfolio Snapshot:</b> Across <b>{len(due):,}</b> due PO lines totaling <b>${due_val:,.2f}</b>, "
        f"overall OTIF is <b>{otif_pct:.2f}%</b> (On-Time <b>{ot_pct:.2f}%</b>, In-Full <b>{if_pct:.2f}%</b>), "
        f"leaving <b>${risk_val:,.2f}</b> at risk.", st["Body"]
    ))

    insights_pages = [
        (
            "Insight 1: Bottom-4 At-Risk Suppliers Drive 35.3% of All Spend at Risk",
            "Four Standard-tier vendors (MetroBox Packaging 53.02, Horizon Freight 51.25, Atlas Raw Materials 48.93, Summit Industrial 45.78) average 33.7%–39.5% OTIF and account for $1,850,495.65 in non-OTIF spend despite representing only 21.1% of due lines.",
            "Supplier Performance Tier — At-Risk (< 65 Composite Score)",
            "Reallocating 30%–40% of spend from At-Risk vendors toward Platinum performers (Apex Precision 97.82, Nordic Alloy 95.17) recovers over $700K in reliable supply immediately.",
            "chart_01_supplier_scorecard.png",
            "Figure 12: Supplier Composite Score Ranking Highlighting Tier Polarization",
        ),
        (
            "Insight 2: On-Time Tracking Masks Partial Short-Shipments (SUP-009 Case Study)",
            "Vanguard Microelectronics (SUP-009) delivers 86.41% On-Time, yet its In-Full rate collapses to 67.96% across 46 partial/split orders, dragging OTIF to 60.19% (Rank #13, $316,208 at risk).",
            "Supplier — SUP-009 Vanguard Microelectronics (Silver Tier)",
            "Tracking dates without quantity completeness masks production shortfalls. Enforcing >=95% In-Full SLA clauses closes chronic partial backorders.",
            "chart_02_ot_vs_if_quadrant.png",
            "Figure 13: On-Time % vs In-Full % Quadrant Showing SUP-009 Divergence",
        ),
        (
            "Insight 3: Summer OTIF Slide & Severe Delay Tail (>7 Days Late)",
            "Monthly OTIF declined from 74.53% (Feb 2026) to 59.70% (Aug 2026) before recovering to 68.70% in Oct 2026. Over half of late lines (219 / 420 = 52.1%) exceed 7 days late ($1.67M), plus 58 unclosed overdue missing receipts ($412K).",
            "Timeline — May–Aug 2026 & Overdue Missing Receipt Queue",
            "Long-tail delays (>7d) exhaust warehouse safety stock. Weekly escalation of missing receipts via VW_DELIVERY_EXCEPTIONS eliminates blind spots.",
            "chart_03_monthly_otif_trend.png",
            "Figure 14: 18-Month OTIF % & 3-Month Rolling Average Trend",
        ),
        (
            "Insight 4: Category & Warehouse Hotspots + Early Delivery Congestion",
            "Industrial Fasteners (64.90% OTIF) and Dallas Logistics Center (66.67% OTIF, $1.46M risk) show the lowest compliance, while 262 PO lines ($1.94M) arrived early ahead of promised dates.",
            "Category — Industrial Fasteners | Site — WH-DAL & WH-MUM",
            "Dual-sourcing Industrial Fasteners at WH-MUM (59.3% OTIF) and instituting +-2 day dock windows prevents both stock-outs and early receiving bottlenecks.",
            "chart_04_timing_and_category.png",
            "Figure 15: Delivery Timing Buckets & Category x Warehouse OTIF Heatmap",
        ),
    ]

    for idx, (head, shows, cat, why, img_name, cap) in enumerate(insights_pages):
        if idx in (1, 2, 3):
            story.append(PageBreak())
        story.append(Paragraph(head, st["H1"]))
        story.append(Paragraph(f"&bull; <b>What the data shows:</b> {shows}", st["Body"]))
        story.append(Paragraph(f"&bull; <b>Relevant category:</b> {cat}", st["Body"]))
        story.append(Paragraph(f"&bull; <b>Why it matters:</b> {why}", st["Body"]))
        add_rl_figure(story, IMG_DIR / img_name, cap, st, 6.4, 3.6)

    doc.build(story, onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome)
    return out_pdf


def build_complete_docx(t: dict[str, pd.DataFrame]) -> Path:
    """Build matching editable Word (.docx) Project Report."""
    out_docx = SUB_DIR / "11_Project_Report_Complete.docx"
    document = docx.Document()

    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    h = document.add_heading("SUPPLIER DELIVERY PERFORMANCE DASHBOARD", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for txt in [
        "A Short Project Report",
        "Project No. 26 — Operations, IT and Supply Chain using Python, Oracle SQL and Power BI",
        f"Submitted by: {AUTHOR_NAME}",
        "Dataset: Procurement Purchase Order & Shipment Receipts (2,653 raw records -> 2,306 PO lines)",
        f"Repository: {REPO_URL}",
    ]:
        p = document.add_paragraph(txt)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    document.add_page_break()

    fact = t["fact"]
    due = fact[fact["is_due_for_otif"] == 1]
    sc = t["score"]
    v5 = t["verify5"]
    dq = t["dq"]

    document.add_heading("1. Project Overview & KPI Definitions", level=1)
    document.add_paragraph(
        "This project evaluates inbound supplier delivery reliability across 20 suppliers, 40 SKUs, and 4 warehouses (May 2025 - Oct 2026). "
        "Composite Score = 0.50*OTIF% + 0.25*On-Time% + 0.15*In-Full% + 0.10*Capped Fill Rate%."
    )

    kpis = [
        ("On-Time Rate (OT %)", f"{due['is_on_time'].mean()*100:.2f}%"),
        ("In-Full Rate (IF %)", f"{due['is_in_full'].mean()*100:.2f}%"),
        ("OTIF Rate (%)", f"{due['is_otif'].mean()*100:.2f}%"),
        ("Quantity Fill Rate (%)", f"{due['delivered_qty'].sum()/due['ordered_qty'].sum()*100:.2f}%"),
        ("Due PO Lines", f"{len(due):,}"),
        ("Order Value at Risk", f"${due[due['is_otif']==0]['order_value'].sum():,.2f}"),
    ]
    tbl_k = document.add_table(rows=1, cols=2)
    tbl_k.style = "Table Grid"
    tbl_k.rows[0].cells[0].text = "KPI Metric"
    tbl_k.rows[0].cells[1].text = "Verified Value"
    for k, v in kpis:
        r = tbl_k.add_row().cells
        r[0].text = k
        r[1].text = v

    document.add_heading("2. Star-Schema / ER Diagram", level=1)
    document.add_picture(str(IMG_DIR / "star_schema_diagram.png"), width=Inches(6.4))

    document.add_heading("3. Data-Quality Audit Summary", level=1)
    tbl_dq = document.add_table(rows=1, cols=3)
    tbl_dq.style = "Table Grid"
    for idx, col in enumerate(["Metric", "Count", "Notes"]):
        tbl_dq.rows[0].cells[idx].text = col
    for _, row in dq.iterrows():
        c = tbl_dq.add_row().cells
        c[0].text = str(row["metric"])
        c[1].text = str(row["count"])
        c[2].text = str(row["notes"])

    document.add_heading("4. Supplier Scorecard Ranking (n = 20)", level=1)
    tbl_sc = document.add_table(rows=1, cols=8)
    tbl_sc.style = "Table Grid"
    for idx, col in enumerate(["Rank", "Code", "Supplier", "Due", "OT%", "IF%", "OTIF%", "Score (Tier)"]):
        tbl_sc.rows[0].cells[idx].text = col
    for _, row in sc.iterrows():
        c = tbl_sc.add_row().cells
        c[0].text = str(int(row["supplier_rank"]))
        c[1].text = str(row["supplier_code"])
        c[2].text = str(row["supplier_name"])
        c[3].text = str(int(row["due_po_lines"]))
        c[4].text = f"{row['on_time_pct']:.1f}%"
        c[5].text = f"{row['in_full_pct']:.1f}%"
        c[6].text = f"{row['otif_pct']:.1f}%"
        c[7].text = f"{row['composite_score']:.2f} ({row['performance_tier']})"

    document.add_heading("5. Five-Supplier Verification Audit", level=1)
    tbl_v5 = document.add_table(rows=1, cols=6)
    tbl_v5.style = "Table Grid"
    for idx, col in enumerate(["Code", "Supplier", "Early", "Partial", "Overdue", "Score Formula Verification"]):
        tbl_v5.rows[0].cells[idx].text = col
    for _, row in v5.iterrows():
        c = tbl_v5.add_row().cells
        c[0].text = str(row["supplier_code"])
        c[1].text = str(row["supplier_name"])
        c[2].text = str(int(row["early_lines"]))
        c[3].text = str(int(row["partial_or_split_lines"]))
        c[4].text = str(int(row["overdue_missing_lines"]))
        c[5].text = str(row["score_formula_check"])

    document.add_heading("6. SQL Verification & Dashboard Slicer Views", level=1)
    for img_name in [
        "sql_console_scorecard.png",
        "sql_console_trend_and_tests.png",
        "dashboard_page1_overview.png",
        "dashboard_view2_slicer_tier.png",
        "dashboard_view3_slicer_category.png",
        "dashboard_page3_exceptions.png",
    ]:
        document.add_picture(str(IMG_DIR / img_name), width=Inches(6.4))

    document.add_heading("7. Business Insights Summary", level=1)
    for txt in [
        "Bottom-4 At-Risk suppliers generate $1,850,495.65 (35.3%) of all non-OTIF spend; shift 30-40% volume to Platinum partners.",
        "Vanguard Microelectronics (SUP-009) masks chronic partial shipments (67.96% IF%) behind 86.41% On-Time delivery.",
        "58 overdue PO lines ($412,379.40) have no recorded receipt past promised date and require weekly ASN escalation.",
        "262 early deliveries ($1.94M) create receiving congestion; enforce +-2 day dock scheduling windows.",
    ]:
        document.add_paragraph(txt, style="List Bullet")

    document.save(out_docx)
    return out_docx


def build_code_pdfs(t: dict[str, pd.DataFrame]) -> list[Path]:
    st = rl_styles()
    outputs: list[Path] = []

    # 12: Oracle SQL PDF
    p_sql = SUB_DIR / "12_Oracle_SQL_Scripts_and_Verification.pdf"
    doc_sql = SimpleDocTemplate(str(p_sql), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=38, bottomMargin=38)
    s_sql = [
        Paragraph("Oracle SQL Warehouse Scripts & 5-Supplier Verification", st["TitleHero"]),
        Paragraph("Includes Star Schema DDL, pure-SQL INSERT sample, SQL*Loader control file, Staging MERGE, Views, Queries, and Verification.", st["Body"]),
    ]
    for fname in [
        "01_ddl_tables.sql",
        "02_load_data.sql",
        "02_load_data.ctl",
        "02_load_staging_and_merge.sql",
        "03_views_scorecards.sql",
        "04_analytical_queries.sql",
        "05_verification_5_suppliers.sql",
    ]:
        s_sql.append(Paragraph(f"Script: sql/oracle/{fname}", st["H1"]))
        raw_txt = (SQL_DIR / fname).read_text(encoding="utf-8")
        if fname == "02_load_data.sql":
            preview = "\n".join(raw_txt.splitlines()[:32]) + f"\n\n-- ... ({len(raw_txt.splitlines())} total INSERT lines in sql/oracle/02_load_data.sql) ..."
            s_sql.append(Preformatted(preview, st["CodeBlock"]))
        else:
            s_sql.append(Preformatted(raw_txt, st["CodeBlock"]))
        s_sql.append(Spacer(1, 8))
    add_rl_figure(s_sql, IMG_DIR / "sql_console_scorecard.png", "Verified SQL Output: 5-Supplier Scorecard & Tier Totals", st, 6.5, 3.8)
    doc_sql.build(s_sql)
    outputs.append(p_sql)

    # 13: Python & Tests PDF
    p_py = SUB_DIR / "13_Python_Code_and_Test_Verification.pdf"
    doc_py = SimpleDocTemplate(str(p_py), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=38, bottomMargin=38)
    s_py = [
        Paragraph("Python Cleaning, OTIF Scoring & SQL-Parity Verification", st["TitleHero"]),
        Paragraph("Contains production pipeline code (src/clean_and_score.py) and automated pytest + SQLite parity tests.", st["Body"]),
        Paragraph("1. Cleaning & Scoring Pipeline (src/clean_and_score.py)", st["H1"]),
        Preformatted((SRC_DIR / "clean_and_score.py").read_text(encoding="utf-8"), st["CodeBlock"]),
        PageBreak(),
        Paragraph("2. Automated Test Suite (tests/test_pipeline_and_sql_parity.py)", st["H1"]),
        Preformatted((ROOT_DIR / "tests" / "test_pipeline_and_sql_parity.py").read_text(encoding="utf-8"), st["CodeBlock"]),
    ]
    doc_py.build(s_py)
    outputs.append(p_py)

    # 14: Data Quality & Insights PDF
    p_dq = SUB_DIR / "14_Data_Quality_and_Insights_Report.pdf"
    doc_dq = SimpleDocTemplate(str(p_dq), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    dq = t["dq"]
    dq_rows = [["Audit Metric", "Count", "Notes"]] + [[r["metric"], str(r["count"]), r["notes"]] for _, r in dq.iterrows()]
    s_dq = [
        Paragraph("Data-Quality Audit & Executive Insights Report", st["TitleHero"]),
        Paragraph("1. Pipeline Row Reconciliation (2,653 Raw Rows -> 2,306 PO Lines)", st["H1"]),
        make_rl_table(dq_rows, [215, 55, 260], "#00897B"),
        Spacer(1, 10),
        Paragraph("2. Key Findings & Visual Proof", st["H1"]),
        Paragraph("Overall Portfolio OTIF is 67.86% (On-Time 78.30%, In-Full 82.66%), placing $5,244,369.55 of due spend at risk.", st["Body"]),
    ]
    add_rl_figure(s_dq, IMG_DIR / "chart_01_supplier_scorecard.png", "Supplier Composite Scorecard Ranking", st, 6.4, 3.8)
    add_rl_figure(s_dq, IMG_DIR / "chart_04_timing_and_category.png", "Delivery Timing Buckets & Category x Warehouse Matrix", st, 6.5, 3.6)
    doc_dq.build(s_dq)
    outputs.append(p_dq)

    # 15: Power BI & DAX Guide PDF
    p_pbi = SUB_DIR / "15_Power_BI_Dashboard_and_DAX_Guide.pdf"
    doc_pbi = SimpleDocTemplate(str(p_pbi), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=38, bottomMargin=38)
    s_pbi = [
        Paragraph("Power BI Dashboard Showcase, DAX Measures & Build Guide", st["TitleHero"]),
        Paragraph("Dashboard Full View, Slicer Filters, Drill-Down Views, Complete DAX Measures, and Power Query M Script.", st["Body"]),
    ]
    for pg, cap in [
        ("dashboard_page1_overview.png", "Dashboard Overview (Full Dataset)"),
        ("dashboard_view2_slicer_tier.png", "Filtered by Contract Tier Slicer (Standard)"),
        ("dashboard_view3_slicer_category.png", "Filtered by Category Slicer (Industrial Fasteners)"),
        ("dashboard_page2_scorecard.png", "Supplier Scorecard & Quadrant"),
        ("dashboard_page3_exceptions.png", "Exceptions & 5-Supplier Verification Drill-Down"),
    ]:
        add_rl_figure(s_pbi, IMG_DIR / pg, cap, st, 6.6, 3.8)
    s_pbi.append(PageBreak())
    s_pbi.append(Paragraph("DAX Measures Library (powerbi/measures.dax)", st["H1"]))
    s_pbi.append(Preformatted((PBI_DIR / "measures.dax").read_text(encoding="utf-8"), st["CodeBlock"]))
    s_pbi.append(Paragraph("Power Query M Script (powerbi/power_query_transform.m)", st["H1"]))
    s_pbi.append(Preformatted((PBI_DIR / "power_query_transform.m").read_text(encoding="utf-8"), st["CodeBlock"]))
    doc_pbi.build(s_pbi)
    outputs.append(p_pbi)

    # 16: Synopsis, SRS & Data Dictionary PDF (parsed neatly into Paragraphs & Tables)
    p_srs = SUB_DIR / "16_Synopsis_SRS_and_Data_Dictionary.pdf"
    doc_srs = SimpleDocTemplate(str(p_srs), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=42)
    s_srs = [
        Paragraph("Project Synopsis, SRS &amp; Data Dictionary (Project 26)", st["TitleHero"]),
        Paragraph("Covers Problem Statement, 4 Objectives, 5 Business Questions, 6-Week Plan, Functional &amp; Non-Functional Requirements (FR/NFR), and Star-Schema Data Dictionary.", st["Body"]),
    ]

    def append_markdown_clean(story_list: list, md_path: Path, col_widths_fn=None) -> None:
        lines = md_path.read_text(encoding="utf-8").splitlines()
        tbl_buf: list[list[str]] = []

        def flush_table():
            if not tbl_buf:
                return
            rows = [r for r in tbl_buf if not all(set(c.strip()) <= set("-:") for c in r)]
            if rows:
                ncols = len(rows[0])
                widths = col_widths_fn(ncols) if col_widths_fn else [525.0 / ncols] * ncols
                wrapped = [[Paragraph(c.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), ParagraphStyle("TblCell", fontName="Helvetica-Bold" if r_i == 0 else "Helvetica", fontSize=7.4, leading=9.5, textColor=colors.white if r_i == 0 else colors.HexColor("#0F172A"))) for c in row] for r_i, row in enumerate(rows)]
                story_list.append(make_rl_table(wrapped, widths, vpad=3))
                story_list.append(Spacer(1, 6))
            tbl_buf.clear()

        for raw in lines:
            s = raw.strip()
            if s.startswith("|") and s.endswith("|"):
                tbl_buf.append([c.strip() for c in s.strip("|").split("|")])
                continue
            flush_table()
            if not s or s == "---":
                continue
            esc = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if s.startswith("# "):
                story_list.append(Paragraph(esc[2:], st["H1"]))
            elif s.startswith("## "):
                story_list.append(Paragraph(esc[3:], st["H1"]))
            elif s.startswith("### "):
                story_list.append(Paragraph(esc[4:], st["H2"]))
            elif s.startswith("- "):
                story_list.append(Paragraph(f"&bull; {esc[2:]}", st["Body"]))
            else:
                story_list.append(Paragraph(esc, st["Body"]))
        flush_table()

    append_markdown_clean(s_srs, ROOT_DIR / "docs" / "05_synopsis_and_srs.md")
    s_srs.append(PageBreak())
    append_markdown_clean(
        s_srs,
        ROOT_DIR / "docs" / "06_data_dictionary.md",
        col_widths_fn=lambda n: [95, 100, 68, 145, 122] if n == 5 else [525.0 / n] * n,
    )
    doc_srs.build(s_srs, onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome)
    outputs.append(p_srs)
    return outputs


def build_demo_video(t: dict[str, pd.DataFrame]) -> Path:
    """Create a 1280x720 MP4 walkthrough demo video using Pillow + imageio-ffmpeg."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = DEMO_DIR / "supplier_delivery_demo.mp4"

    W, H = 1280, 720
    FPS = 24

    try:
        font_title = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 34)
        font_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    def make_title_slide(headline: str, bullets: list[str], step_txt: str) -> Image.Image:
        img = Image.new("RGB", (W, H), (15, 23, 42))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 92], fill=(15, 76, 129))
        d.text((48, 26), headline, font=font_title, fill=(255, 255, 255))
        d.text((W - 240, 34), step_txt, font=font_sm, fill=(186, 230, 253))
        y = 155
        for b in bullets:
            d.rounded_rectangle([54, y, W - 54, y + 66], radius=10, fill=(30, 41, 59), outline=(51, 65, 85), width=2)
            d.text((80, y + 18), b, font=font_sub, fill=(241, 245, 249))
            y += 88
        d.text((48, H - 46), "Project 26: Supplier Delivery Performance Dashboard  |  Python + Oracle SQL + Power BI", font=font_sm, fill=(148, 163, 184))
        return img

    def make_image_slide(caption: str, subtitle: str, img_path: Path, step_txt: str) -> Image.Image:
        canvas = Image.new("RGB", (W, H), (248, 250, 252))
        d = ImageDraw.Draw(canvas)
        d.rectangle([0, 0, W, 74], fill=(15, 76, 129))
        d.text((34, 14), caption, font=font_sub, fill=(255, 255, 255))
        d.text((34, 44), subtitle, font=font_sm, fill=(203, 213, 225))
        d.text((W - 180, 26), step_txt, font=font_sm, fill=(186, 230, 253))
        with Image.open(img_path).convert("RGB") as im:
            im.thumbnail((W - 60, H - 108), Image.Resampling.LANCZOS)
            ix = (W - im.width) // 2
            iy = 84 + ((H - 108) - im.height) // 2
            canvas.paste(im, (ix, iy))
        return canvas

    slides = [
        (make_title_slide(
            "Supplier Delivery Performance Dashboard",
            [
                "Domain: Operations, IT & Supply Chain  |  Snapshot: 2026-10-31",
                "Stack: Python (pandas) + Oracle SQL (Star Schema & Views) + Power BI (DAX)",
                "Key Test Cases: Early Deliveries, Missing Delivery Dates, Partial & Split Shipments",
                "Portfolio Result: 67.86% OTIF | 78.30% On-Time | 82.66% In-Full | $5.24M At Risk",
            ],
            "Slide 1 / 8"
        ), 5.0),
        (make_image_slide(
            "Kimball Star Schema & Oracle Data Warehouse",
            "FACT_PO_LINES (PO-Line grain) linked to 4 Conformed Dimensions + Split Receipt Detail",
            IMG_DIR / "star_schema_diagram.png", "Slide 2 / 8"
        ), 6.0),
        (make_image_slide(
            "Oracle SQL Scorecard & 5-Supplier Verification",
            "VW_SUPPLIER_SCORECARD & SQL-Parity Tests Passed (3/3 pytest)",
            IMG_DIR / "sql_console_scorecard.png", "Slide 3 / 8"
        ), 6.0),
        (make_image_slide(
            "Dashboard Page 1: Executive Delivery Overview",
            "Portfolio KPIs, 18-Month OTIF Trend, Delivery Timing Buckets & Warehouse Risk",
            IMG_DIR / "dashboard_page1_overview.png", "Slide 4 / 8"
        ), 7.0),
        (make_image_slide(
            "Dashboard Slicer View: Standard Contract Tier",
            "Dynamic Filtering Exposes 52.31% OTIF & $3.80M Spend at Risk in Standard Vendors",
            IMG_DIR / "dashboard_view2_slicer_tier.png", "Slide 5 / 8"
        ), 6.0),
        (make_image_slide(
            "Dashboard Page 2: Supplier Scorecard & Ranking",
            "Composite Score = 0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*Capped Fill Rate%",
            IMG_DIR / "dashboard_page2_scorecard.png", "Slide 6 / 8"
        ), 7.0),
        (make_image_slide(
            "Dashboard Page 3: Exceptions & 5-Supplier Verification",
            "Warehouse x Category Bottlenecks, Split vs Short Impact & Manual/SQL Verification",
            IMG_DIR / "dashboard_page3_exceptions.png", "Slide 7 / 8"
        ), 7.0),
        (make_title_slide(
            "Executive Insights & Procurement Actions",
            [
                "1. Shift 30-40% volume from Bottom-4 At-Risk suppliers ($1.85M at risk) to Platinum vendors",
                "2. Enforce >=95% Fill-Rate SLA penalties on Vanguard Microelectronics (SUP-009)",
                "3. Automate weekly Oracle alerts for 58 overdue PO lines missing delivery receipts",
                "4. Apply +-2 day dock delivery windows for early-arriving Strategic suppliers (262 lines)",
            ],
            "Slide 8 / 8"
        ), 6.0),
    ]

    writer = imageio.get_writer(str(out_mp4), fps=FPS, codec="libx264", macro_block_size=16)
    try:
        prev_arr = None
        for slide_img, duration_sec in slides:
            arr = np.asarray(slide_img, dtype=np.uint8)
            if prev_arr is not None:
                fade_frames = int(0.4 * FPS)
                for f in range(fade_frames):
                    alpha = (f + 1) / fade_frames
                    blended = ((1.0 - alpha) * prev_arr + alpha * arr).astype(np.uint8)
                    writer.append_data(blended)
            hold_frames = int(duration_sec * FPS)
            for _ in range(hold_frames):
                writer.append_data(arr)
            prev_arr = arr
    finally:
        writer.close()
    return out_mp4


def main() -> None:
    copy_submission_csvs()
    t = load_tables()
    p10 = build_complete_pdf(t)
    p11 = build_complete_docx(t)
    code_pdfs = build_code_pdfs(t)
    mp4 = build_demo_video(t)
    print("Generated submission docs & video:", p10.name, p11.name, [p.name for p in code_pdfs], mp4.name)


if __name__ == "__main__":
    main()
