"""Cleaning: standardise columns, convert types, fix case, handle missing values."""
import re
import warnings
import numpy as np
import pandas as pd

NULL_TOKENS = {"", "na", "n/a", "#n/a", "nan", "null", "none", "nil", "-", "--", "?"}
DATE_HINTS = ("date", "time", "day", "month", "created", "updated")
CURRENCY_RE = re.compile(r"[,$€£\s]|aed|sar|usd", re.I)


def note(log, source, step, detail):
    log.append({"source": source, "step": step, "detail": detail})


def snake_case(name):
    name = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip()).strip("_").lower()
    return name or "column"


def _unique(names):
    seen, out = {}, []
    for n in names:
        if n in seen:
            seen[n] += 1
            out.append(f"{n}_{seen[n]}")
        else:
            seen[n] = 0
            out.append(n)
    return out


def _is_text(s):
    return s.dtype == object or pd.api.types.is_string_dtype(s)


def _clean_cell(v):
    if isinstance(v, str):
        v = re.sub(r"\s+", " ", v.strip())
        return np.nan if v.lower() in NULL_TOKENS else v
    return v


def standardize(df, source, log):
    """Tidy column names, trim text, turn 'N/A'-style tokens into real blanks, drop empty rows/cols."""
    df = df.copy()
    df.columns = _unique([snake_case(c) for c in df.columns])
    for col in df.columns:
        if _is_text(df[col]):
            df[col] = df[col].map(_clean_cell)
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        note(log, source, "Dropped empty columns", ", ".join(empty_cols))
    before = len(df)
    df = df.dropna(how="all")  # index is kept so row numbers still match the source file
    if len(df) < before:
        note(log, source, "Dropped empty rows", f"{before - len(df)} rows")
    return df


def _parse(s, dayfirst):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=dayfirst)
        except (ValueError, TypeError):
            return pd.to_datetime(s, errors="coerce", dayfirst=dayfirst)


ISO_RE = r"^\d{4}-\d{1,2}-\d{1,2}"


def _parse_iso(s):
    try:
        return pd.to_datetime(s, errors="coerce", format="ISO8601")
    except (ValueError, TypeError):
        return pd.to_datetime(s, errors="coerce")


def _to_datetime(s):
    """
    Parse dates. ISO (2026-01-31) is parsed as is. Other text dates are read day-first (31/12/2026)
    unless month-first parses clearly more values. Returns (dates, description).
    """
    iso = s.astype(str).str.match(ISO_RE) & s.notna()
    dt_iso = _parse_iso(s.where(iso))
    rest = s.where(~iso)
    if rest.notna().sum() == 0:
        return dt_iso, "ISO (YYYY-MM-DD)"
    day, month = _parse(rest, True), _parse(rest, False)
    if month.notna().sum() > day.notna().sum():
        return dt_iso.fillna(month), "month-first (MM/DD)"
    return dt_iso.fillna(day), "day-first (DD/MM)"


def _unify_case(s):
    """'north', 'North', 'NORTH' -> the most common spelling."""
    s2 = s.dropna()
    if s2.empty or s2.nunique() > 50 or not s2.map(lambda v: isinstance(v, str)).all():
        return s
    canon = s2.groupby(s2.str.lower()).agg(lambda x: x.value_counts().index[0])
    if len(canon) == s2.nunique():
        return s
    return s.map(lambda v: canon[v.lower()] if isinstance(v, str) else v)


def convert_types(df, source, log):
    """Convert text columns to numbers / dates when most values fit; unify text case."""
    df = df.copy()
    for col in df.columns:
        s = df[col]
        if not _is_text(s):
            continue
        non_null = int(s.notna().sum())
        if non_null == 0:
            continue

        # numbers (handles "1,200", "$45.50", "AED 300")
        cleaned = s.astype(str).str.replace(CURRENCY_RE, "", regex=True).where(s.notna())
        num = pd.to_numeric(cleaned, errors="coerce")
        ok = int(num.notna().sum())
        if ok / non_null >= 0.9:
            df[col] = num
            if ok < non_null:
                note(log, source, "Invalid numbers removed",
                     f"{col}: {non_null - ok} non-numeric value(s) set to blank")
            continue

        # dates
        dt, how = _to_datetime(s)
        ok = int(dt.notna().sum())
        looks_like_date = any(h in col for h in DATE_HINTS)
        if ok / non_null >= 0.9 or (looks_like_date and ok / non_null >= 0.5):
            df[col] = dt
            note(log, source, "Dates parsed",
                 f"{col}: {how}")
            if ok < non_null:
                note(log, source, "Invalid dates removed",
                     f"{col}: {non_null - ok} unreadable date(s) set to blank")
            continue

        # text
        if "email" in col:
            df[col] = s.map(lambda v: v.lower() if isinstance(v, str) else v)
        else:
            df[col] = _unify_case(s)
    return df


def fill_missing(df, log, source="merged data", max_missing=0.6):
    """Numeric -> median, text -> 'Unknown', dates are left blank. Very sparse columns are dropped."""
    df = df.copy()
    sparse = [c for c in df.columns if df[c].isna().mean() > max_missing]
    if sparse:
        df = df.drop(columns=sparse)
        note(log, source, "Dropped sparse columns", f">{max_missing:.0%} missing: {', '.join(sparse)}")

    filled_total = 0
    for col in df.columns:
        n = int(df[col].isna().sum())
        if n == 0:
            continue
        s = df[col]
        if pd.api.types.is_numeric_dtype(s):
            val = s.median()
            df[col] = s.fillna(val)
            note(log, source, "Filled missing", f"{col}: {n} -> median ({val:g})")
        elif pd.api.types.is_datetime64_any_dtype(s):
            note(log, source, "Left missing", f"{col}: {n} blank date(s) (dates are never guessed)")
            continue
        else:
            df[col] = s.fillna("Unknown")
            note(log, source, "Filled missing", f"{col}: {n} -> 'Unknown'")
        filled_total += n
    return df, filled_total
