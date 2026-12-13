"""Create messy sample files so you can try the system: python make_sample_data.py"""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
Path("data").mkdir(exist_ok=True)
regions = ["North", "South", "East", "West"]
products = ["Laptop", "Phone", "Tablet", "Monitor", "Printer"]
prices = {"Laptop": 850, "Phone": 520, "Tablet": 330, "Monitor": 210, "Printer": 140}


def make(start, n, first_id):
    p = rng.choice(products, n)
    qty = rng.integers(1, 9, n)
    price = np.array([prices[x] for x in p], dtype=float)
    df = pd.DataFrame({
        "Order ID": range(first_id, first_id + n),
        "Order Date": pd.to_datetime(start) + pd.to_timedelta(rng.integers(0, 28, n), "D"),
        "Customer Email": [f"user{i}@example.com" for i in rng.integers(1, 40, n)],
        "Region": rng.choice(regions, n),
        "Product": p, "Quantity": qty, "Unit Price": price, "Total": qty * price})
    return df


jan = make("2026-01-01", 120, 1000)
feb = make("2026-02-01", 120, 2000)

# make them messy
jan = jan.astype({"Total": object, "Unit Price": object})
feb = feb.astype({"Total": object})
jan["Order Date"] = jan["Order Date"].dt.strftime("%Y-%m-%d")
jan.loc[3, "Region"] = "north"; jan.loc[4, "Region"] = "NORTH "
jan.loc[7, "Customer Email"] = "not-an-email"
jan.loc[10, "Quantity"] = -3
jan.loc[15, "Total"] = "N/A"
jan.loc[20, "Region"] = None
jan.loc[25, "Unit Price"] = "$1,200.50"
jan = pd.concat([jan, jan.iloc[[5, 6]]], ignore_index=True)          # exact duplicates
jan.loc[40, "Total"] = 9999999                                       # outlier
jan.to_csv("data/sales_jan.csv", index=False)

feb["Order Date"] = pd.to_datetime(feb["Order Date"]).dt.strftime("%d/%m/%Y")
feb.loc[2, "Product"] = None
feb.loc[9, "Total"] = np.nan
feb.loc[12, "Order Date"] = "2099-01-01"
feb = pd.concat([feb, jan.iloc[[0]].assign(**{"Order Date": "05/02/2026"}), feb.iloc[[30]]], ignore_index=True)
feb.to_excel("data/sales_feb.xlsx", index=False)
print("Created data/sales_jan.csv and data/sales_feb.xlsx")
