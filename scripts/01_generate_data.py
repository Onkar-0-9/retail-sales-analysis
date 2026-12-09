"""Generate a realistic, intentionally messy retail sales dataset (synthetic).

Run:  python scripts/01_generate_data.py
Output: data/raw_sales.csv
"""
import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)
OUT = Path(__file__).resolve().parent.parent / "data"
OUT.mkdir(exist_ok=True)

N_ROWS = 6000
regions = {"North": ["Delhi", "Chandigarh", "Jaipur"],
           "South": ["Bengaluru", "Chennai", "Hyderabad"],
           "East": ["Kolkata", "Bhubaneswar", "Patna"],
           "West": ["Mumbai", "Pune", "Ahmedabad"]}
city_region = {c: r for r, cs in regions.items() for c in cs}
cities = list(city_region)

catalog = {
    "Electronics": [("Wireless Mouse", 799), ("Bluetooth Speaker", 2499), ("Power Bank", 1499),
                    ("Smart Watch", 4999), ("Headphones", 1999), ("Webcam", 2299)],
    "Furniture":   [("Office Chair", 6499), ("Study Desk", 5499), ("Bookshelf", 3999), ("Floor Lamp", 1799)],
    "Stationery":  [("Notebook Pack", 249), ("Gel Pens Box", 199), ("Desk Organizer", 599), ("Planner", 349)],
    "Apparel":     [("Running Shoes", 2999), ("Backpack", 1299), ("Cotton T-Shirt", 499), ("Hoodie", 1499)],
}
products = [(cat, name, price) for cat, items in catalog.items() for name, price in items]
segments = ["Consumer", "Corporate", "Small Business"]
payments = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery", "Net Banking"]

customer_ids = [f"C{1000 + i}" for i in range(450)]
customer_seg = {c: rng.choice(segments, p=[0.55, 0.25, 0.20]) for c in customer_ids}
customer_city = {c: rng.choice(cities) for c in customer_ids}

dates = pd.date_range("2024-01-01", "2025-12-31")
# seasonality weights: festive Oct-Nov boost, small Jan dip
w = np.array([1.0 + (0.6 if d.month in (10, 11) else 0) + (0.2 if d.month == 12 else 0)
              - (0.2 if d.month == 1 else 0) + 0.15 * (d.year == 2025) for d in dates])
w /= w.sum()

rows = []
for i in range(N_ROWS):
    cat, name, price = products[rng.integers(len(products))]
    cust = customer_ids[rng.integers(len(customer_ids))]
    city = customer_city[cust]
    qty = int(rng.choice([1, 2, 3, 4, 5], p=[0.5, 0.25, 0.12, 0.08, 0.05]))
    disc = float(rng.choice([0, 0.05, 0.10, 0.15, 0.20], p=[0.5, 0.2, 0.15, 0.1, 0.05]))
    rows.append({
        "order_id": f"ORD{100000 + i}",
        "order_date": pd.Timestamp(rng.choice(dates, p=w)).strftime("%Y-%m-%d"),
        "customer_id": cust,
        "segment": customer_seg[cust],
        "city": city,
        "region": city_region[city],
        "category": cat,
        "product": name,
        "unit_price": price,
        "quantity": qty,
        "discount": disc,
        "payment_method": rng.choice(payments, p=[0.38, 0.22, 0.15, 0.10, 0.15]),
    })
df = pd.DataFrame(rows)
df["order_date"] = (pd.to_datetime(df["order_date"]) ).dt.strftime("%Y-%m-%d")

# ---- inject data-quality problems (so the cleaning step is real) ----
n = len(df)
dup = df.sample(80, random_state=1)
df = pd.concat([df, dup], ignore_index=True)                       # 80 exact duplicates
idx = rng.choice(n, 60, replace=False); df.loc[idx, "region"] = np.nan          # missing region
idx = rng.choice(n, 45, replace=False); df.loc[idx, "payment_method"] = np.nan   # missing payment
idx = rng.choice(n, 70, replace=False); df.loc[idx, "category"] = df.loc[idx, "category"].str.upper()   # casing
idx = rng.choice(n, 50, replace=False); df.loc[idx, "city"] = df.loc[idx, "city"].str.lower() + " "      # case + whitespace
idx = rng.choice(n, 25, replace=False); df.loc[idx, "quantity"] = -df.loc[idx, "quantity"]               # invalid qty
idx = rng.choice(n, 30, replace=False); df.loc[idx, "order_date"] = pd.to_datetime(
    df.loc[idx, "order_date"]).dt.strftime("%d/%m/%Y")                                                   # mixed date format
df = df.sample(frac=1, random_state=7).reset_index(drop=True)
df.to_csv(OUT / "raw_sales.csv", index=False)
print(f"Wrote {len(df)} raw rows -> {OUT/'raw_sales.csv'}")
