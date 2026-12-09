"""Clean raw_sales.csv with pandas and load it into a SQLite star-style schema.

Run:  python scripts/02_clean_and_load.py
Outputs: data/clean_sales.csv, retail.db, outputs/cleaning_report.txt
"""
import sqlite3
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
raw = pd.read_csv(ROOT / "data" / "raw_sales.csv")
log = [f"Raw rows: {len(raw)}"]

df = raw.copy()

# 1. Standardise text columns (trim whitespace, consistent Title Case)
for col in ["city", "category", "product", "segment", "payment_method", "region"]:
    df[col] = df[col].astype("string").str.strip().str.title()
log.append("Standardised text columns (trim + Title Case)")

# 2. Mixed date formats -> ISO. Dates written dd/mm/yyyy contain '/'.
slash = df["order_date"].astype(str).str.contains("/")
df.loc[slash, "order_date"] = pd.to_datetime(df.loc[slash, "order_date"], format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
df["order_date"] = pd.to_datetime(df["order_date"], format="%Y-%m-%d")
log.append(f"Converted {int(slash.sum())} dd/mm/yyyy dates to ISO format")

# 3b. Duplicate orders. Dedupe AFTER standardising, otherwise 'Electronics' vs 'ELECTRONICS' copies look different.
before = len(df); df = df.drop_duplicates(subset="order_id", keep="first")
log.append(f"Removed duplicate order_id rows: {before - len(df)}")

# 4. Missing region: recover from city (city -> region is a fixed mapping)
city_to_region = df.dropna(subset=["region"]).drop_duplicates("city").set_index("city")["region"]
missing_region = df["region"].isna().sum()
df["region"] = df["region"].fillna(df["city"].map(city_to_region))
log.append(f"Missing region: {missing_region} -> recovered {missing_region - df['region'].isna().sum()} from city")

# 5. Missing payment method: not recoverable -> label explicitly rather than guess
missing_pay = df["payment_method"].isna().sum()
df["payment_method"] = df["payment_method"].fillna("Unknown")
log.append(f"Missing payment_method labelled 'Unknown': {missing_pay}")

# 6. Negative quantities: treat sign as data-entry error (orders cannot have negative qty)
neg = (df["quantity"] < 0).sum()
df["quantity"] = df["quantity"].abs()
log.append(f"Fixed negative quantities (sign error): {neg}")

# 7. Derived columns
df["gross_sales"] = df["unit_price"] * df["quantity"]
df["discount_amount"] = (df["gross_sales"] * df["discount"]).round(2)
df["net_sales"] = (df["gross_sales"] - df["discount_amount"]).round(2)
df["year"] = df["order_date"].dt.year
df["month"] = df["order_date"].dt.month
df["year_month"] = df["order_date"].dt.strftime("%Y-%m")
df = df.sort_values("order_date").reset_index(drop=True)

assert df["order_id"].is_unique, "order_id should be unique after cleaning"
assert df.isna().sum().sum() == 0, "no nulls should remain"
log.append(f"Clean rows: {len(df)}  |  Nulls remaining: {int(df.isna().sum().sum())}")

df.to_csv(ROOT / "data" / "clean_sales.csv", index=False)

# ---- load into SQLite (one fact table + dimension-style lookups) ----
db = ROOT / "retail.db"
if db.exists():
    db.unlink()
con = sqlite3.connect(db)
out = df.copy(); out["order_date"] = out["order_date"].dt.strftime("%Y-%m-%d")
out.to_sql("sales", con, index=False)
con.execute("CREATE INDEX idx_sales_date ON sales(order_date)")
con.execute("CREATE INDEX idx_sales_customer ON sales(customer_id)")
con.commit(); con.close()
log.append(f"Loaded table 'sales' into {db.name}")

(ROOT / "outputs").mkdir(exist_ok=True)
(ROOT / "outputs" / "cleaning_report.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
