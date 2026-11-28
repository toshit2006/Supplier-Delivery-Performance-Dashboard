"""Generate submission PDFs, Word (.docx), CSV exports, and MP4 walkthrough demo video."""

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


def rl_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleHero", parent=styles["Title"], fontSize=22, leading=26, textColor=colors.HexColor("#0F4C81"), spaceAfter=10))
    styles.add(ParagraphStyle(name="H1", parent=styles["Heading1"], fontSize=14, leading=18, textColor=colors.HexColor("#0F4C81"), spaceBefore=10, spaceAfter=6))
    styles.add(ParagraphStyle(name="H2", parent=styles["Heading2"], fontSize=11.5, leading=15, textColor=colors.HexColor("#00897B"), spaceBefore=8, spaceAfter=4))
    styles.add(ParagraphStyle(name="Body", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1E293B"), spaceAfter=5))
    styles.add(ParagraphStyle(name="CodeBlock", fontName="Courier", fontSize=7.0, leading=8.8, textColor=colors.HexColor("#0F172A"), backColor=colors.HexColor("#F1F5F9"), leftIndent=6, rightIndent=6))
    return styles


def make_rl_table(rows: list[list[str]], col_widths: list[float] | None = None, hdr_hex="#0F4C81"):
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(hdr_hex)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def add_rl_image(story: list, img_path: Path, width_in: float = 6.9) -> None:
    with Image.open(img_path) as im:
        w, h = im.size
    aspect = h / float(w)
    story.append(RLImage(str(img_path), width=width_in * inch, height=width_in * aspect * inch))
    story.append(Spacer(1, 8))


def load_tables():
    return {
        "fact": pd.read_csv(CLEAN_DIR / "fact_po_lines.csv"),
        "score": pd.read_csv(CLEAN_DIR / "supplier_scorecard.csv"),
        "verify5": pd.read_csv(CLEAN_DIR / "five_supplier_verification.csv"),
        "dq": pd.read_csv(CLEAN_DIR / "dq_summary.csv"),
    }


def build_complete_pdf(t: dict[str, pd.DataFrame]) -> Path:
    out_pdf = SUB_DIR / "10_Project_Report_Complete.pdf"
    st = rl_styles()
    doc = SimpleDocTemplate(str(out_pdf), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=42, bottomMargin=42)
    story: list = []

    fact = t["fact"]
    due = fact[fact["is_due_for_otif"] == 1]
    sc = t["score"]
    v5 = t["verify5"]
    dq = t["dq"]

    # Cover / Overview
    story.append(Paragraph("Project 26: Supplier Delivery Performance Dashboard", st["TitleHero"]))
    story.append(Paragraph("<b>Domain:</b> Operations, IT and Supply Chain &nbsp;|&nbsp; <b>Stack:</b> Python, Oracle SQL, Power BI", st["Body"]))
    story.append(Paragraph("<b>Analysis Window:</b> 2025-05-01 to 2026-10-31 (Cutoff: 2026-10-31)", st["Body"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. Problem Statement & Business KPIs", st["H1"]))
    story.append(Paragraph(
        "Procurement teams rely on supplier adherence to promised delivery dates and ordered quantities to avoid line stoppages "
        "and excess buffer inventory. Raw receipt logs contained mixed date formats, duplicate entries, dirty supplier labels, "
        "split multi-installment shipments, partial short-deliveries, and unclosed overdue POs. This project builds an end-to-end "
        "Python + Oracle SQL Star Schema + Power BI solution evaluating On-Time (OT%), In-Full (IF%), OTIF%, Fill Rate%, and "
        "a weighted Composite Supplier Scorecard.", st["Body"]
    ))

    kpi_rows = [
        ["KPI Metric", "Portfolio Result", "Mathematical Formula & Rule"],
        ["On-Time Rate (OT %)", f"{due['is_on_time'].mean()*100:.2f}%", "SUM(is_on_time) / Due PO Lines * 100 (Early deliveries count On-Time)"],
        ["In-Full Rate (IF %)", f"{due['is_in_full'].mean()*100:.2f}%", "SUM(is_in_full) / Due PO Lines * 100 (delivered_qty >= ordered_qty)"],
        ["OTIF Rate (%)", f"{due['is_otif'].mean()*100:.2f}%", "SUM(is_otif) / Due PO Lines * 100 (On-Time AND In-Full)"],
        ["Quantity Fill Rate (%)", f"{due['delivered_qty'].sum()/due['ordered_qty'].sum()*100:.2f}%", "SUM(delivered_qty) / SUM(ordered_qty) * 100 (capped at 100 in score)"],
        ["Total Due Spend", f"${due['order_value'].sum():,.2f}", "2,203 Due PO lines (2,145 Completed + 58 Overdue Missing)"],
        ["Order Value at Risk", f"${due[due['is_otif']==0]['order_value'].sum():,.2f}", "Non-OTIF due spend (31.12% of total due spend)"],
    ]
    story.append(make_rl_table(kpi_rows, [130, 95, 305]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Composite Score Formula: 0.50*OTIF% + 0.25*On-Time% + 0.15*In-Full% + 0.10*Capped Fill Rate% "
                           "(Tiers: Platinum >=90, Gold 80-89.9, Silver 65-79.9, At-Risk <65).", st["Body"]))

    story.append(Paragraph("2. Star-Schema / Entity-Relationship Architecture", st["H1"]))
    add_rl_image(story, IMG_DIR / "star_schema_diagram.png", 6.9)
    story.append(PageBreak())

    story.append(Paragraph("3. Data-Quality Audit & Key Test Cases", st["H1"]))
    dq_rows = [["Audit Metric", "Count", "Notes"]] + [[r["metric"], str(r["count"]), r["notes"]] for _, r in dq.iterrows()]
    story.append(make_rl_table(dq_rows, [215, 55, 260], "#00897B"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("4. Supplier Scorecard Ranking (All 20 Suppliers)", st["H1"]))
    sc_rows = [["Rank", "Code", "Supplier Name", "Due", "OT%", "IF%", "OTIF%", "Fill%", "Score", "Tier", "At-Risk $"]]
    for _, r in sc.iterrows():
        sc_rows.append([
            str(int(r["supplier_rank"])), r["supplier_code"], r["supplier_name"], str(int(r["due_po_lines"])),
            f"{r['on_time_pct']:.1f}", f"{r['in_full_pct']:.1f}", f"{r['otif_pct']:.1f}", f"{r['fill_rate_pct']:.1f}",
            f"{r['composite_score']:.2f}", r["performance_tier"], f"${r['at_risk_value']:,.0f}"
        ])
    story.append(make_rl_table(sc_rows, [28, 44, 128, 28, 35, 35, 38, 35, 42, 48, 69]))
    story.append(PageBreak())

    story.append(Paragraph("5. Five-Supplier Manual & SQL Parity Verification", st["H1"]))
    v5_rows = [["Code", "Supplier Name", "Due", "Early", "Partial", "Overdue", "OT Check", "OTIF Check", "Score"]]
    for _, r in v5.iterrows():
        v5_rows.append([
            r["supplier_code"], r["supplier_name"], str(int(r["due_po_lines"])), str(int(r["early_lines"])),
            str(int(r["partial_or_split_lines"])), str(int(r["overdue_missing_lines"])),
            r["ot_formula_check"], r["otif_formula_check"], f"{r['composite_score']:.2f}"
        ])
    story.append(make_rl_table(v5_rows, [42, 108, 26, 30, 34, 40, 105, 105, 40], "#00897B"))
    story.append(Spacer(1, 10))
    add_rl_image(story, IMG_DIR / "chart_01_supplier_scorecard.png", 6.6)
    add_rl_image(story, IMG_DIR / "chart_02_ot_vs_if_quadrant.png", 6.4)
    story.append(PageBreak())

    story.append(Paragraph("6. Monthly Trend, Timing & Warehouse Bottlenecks", st["H1"]))
    add_rl_image(story, IMG_DIR / "chart_03_monthly_otif_trend.png", 6.8)
    add_rl_image(story, IMG_DIR / "chart_04_timing_and_category.png", 6.8)
    story.append(PageBreak())

    story.append(Paragraph("7. Power BI Dashboard Showcase (3 Interactive Pages)", st["H1"]))
    add_rl_image(story, IMG_DIR / "dashboard_page1_overview.png", 6.8)
    add_rl_image(story, IMG_DIR / "dashboard_page2_scorecard.png", 6.8)
    story.append(PageBreak())
    add_rl_image(story, IMG_DIR / "dashboard_page3_exceptions.png", 6.8)

    story.append(Paragraph("8. Executive Insights & Recommendations", st["H1"]))
    insights = [
        "1. Bottom-4 At-Risk Suppliers (SUP-019, SUP-014, SUP-020, SUP-018) drive $1,850,495.65 (35.3%) of all non-OTIF spend.",
        "2. Vanguard Microelectronics (SUP-009) achieves 86.41% On-Time yet only 60.19% OTIF due to 46 short/partial shipments.",
        "3. Over half of late lines (219 / 420 = 52.1%) exceed 7 days late, plus 58 unclosed overdue missing receipts ($412,379.40).",
        "4. Early deliveries represent 262 completed lines ($1.94M), signaling a need for +-2 day dock scheduling tolerance.",
        "5. Industrial Fasteners (64.90% OTIF) and Dallas Logistics Center (66.67% OTIF, $1.46M risk) are primary category/site targets.",
    ]
    for ins in insights:
        story.append(Paragraph(ins, st["Body"]))

    doc.build(story)
    return out_pdf


def build_complete_docx(t: dict[str, pd.DataFrame]) -> Path:
    out_docx = SUB_DIR / "11_Project_Report_Complete.docx"
    document = docx.Document()

    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    h = document.add_heading("Project 26: Supplier Delivery Performance Dashboard", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = document.add_paragraph("Domain: Operations, IT & Supply Chain  |  Tech Stack: Python, Oracle SQL, Power BI")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fact = t["fact"]
    due = fact[fact["is_due_for_otif"] == 1]
    sc = t["score"]
    v5 = t["verify5"]
    dq = t["dq"]

    document.add_heading("1. Problem Statement & KPI Definitions", level=1)
    document.add_paragraph(
        "This project implements an end-to-end Supplier Delivery Performance analytics solution that cleans messy Purchase Order "
        "receipt feeds, loads a Kimball Star Schema in Oracle Database, scores suppliers via OTIF% and a documented Composite Score "
        "(0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*Capped Fill Rate%), and surfaces actionable procurement risks."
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

    document.add_heading("4. Supplier Scorecard Ranking", level=1)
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

    document.add_heading("6. Visual Analytics & Dashboard Preview", level=1)
    for img_name in [
        "chart_01_supplier_scorecard.png",
        "chart_02_ot_vs_if_quadrant.png",
        "chart_03_monthly_otif_trend.png",
        "dashboard_page1_overview.png",
        "dashboard_page2_scorecard.png",
        "dashboard_page3_exceptions.png",
    ]:
        document.add_picture(str(IMG_DIR / img_name), width=Inches(6.4))

    document.add_heading("7. Key Insights & Recommendations", level=1)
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
        Paragraph("Includes Star Schema DDL, SQL*Loader control file, Staging MERGE, Analytical Views, Queries, and Verification.", st["Body"]),
    ]
    for fname in [
        "01_ddl_tables.sql",
        "02_load_data.ctl",
        "02_load_staging_and_merge.sql",
        "03_views_scorecards.sql",
        "04_analytical_queries.sql",
        "05_verification_5_suppliers.sql",
    ]:
        s_sql.append(Paragraph(f"Script: sql/oracle/{fname}", st["H1"]))
        s_sql.append(Preformatted((SQL_DIR / fname).read_text(encoding="utf-8"), st["CodeBlock"]))
        s_sql.append(Spacer(1, 8))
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
    add_rl_image(s_dq, IMG_DIR / "chart_01_supplier_scorecard.png", 6.5)
    add_rl_image(s_dq, IMG_DIR / "chart_04_timing_and_category.png", 6.6)
    doc_dq.build(s_dq)
    outputs.append(p_dq)

    # 15: Power BI & DAX Guide PDF
    p_pbi = SUB_DIR / "15_Power_BI_Dashboard_and_DAX_Guide.pdf"
    doc_pbi = SimpleDocTemplate(str(p_pbi), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=38, bottomMargin=38)
    s_pbi = [
        Paragraph("Power BI Dashboard Showcase, DAX Measures & Build Guide", st["TitleHero"]),
        Paragraph("3-Page Dashboard Visuals, Complete DAX Measures, Power Query M Script, and Model Configuration.", st["Body"]),
    ]
    for pg in ["dashboard_page1_overview.png", "dashboard_page2_scorecard.png", "dashboard_page3_exceptions.png"]:
        add_rl_image(s_pbi, IMG_DIR / pg, 6.8)
    s_pbi.append(PageBreak())
    s_pbi.append(Paragraph("DAX Measures Library (powerbi/measures.dax)", st["H1"]))
    s_pbi.append(Preformatted((PBI_DIR / "measures.dax").read_text(encoding="utf-8"), st["CodeBlock"]))
    s_pbi.append(Paragraph("Power Query M Script (powerbi/power_query_transform.m)", st["H1"]))
    s_pbi.append(Preformatted((PBI_DIR / "power_query_transform.m").read_text(encoding="utf-8"), st["CodeBlock"]))
    doc_pbi.build(s_pbi)
    outputs.append(p_pbi)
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
        (make_title_slide(
            "Data-Quality Audit & Edge-Case Verification",
            [
                "2,653 raw receipt rows -> 45 duplicates removed, 34 invalid rows quarantined -> 2,306 PO lines",
                "2,169 mixed date formats & 512 messy supplier strings standardized cleanly",
                "262 Early deliveries (On-Time=1) | 58 Overdue Missing Receipts (SLA Fail=0)",
                "208 Split multi-installments rolled up + 324 Short-shipped lines flagged",
            ],
            "Slide 3 / 8"
        ), 6.0),
        (make_image_slide(
            "Power BI Page 1: Executive Delivery Overview",
            "Portfolio KPIs, 18-Month OTIF Trend, Delivery Timing Buckets & Warehouse Risk",
            IMG_DIR / "dashboard_page1_overview.png", "Slide 4 / 8"
        ), 7.0),
        (make_image_slide(
            "Power BI Page 2: Supplier Scorecard & Ranking",
            "Composite Score = 0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*Capped Fill Rate%",
            IMG_DIR / "dashboard_page2_scorecard.png", "Slide 5 / 8"
        ), 7.0),
        (make_image_slide(
            "Power BI Page 3: Exceptions & 5-Supplier Verification",
            "Warehouse x Category Bottlenecks, Split vs Short Impact & Manual/SQL Verification",
            IMG_DIR / "dashboard_page3_exceptions.png", "Slide 6 / 8"
        ), 7.0),
        (make_image_slide(
            "On-Time vs In-Full Quadrant Analysis",
            "Exposes SUP-009 Vanguard Microelectronics (86.4% On-Time vs 68.0% In-Full)",
            IMG_DIR / "chart_02_ot_vs_if_quadrant.png", "Slide 7 / 8"
        ), 6.0),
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
                # 0.4s smooth cross-fade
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
