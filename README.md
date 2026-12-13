# Automated Business Reporting System

Takes messy CSV / Excel files and produces a cleaned Excel report plus an HTML dashboard.

## Setup
    pip install -r requirements.txt

## Try it with sample data
    python make_sample_data.py
    python main.py data -o output

## Use your own files
    python main.py sales_jan.csv sales_feb.xlsx -o output            # stack files (same columns)
    python main.py data/                                              # every CSV/Excel in a folder
    python main.py orders.csv customers.xlsx --mode join --key customer_id   # merge on a key

## Pipeline
1. loader.py        read CSV (auto encoding/delimiter) and every Excel sheet
2. cleaner.py       snake_case columns, trim text, "N/A" -> blank, numbers/dates detected, case unified
3. quality.py       find duplicates, negatives, outliers, bad emails, future dates (reported, not altered)
4. merger.py        concat or join
5. cleaner.py       fill missing: numbers -> median, text -> "Unknown", dates left blank
6. analysis.py      stats, totals by category, monthly trend
7. excel_report.py  Summary (live formulas), Clean Data, Statistics, By Category, Monthly Trend,
                    Issues Found, Duplicates Removed, Cleaning Log
8. dashboard.py     self-contained dashboard.html (KPIs + charts)
