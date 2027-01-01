from pathlib import Path
import html

LABELS = {"OK": "OK", "WARN": "WARNING", "FAIL": "FAILED"}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="{refresh}">
<title>PySentinel status</title>
<style>
:root {{ color-scheme: light dark; --bg:#eef1f4; --card:#fff; --text:#18212b; --line:#d5dbe2;
  --ok:#17703a; --warn:#f2c230; --fail:#b3261e; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --bg:#141a21; --card:#1d252f; --text:#e6ebf0; --line:#333f4c; }} }}
body {{ margin:0; padding:2rem 1rem; background:var(--bg); color:var(--text);
  font:16px/1.5 system-ui, sans-serif; }}
main {{ max-width:62rem; margin:auto; }}
.banner {{ border-left:.6rem solid var(--{worst}); background:var(--card); padding:1rem 1.25rem; }}
h1 {{ margin:0; font-size:1.6rem; }}
.wrap {{ overflow-x:auto; margin-top:1.25rem; background:var(--card); }}
table {{ width:100%; border-collapse:collapse; }}
th, td {{ padding:.7rem .9rem; text-align:left; vertical-align:top; border-bottom:1px solid var(--line); }}
td.info {{ white-space:pre-wrap; overflow-wrap:anywhere; min-width:16rem; font-size:.9rem; }}
.badge {{ display:inline-block; padding:.15rem .6rem; border-radius:.25rem; font-weight:700; color:#fff; }}
.ok {{ background:var(--ok); }} .warn {{ background:var(--warn); color:#18212b; }} .fail {{ background:var(--fail); }}
</style>
</head>
<body>
<main>
<div class="banner">
<h1>{headline}</h1>
<p>PySentinel checked {total} items: {ok} OK, {warn} warning, {fail} failed.<br>
Last round: {checked}. This page reloads every {refresh} seconds.</p>
</div>
<div class="wrap">
<table>
<thead><tr><th>Check</th><th>Status</th><th>Failures in a row</th><th>Last checked</th><th>Details</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</div>
</main>
</body>
</html>
"""


def _make_row(res, counts, fallback_ts):
    # escape everything so a weird check detail can't break the page
    st = res["status"]
    name = html.escape(res["name"])
    badge = f'<span class="badge {st.lower()}">{LABELS[st]}</span>'
    streak = counts.get(res["name"], 0)
    checked = html.escape(res.get("timestamp", fallback_ts))
    info = html.escape(res["detail"])
    return (
        f"<tr><td>{name}</td>"
        f"<td>{badge}</td>"
        f"<td>{streak}</td>"
        f"<td>{checked}</td>"
        f'<td class="info">{info}</td></tr>'
    )


def build_html(results, counts, checked, refresh):
    totals = {"OK": 0, "WARN": 0, "FAIL": 0}
    rows = []
    for res in results:
        st = res["status"]
        totals[st] = totals[st] + 1
        rows.append(_make_row(res, counts, checked))

    if totals["FAIL"]:
        worst = "fail"
        headline = "Some checks are failing"
    elif totals["WARN"]:
        worst = "warn"
        headline = "Some checks need attention"
    else:
        worst = "ok"
        headline = "All checks are OK"

    # print("dashboard rows:", len(rows))
    return PAGE.format(
        refresh=refresh,
        worst=worst,
        headline=headline,
        total=len(results),
        ok=totals["OK"],
        warn=totals["WARN"],
        fail=totals["FAIL"],
        checked=html.escape(checked),
        rows="\n".join(rows),
    )


def write_dashboard(path, results, counts, checked, refresh):
    # temp file in same folder so replace() stays atomic
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    markup = build_html(results, counts, checked, refresh)
    tmp.write_text(markup, encoding="utf-8")
    tmp.replace(dst)
