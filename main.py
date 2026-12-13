"""
Automated Business Reporting System

Examples:
  python main.py data/                                   # every CSV/Excel file in a folder, stacked
  python main.py jan.csv feb.xlsx -o output              # specific files
  python main.py orders.csv customers.xlsx --mode join --key customer_id
"""
import argparse
from pathlib import Path
import pandas as pd

from loader import expand_paths, load_file
from cleaner import standardize, convert_types, fill_missing, note, snake_case
from quality import find_duplicates, find_errors
from merger import merge_frames
from analysis import analyze
from excel_report import export_excel
from dashboard import build_dashboard


def run(inputs, out_dir="output", mode="concat", key=None):
    paths = expand_paths(inputs)
    if not paths:
        raise SystemExit("No CSV/Excel files found.")
    key = snake_case(key) if key else None
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log, issues, dups, frames = [], [], [], {}
    rows_raw = 0

    # 1) per-dataset: load -> clean -> detect errors -> remove duplicates
    for p in paths:
        for name, raw in load_file(p).items():
            rows_raw += len(raw)
            note(log, name, "Loaded", f"{len(raw)} rows, {raw.shape[1]} columns")
            df = convert_types(standardize(raw, name, log), name, log)
            issues.append(find_errors(df, name))
            mask = find_duplicates(df)
            if mask.any():
                dups.append(df[mask].assign(source_file=name))
                note(log, name, "Duplicates removed", f"{int(mask.sum())} exact duplicate row(s)")
            df = df[~mask]
            if mode == "concat":
                df.insert(0, "source_file", name)
            frames[name] = df

    # 2) merge, then remove duplicates that only show up across files
    merged = merge_frames(frames, mode, key)
    note(log, "merged data", "Merged", f"{len(frames)} dataset(s) -> {len(merged)} rows ({mode})")
    mask = find_duplicates(merged, key=None)
    if mask.any():
        dups.append(merged[mask])
        note(log, "merged data", "Cross-file duplicates removed", f"{int(mask.sum())} row(s)")
        merged = merged[~mask]

    # 3) missing values
    final, filled = fill_missing(merged.reset_index(drop=True), log)

    issues_df = pd.concat(issues, ignore_index=True) if issues else pd.DataFrame()
    dups_df = pd.concat(dups, ignore_index=True) if dups else pd.DataFrame()
    meta = {"datasets": len(frames), "rows_raw": rows_raw,
            "duplicates_removed": len(dups_df), "missing_filled": filled,
            "errors_flagged": len(issues_df)}

    # 4) reports
    analysis = analyze(final)
    xlsx, html = out_dir / "business_report.xlsx", out_dir / "dashboard.html"
    export_excel(final, analysis, meta, issues_df, dups_df, log, xlsx)
    build_dashboard(final, analysis, meta, html)

    print(f"\nDatasets processed : {meta['datasets']}  ({rows_raw} raw rows)")
    print(f"Duplicates removed : {meta['duplicates_removed']}")
    print(f"Missing filled     : {meta['missing_filled']}")
    print(f"Issues flagged     : {meta['errors_flagged']}")
    print(f"Final rows         : {len(final)}")
    print(f"\nExcel     -> {xlsx}\nDashboard -> {html}")
    return final, meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Automated Business Reporting System")
    ap.add_argument("inputs", nargs="+", help="CSV/Excel files and/or folders")
    ap.add_argument("-o", "--out", default="output", help="output folder (default: output)")
    ap.add_argument("--mode", choices=["concat", "join"], default="concat",
                    help="concat = stack files; join = merge on a key column")
    ap.add_argument("--key", help="key column for --mode join")
    a = ap.parse_args()
    run(a.inputs, a.out, a.mode, a.key)
