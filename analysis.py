"""Statistics used by both the Excel report and the dashboard."""
import re
import pandas as pd

ID_RE = re.compile(r"(^|_)id$")
VALUE_PREF = ("total", "amount", "revenue", "sales", "price")
CAT_PREF = ("category", "region", "product", "department", "status", "type", "city", "country")


def pick_value_col(df):
    nums = [c for c in df.select_dtypes("number").columns if not ID_RE.search(c)]
    for hint in VALUE_PREF:
        for c in nums:
            if hint in c:
                return c
    return nums[0] if nums else None


def pick_category_col(df):
    cats = [c for c in df.select_dtypes(exclude=["number", "datetime"]).columns
            if c != "source_file" and not ID_RE.search(c) and "email" not in c
            and 2 <= df[c].nunique() <= 30]
    for hint in CAT_PREF:
        for c in cats:
            if hint in c:
                return c
    return cats[0] if cats else None


def pick_date_col(df):
    dates = df.select_dtypes("datetime").columns
    return dates[0] if len(dates) else None


def analyze(df):
    val, cat, date = pick_value_col(df), pick_category_col(df), pick_date_col(df)
    out = {"value_col": val, "category_col": cat, "date_col": date}

    nums = [c for c in df.select_dtypes("number").columns if not ID_RE.search(c)]
    if nums:
        stats = df[nums].describe().T
        stats["sum"] = df[nums].sum()
        out["numeric_stats"] = stats.round(2).reset_index().rename(columns={"index": "column"})
    else:
        out["numeric_stats"] = pd.DataFrame()

    cat_tables = {}
    text_cols = [c for c in df.select_dtypes(exclude=["number", "datetime"]).columns
                 if c != "source_file" and not ID_RE.search(c) and "email" not in c
                 and df[c].nunique() <= 50]
    for c in text_cols[:6]:
        vc = df[c].value_counts().head(10).rename_axis(c).reset_index(name="count")
        vc["share_%"] = (vc["count"] / len(df) * 100).round(1)
        cat_tables[c] = vc
    out["category_tables"] = cat_tables

    out["by_category"] = pd.DataFrame()
    if val and cat:
        g = df.groupby(cat)[val].agg(["count", "sum", "mean"]).round(2)
        out["by_category"] = g.sort_values("sum", ascending=False).reset_index()

    out["trend"] = pd.DataFrame()
    if val and date and df[date].notna().any():
        t = df.dropna(subset=[date]).groupby(df[date].dt.to_period("M"))[val].agg(["count", "sum"])
        t.index = t.index.astype(str)
        out["trend"] = t.round(2).rename_axis("month").reset_index()
    return out
