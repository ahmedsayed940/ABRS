"""Write the final Excel workbook."""
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
MAX_STYLED_ROWS = 20000  # styling every cell of a huge sheet is slow


def _style_sheet(ws, df=None):
    for cell in ws[1]:
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"
    if ws.max_row <= MAX_STYLED_ROWS:
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name=FONT)
                if hasattr(cell.value, "year"):
                    cell.number_format = "yyyy-mm-dd"
                elif isinstance(cell.value, float):
                    cell.number_format = "#,##0.00"
    for i, col in enumerate(ws.columns, start=1):
        width = max((len(str(c.value)) for c in list(col)[:500] if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 45)
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions


def export_excel(df, analysis, meta, issues, dups, log, path):
    val = analysis["value_col"]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Clean Data", index=False)
        sheets = {
            "Statistics": analysis["numeric_stats"],
            "By Category": analysis["by_category"],
            "Monthly Trend": analysis["trend"],
        }
        for name, t in analysis["category_tables"].items():
            sheets[f"Top {name}"[:31]] = t
        sheets["Issues Found"] = issues
        sheets["Duplicates Removed"] = dups
        sheets["Cleaning Log"] = pd.DataFrame(log)
        for name, t in sheets.items():
            if t is not None and not t.empty:
                t.to_excel(xw, sheet_name=name, index=False)

        wb = xw.book
        for ws in wb.worksheets:
            _style_sheet(ws)

        # Summary sheet (first tab) - key totals are live formulas on the Clean Data sheet
        ws = wb.create_sheet("Summary")
        wb.move_sheet(ws, offset=-(len(wb.sheetnames) - 1))
        ws["A1"], ws["B1"] = "Metric", "Value"
        rows = [("Files / datasets processed", meta["datasets"]),
                ("Rows loaded (raw)", meta["rows_raw"]),
                ("Duplicate rows removed", meta["duplicates_removed"]),
                ("Missing values filled", meta["missing_filled"]),
                ("Errors / anomalies flagged", meta["errors_flagged"])]
        cols = list(df.columns)
        full = next((c for c in cols if df[c].notna().all()), None)
        if full:
            L = get_column_letter(cols.index(full) + 1)
            rows.append(("Rows in final dataset", f"=COUNTA('Clean Data'!{L}:{L})-1"))
        else:
            rows.append(("Rows in final dataset", len(df)))
        if val:
            L = get_column_letter(cols.index(val) + 1)
            rows += [(f"Total {val}", f"=SUM('Clean Data'!{L}:{L})"),
                     (f"Average {val}", f"=AVERAGE('Clean Data'!{L}:{L})"),
                     (f"Max {val}", f"=MAX('Clean Data'!{L}:{L})"),
                     (f"Min {val}", f"=MIN('Clean Data'!{L}:{L})")]
        for i, (k, v) in enumerate(rows, start=2):
            ws.cell(i, 1, k)
            c = ws.cell(i, 2, v)
            c.number_format = "#,##0.00" if isinstance(v, str) and "AVERAGE" in v or (
                isinstance(v, str) and "SUM" in v) else "#,##0"
        _style_sheet(ws)
        ws.auto_filter.ref = None
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 18
