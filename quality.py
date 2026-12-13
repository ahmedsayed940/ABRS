"""Detect duplicates and suspicious / invalid values (reported, not silently changed)."""
import re
import pandas as pd

VALUE_HINT = re.compile(r"(qty|quantity|price|amount|total|revenue|sales|cost|units|age|salary)", re.I)
EMAIL_RE = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"


def find_duplicates(df, key=None, ignore=("source_file",)):
    """Boolean mask of rows that repeat an earlier row (all columns, or just `key`)."""
    subset = key if key else [c for c in df.columns if c not in ignore]
    if not subset:
        return pd.Series(False, index=df.index)
    return df.duplicated(subset=subset, keep="first")


def find_errors(df, source):
    """Return a DataFrame of issues: source, row (spreadsheet row number), column, issue, value."""
    issues = []

    def add(idx, col, issue, value):
        issues.append({"source": source, "row": int(idx) + 2, "column": col,
                       "issue": issue, "value": value})

    now = pd.Timestamp.now()
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_bool_dtype(s):
            continue
        if pd.api.types.is_numeric_dtype(s):
            if VALUE_HINT.search(col):
                for idx in s[s < 0].index:
                    add(idx, col, "Negative value", s[idx])
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            if iqr > 0 and not re.search(r"(^|_)id$", col):
                out = s[(s < q1 - 3 * iqr) | (s > q3 + 3 * iqr)]
                for idx in out.index:
                    add(idx, col, "Extreme outlier (3x IQR)", s[idx])
        elif pd.api.types.is_datetime64_any_dtype(s):
            for idx in s[s > now].index:
                add(idx, col, "Date in the future", s[idx].date())
        elif "email" in col:
            vals = s.dropna().astype(str)
            for idx in vals[~vals.str.match(EMAIL_RE)].index:
                add(idx, col, "Invalid email", vals[idx])
    return pd.DataFrame(issues, columns=["source", "row", "column", "issue", "value"])
