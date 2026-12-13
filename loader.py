"""Load CSV and Excel files (every sheet of an Excel workbook is loaded)."""
from pathlib import Path
import pandas as pd

SUPPORTED = {".csv", ".xlsx", ".xlsm", ".xls"}
ENCODINGS = ("utf-8-sig", "utf-8", "cp1256", "latin-1")  # cp1256 = Arabic Windows files


def expand_paths(inputs):
    """Accept files and/or folders; return a list of supported file paths."""
    paths = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            paths += sorted(f for f in p.iterdir()
                            if f.suffix.lower() in SUPPORTED and not f.name.startswith("~$"))
        elif p.is_file() and p.suffix.lower() in SUPPORTED:
            paths.append(p)
        else:
            print(f"[skip] not found or unsupported: {item}")
    return paths


def _read_csv(path):
    last_error = None
    for enc in ENCODINGS:
        try:
            return pd.read_csv(path, encoding=enc, sep=None, engine="python")
        except UnicodeDecodeError as e:
            last_error = e
    raise last_error


def load_file(path):
    """Return {dataset_name: DataFrame} for one file."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        return {path.stem: _read_csv(path)}
    sheets = pd.read_excel(path, sheet_name=None)
    if len(sheets) == 1:
        return {path.stem: next(iter(sheets.values()))}
    return {f"{path.stem}[{name}]": df for name, df in sheets.items()}
