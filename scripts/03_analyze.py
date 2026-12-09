"""Run every query in sql/analysis_queries.sql, export results to CSV + a formatted Excel
workbook, and draw the key charts.

Run:  python scripts/03_analyze.py
Outputs: outputs/*.csv, outputs/retail_sales_summary.xlsx, outputs/*.png
"""
import re
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
INK, MUTED, GRID, BLUE = "#1f2937", "#6b7280", "#e5e7eb", "#2563eb"

# ---------- 1. run the SQL file block by block ----------
sql_text = (ROOT / "sql" / "analysis_queries.sql").read_text()
blocks = re.split(r"^-- name:\s*(\w+)\s*$", sql_text, flags=re.M)[1:]
queries = dict(zip(blocks[0::2], blocks[1::2]))
con = sqlite3.connect(ROOT / "retail.db")
results = {name: pd.read_sql_query(q, con) for name, q in queries.items()}
con.close()
for name, df in results.items():
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:24s} {len(df):4d} rows")

# ---------- 2. formatted Excel workbook ----------
xlsx = OUT / "retail_sales_summary.xlsx"
with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
    for name, df in results.items():
        sheet = name[:31]
        df.to_excel(xw, sheet_name=sheet, index=False)
        ws = xw.sheets[sheet]
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F2937")
            c.alignment = Alignment(horizontal="center")
        for i, col in enumerate(df.columns, 1):
            width = max(len(str(col)), *(len(str(v)) for v in df[col].head(200))) + 3
            ws.column_dimensions[get_column_letter(i)].width = min(width, 30)
        ws.freeze_panes = "A2"
print("Wrote", xlsx.name)

# ---------- 3. charts ----------
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})

def style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    ax.tick_params(length=0)

m = results["monthly_sales_trend"]
fig, ax = plt.subplots(figsize=(9, 4), dpi=150)
ax.plot(m["year_month"], m["net_sales"] / 1e5, color=BLUE, linewidth=2, marker="o", markersize=4)
ax.set_title("Monthly net sales, Jan 2024 - Dec 2025", loc="left", fontsize=12, color=INK)
ax.set_ylabel("Net sales (INR lakh)"); style(ax)
ax.set_xticks(range(0, len(m), 3)); ax.set_xticklabels(m["year_month"][::3], rotation=0, fontsize=8)
peak = m.loc[m["net_sales"].idxmax()]
ax.annotate(f"Peak: {peak['year_month']}", (peak.name, peak["net_sales"] / 1e5),
            textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color=INK)
fig.tight_layout(); fig.savefig(OUT / "monthly_sales_trend.png"); plt.close(fig)

t = results["top_products"].iloc[::-1]
fig, ax = plt.subplots(figsize=(9, 4), dpi=150)
ax.barh(t["product"], t["net_sales"] / 1e5, color=BLUE, height=0.6)
ax.set_title("Top 10 products by net sales", loc="left", fontsize=12, color=INK)
ax.set_xlabel("Net sales (INR lakh)"); style(ax); ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID)
fig.tight_layout(); fig.savefig(OUT / "top_products.png"); plt.close(fig)

r = results["region_performance"]
fig, ax = plt.subplots(figsize=(9, 4), dpi=150)
ax.bar(r["region"], r["net_sales"] / 1e5, color=BLUE, width=0.5)
for i, v in enumerate(r["net_sales"] / 1e5):
    ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9, color=INK)
ax.set_title("Net sales by region", loc="left", fontsize=12, color=INK)
ax.set_ylabel("Net sales (INR lakh)"); style(ax)
fig.tight_layout(); fig.savefig(OUT / "region_sales.png"); plt.close(fig)
print("Charts saved")
