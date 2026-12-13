"""Self-contained HTML dashboard (charts are embedded as images - no internet needed)."""
import base64
import io
from datetime import datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, GREY = "#2F5597", "#8A94A6"

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Business Report Dashboard</title>
<style>
:root{--bg:#f4f6fa;--card:#fff;--text:#1b2433;--muted:#667085;--border:#e3e7ee;--accent:#2F5597}
@media (prefers-color-scheme: dark){:root{--bg:#10151f;--card:#1a2130;--text:#e8ecf4;--muted:#9aa5b8;--border:#2a3347;--accent:#7ea6e8}}
*{box-sizing:border-box}body{margin:0;font-family:Arial,Helvetica,sans-serif;background:var(--bg);color:var(--text);padding:24px}
h1{margin:0 0 4px;font-size:24px}.sub{color:var(--muted);margin-bottom:20px;font-size:14px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:20px}
.kpi{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px}
.kpi .v{font-size:24px;font-weight:bold;color:var(--accent)}.kpi .l{font-size:12px;color:var(--muted);margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px}
.card img{width:100%;height:auto;display:block;background:#fff;border-radius:6px}
</style></head><body>
<h1>Business Report Dashboard</h1>
<div class="sub">Generated __TIME__</div>
<div class="kpis">__KPIS__</div>
<div class="grid">__CHARTS__</div>
</body></html>"""


def _b64(fig):
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def _fmt(x):
    return f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.2f}"


def build_dashboard(df, analysis, meta, path):
    val = analysis["value_col"]
    kpis = [("Rows (clean)", f"{len(df):,}"),
            ("Duplicates removed", f"{meta['duplicates_removed']:,}"),
            ("Missing values filled", f"{meta['missing_filled']:,}"),
            ("Issues flagged", f"{meta['errors_flagged']:,}")]
    if val:
        kpis += [(f"Total {val}", _fmt(df[val].sum())), (f"Average {val}", _fmt(df[val].mean()))]
    kpi_html = "".join(f'<div class="kpi"><div class="v">{v}</div><div class="l">{k}</div></div>'
                       for k, v in kpis)

    charts = []
    bc = analysis["by_category"]
    if not bc.empty:
        top = bc.head(10).iloc[::-1]
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        ax.barh(top.iloc[:, 0].astype(str), top["sum"], color=BLUE)
        ax.set_title(f"{val} by {analysis['category_col']}")
        ax.spines[["top", "right"]].set_visible(False)
        charts.append(_b64(fig))

    tr = analysis["trend"]
    if len(tr) > 1:
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        ax.plot(tr["month"], tr["sum"], marker="o", color=BLUE)
        ax.set_title(f"{val} per month")
        ax.tick_params(axis="x", rotation=45)
        ax.spines[["top", "right"]].set_visible(False)
        charts.append(_b64(fig))

    if val:
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        ax.hist(df[val].dropna(), bins=25, color=BLUE, edgecolor="white")
        ax.set_title(f"Distribution of {val}")
        ax.spines[["top", "right"]].set_visible(False)
        charts.append(_b64(fig))

    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    labels = ["Rows loaded", "Duplicates removed", "Missing filled", "Issues flagged"]
    values = [meta["rows_raw"], meta["duplicates_removed"], meta["missing_filled"], meta["errors_flagged"]]
    ax.bar(labels, values, color=[GREY, BLUE, BLUE, BLUE])
    ax.set_title("Data quality summary")
    ax.tick_params(axis="x", rotation=20)
    ax.spines[["top", "right"]].set_visible(False)
    charts.append(_b64(fig))

    chart_html = "".join(f'<div class="card"><img src="data:image/png;base64,{c}" alt="chart"></div>'
                         for c in charts)
    html = (PAGE.replace("__TIME__", datetime.now().strftime("%Y-%m-%d %H:%M"))
                .replace("__KPIS__", kpi_html).replace("__CHARTS__", chart_html))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
