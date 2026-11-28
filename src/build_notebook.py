"""Programmatically generate and execute the EDA, Cleaning & Verification Jupyter notebook."""

from __future__ import annotations

from pathlib import Path
import nbformat as nbf

ROOT_DIR = Path(__file__).resolve().parents[1]
NB_PATH = ROOT_DIR / "notebooks" / "01_eda_cleaning_and_verification.ipynb"


def create_notebook() -> None:
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    nb = nbf.v4.new_notebook()

    cells = [
        nbf.v4.new_markdown_cell(
            "# Project 26: Supplier Delivery Performance — EDA, Cleaning & Verification\n"
            "**Stack:** Python (`pandas`, `matplotlib`, `sqlite3` SQL-parity) | Oracle SQL | Power BI\n\n"
            "This notebook audits the raw Purchase Order receipt feed (`data/raw/purchase_orders_raw.csv`), "
            "executes the production cleaning & OTIF scoring pipeline (`src/clean_and_score.py`), "
            "verifies all Key Test Cases (Early deliveries, Missing delivery dates, Partial/Split shipments), "
            "and reconciles the 5 benchmark suppliers manually and via SQL parity."
        ),
        nbf.v4.new_code_cell(
            "from pathlib import Path\n"
            "import sys\n"
            "import sqlite3\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n\n"
            "ROOT = Path('..').resolve()\n"
            "sys.path.insert(0, str(ROOT / 'src'))\n"
            "from clean_and_score import run_cleaning_and_scoring\n\n"
            "plt.rcParams['figure.dpi'] = 120\n"
            "df_raw = pd.read_csv(ROOT / 'data' / 'raw' / 'purchase_orders_raw.csv', dtype=str)\n"
            "print('Raw dataset shape:', df_raw.shape)\n"
            "df_raw.head(5)"
        ),
        nbf.v4.new_markdown_cell(
            "## 1. Raw Data Quality Audit\n"
            "Check exact duplicates, missing delivery dates, dirty supplier names, mixed date formats, and negative quantities."
        ),
        nbf.v4.new_code_cell(
            "exact_dups = df_raw.duplicated().sum()\n"
            "missing_actual = df_raw['actual_delivery_date_raw'].isna().sum()\n"
            "neg_or_zero_ord = (pd.to_numeric(df_raw['ordered_qty'], errors='coerce') <= 0).sum()\n"
            "neg_rec = (pd.to_numeric(df_raw['received_qty'], errors='coerce') < 0).sum()\n"
            "print(f'Exact duplicates: {exact_dups}')\n"
            "print(f'Missing actual_delivery_date_raw: {missing_actual}')\n"
            "print(f'ordered_qty <= 0: {neg_or_zero_ord} | received_qty < 0: {neg_rec}')\n"
            "df_raw['po_status_raw'].value_counts(dropna=False)"
        ),
        nbf.v4.new_markdown_cell("## 2. Execute Production Cleaning, Rollup & OTIF Scoring Pipeline"),
        nbf.v4.new_code_cell(
            "summary = run_cleaning_and_scoring()\n"
            "pd.DataFrame([summary])"
        ),
        nbf.v4.new_markdown_cell("## 3. Data-Quality Reconciliation & Key Test Cases"),
        nbf.v4.new_code_cell(
            "dq_summary = pd.read_csv(ROOT / 'data' / 'cleaned' / 'dq_summary.csv')\n"
            "dq_summary"
        ),
        nbf.v4.new_code_cell(
            "df_fact = pd.read_csv(ROOT / 'data' / 'cleaned' / 'fact_po_lines.csv')\n"
            "bucket_summary = df_fact.groupby('delivery_timing_bucket').agg(\n"
            "    po_lines=('po_line_key', 'count'),\n"
            "    order_value=('order_value', 'sum')\n"
            ").sort_values('po_lines', ascending=False)\n"
            "bucket_summary"
        ),
        nbf.v4.new_markdown_cell("## 4. Supplier Scorecard Ranking & 5-Supplier Verification"),
        nbf.v4.new_code_cell(
            "df_score = pd.read_csv(ROOT / 'data' / 'cleaned' / 'supplier_scorecard.csv')\n"
            "df_score[['supplier_rank', 'supplier_code', 'supplier_name', 'due_po_lines', 'on_time_pct', 'in_full_pct', 'otif_pct', 'fill_rate_pct', 'composite_score', 'performance_tier', 'at_risk_value']]"
        ),
        nbf.v4.new_code_cell(
            "df_verify5 = pd.read_csv(ROOT / 'data' / 'cleaned' / 'five_supplier_verification.csv')\n"
            "df_verify5[['supplier_code', 'supplier_name', 'due_po_lines', 'early_lines', 'partial_or_split_lines', 'overdue_missing_lines', 'ot_formula_check', 'otif_formula_check', 'score_formula_check']]"
        ),
        nbf.v4.new_markdown_cell("## 5. Exploratory Visuals (Supplier Ranking & On-Time vs In-Full Quadrant)"),
        nbf.v4.new_code_cell(
            "fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))\n"
            "tier_colors = {'Platinum': '#059669', 'Gold': '#0284C7', 'Silver': '#D97706', 'At-Risk': '#DC2626'}\n"
            "df_plot = df_score.sort_values('composite_score', ascending=True)\n"
            "axes[0].barh(df_plot['supplier_name'], df_plot['composite_score'], color=df_plot['performance_tier'].map(tier_colors))\n"
            "axes[0].axvline(80, color='#334155', linestyle='--', linewidth=1, label='Gold Threshold (80)')\n"
            "axes[0].set_title('Supplier Composite Performance Score (0-100)', fontweight='bold')\n"
            "axes[0].set_xlabel('Composite Score')\n"
            "axes[0].legend()\n\n"
            "for tier, col in tier_colors.items():\n"
            "    sub = df_score[df_score['performance_tier'] == tier]\n"
            "    axes[1].scatter(sub['on_time_pct'], sub['in_full_pct'], s=sub['total_order_value']/4500, c=col, alpha=0.82, label=tier, edgecolors='#0F172A')\n"
            "vanguard = df_score[df_score['supplier_code'] == 'SUP-009'].iloc[0]\n"
            "axes[1].annotate('Vanguard (High OT, Low IF)', xy=(vanguard['on_time_pct'], vanguard['in_full_pct']), xytext=(vanguard['on_time_pct']-24, vanguard['in_full_pct']-8), arrowprops=dict(arrowstyle='->', color='#0F172A'), fontsize=8.5, fontweight='bold')\n"
            "axes[1].set_title('On-Time % vs In-Full % (Bubble = Order Value)', fontweight='bold')\n"
            "axes[1].set_xlabel('On-Time %')\n"
            "axes[1].set_ylabel('In-Full %')\n"
            "axes[1].grid(alpha=0.25)\n"
            "axes[1].legend(title='Tier')\n"
            "plt.tight_layout()\n"
            "plt.show()"
        ),
    ]
    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.15"},
    }
    with open(NB_PATH, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print(f"Wrote notebook: {NB_PATH}")


if __name__ == "__main__":
    create_notebook()
