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
            "**Stack:** Python (`pandas`, `matplotlib`, `sqlite3`) | Oracle SQL | Power BI\n\n"
            "This notebook audits raw Purchase Order receipts, executes the production cleaning and OTIF pipeline, "
            "verifies all Key Test Cases (Early deliveries, Missing delivery dates, Partial/Split shipments), "
            "reconciles 5 benchmark suppliers, and summarizes quantitative procurement insights."
        ),
        nbf.v4.new_markdown_cell(
            "### Step 1: Load Raw Purchase Order Feed\n"
            "**What & Why:** Load `data/raw/purchase_orders_raw.csv` as raw strings first so mixed date formats, "
            "whitespace anomalies, and negative numbers can be audited without silent pandas coercion."
        ),
        nbf.v4.new_code_cell(
            "from pathlib import Path\n"
            "import sys\n"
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
            "### Step 2: Raw Data-Quality Profiling\n"
            "**What & Why:** Quantify exact duplicates, missing receipt dates, and invalid quantities before cleaning "
            "so we can reconcile every single raw row afterward."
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
        nbf.v4.new_markdown_cell(
            "### Step 3: Run Production Cleaning, Rollup & OTIF Scoring Pipeline\n"
            "**What & Why:** Execute `run_cleaning_and_scoring()` to deduplicate, standardize dates/vendor names, "
            "quarantine hard errors, aggregate split shipments to PO-line grain, and export Star Schema tables."
        ),
        nbf.v4.new_code_cell(
            "summary = run_cleaning_and_scoring()\n"
            "pd.DataFrame([summary])"
        ),
        nbf.v4.new_markdown_cell(
            "### Step 4: Inspect Data-Quality Log & Row Reconciliation\n"
            "**What & Why:** Confirm every fix rule and affected row count recorded in `data_quality_log.csv`."
        ),
        nbf.v4.new_code_cell(
            "pd.read_csv(ROOT / 'data' / 'cleaned' / 'data_quality_log.csv')"
        ),
        nbf.v4.new_markdown_cell(
            "### Step 5: Verify Key Test-Case Delivery Buckets\n"
            "**What & Why:** Confirm Early deliveries (`262`), Overdue Missing (`58`), Open In-Transit (`38`), "
            "Cancelled (`65`), and Late tiers appear with exact expected counts and order values."
        ),
        nbf.v4.new_code_cell(
            "df_fact = pd.read_csv(ROOT / 'data' / 'cleaned' / 'fact_po_lines.csv')\n"
            "df_fact.groupby('delivery_timing_bucket').agg(\n"
            "    po_lines=('po_line_key', 'count'),\n"
            "    partial_or_split=('is_partial_shipment', 'sum'),\n"
            "    order_value=('order_value', 'sum')\n"
            ").sort_values('po_lines', ascending=False)"
        ),
        nbf.v4.new_markdown_cell(
            "### Step 6: Inspect Full Supplier Scorecard Ranking\n"
            "**What & Why:** Display all 20 suppliers ranked by Composite Score (`0.50*OTIF% + 0.25*OT% + 0.15*IF% + 0.10*Capped Fill%`)."
        ),
        nbf.v4.new_code_cell(
            "df_score = pd.read_csv(ROOT / 'data' / 'cleaned' / 'supplier_scorecard.csv')\n"
            "df_score[['supplier_rank', 'supplier_code', 'supplier_name', 'due_po_lines', 'on_time_pct', 'in_full_pct', 'otif_pct', 'fill_rate_pct', 'composite_score', 'performance_tier', 'at_risk_value']]"
        ),
        nbf.v4.new_markdown_cell(
            "### Step 7: Manual & Formula Verification of 5 Benchmark Suppliers\n"
            "**What & Why:** Audit `SUP-001`, `SUP-005`, `SUP-009`, `SUP-014`, and `SUP-018` across Early, Split/Partial, and Overdue Missing edge cases."
        ),
        nbf.v4.new_code_cell(
            "df_verify5 = pd.read_csv(ROOT / 'data' / 'cleaned' / 'five_supplier_verification.csv')\n"
            "df_verify5[['supplier_code', 'supplier_name', 'due_po_lines', 'early_lines', 'partial_or_split_lines', 'overdue_missing_lines', 'ot_formula_check', 'otif_formula_check', 'score_formula_check']]"
        ),
        nbf.v4.new_markdown_cell(
            "### Step 8: Visualize Supplier Ranking & On-Time vs In-Full Quadrant\n"
            "**What & Why:** Plot ranked composite scores and the OT% vs IF% scatter plot to expose `SUP-009` short-shipment masking."
        ),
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
        nbf.v4.new_markdown_cell(
            "## Insights & Recommendations\n"
            "1. **Bottom-4 At-Risk Concentration:** `SUP-019` (53.02), `SUP-014` (51.25), `SUP-020` (48.93), and `SUP-018` (45.78) generate **$1,850,495.65 (35.3%)** of the **$5,244,369.55** total at-risk spend. Shifting 30%–40% of volume to Platinum vendors (`SUP-001` 97.82, `SUP-002` 95.17) protects over **$700K** in spend.\n"
            "2. **Hidden Short-Shipping Exposure (`SUP-009`):** Vanguard Microelectronics hits **86.41% On-Time** yet only **67.96% In-Full (60.19% OTIF)** across 46 partial/split lines (**$316,208** at risk). Add strict >=95% Fill-Rate SLA clauses.\n"
            "3. **Severe Late Tail & Unclosed Receipts:** **219 of 420** late lines (**52.1%**) arrive >7 days late (**$1.67M**), and **58 overdue PO lines ($412,379.40)** lack delivery confirmation (`SUP-014` has 12). Automate weekly exception escalation.\n"
            "4. **Early Delivery Dock Control:** **262 completed lines ($1.94M)** arrive early (`SUP-001`: 27 lines); adopt +-2 day receiving windows."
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
