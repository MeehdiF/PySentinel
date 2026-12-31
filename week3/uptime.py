"""uptime.csv storage and statistics"""

import csv
import math
from pathlib import Path

FIELDS = ["timestamp", "url", "status_code", "response_ms", "status"]


def append_results(path, results):
    rows = []
    for res in results:
        if "url" in res:
            rows.append(res)
    if not rows:
        return

    path = Path(path)
    new_file = not path.exists() or path.stat().st_size == 0
    cut_line = False

    if not new_file:
        with path.open("rb") as f:
            header = f.readline().decode("utf-8-sig", errors="replace").strip()
            f.seek(-1, 2)
            cut_line = f.read(1) != b"\n"
        if header != ",".join(FIELDS):
            raise ValueError(f"Unexpected CSV header in {path}")

    with path.open("a", encoding="utf-8", newline="") as f:
        if cut_line:
            f.write("\n")
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def build_report(path):
    """Return (stats per url, number of skipped rows)."""
    stats = {}
    skipped = 0
    path = Path(path)
    if not path.exists():
        return stats, skipped

    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            url = row.get("url")
            status = row.get("status")
            if not url or status not in ("OK", "WARN", "FAIL"):
                skipped += 1
                continue

            s = stats.setdefault(url, {"total": 0, "up": 0, "times": []})
            s["total"] += 1
            if status != "FAIL":
                s["up"] += 1

            try:
                ms = float(row.get("response_ms") or "")
            except ValueError:
                continue
            if math.isfinite(ms) and ms >= 0:
                s["times"].append(ms)

    for s in stats.values():
        times = s.pop("times")
        s["failed"] = s["total"] - s["up"]
        s["uptime"] = s["up"] / s["total"] * 100
        s["avg_ms"] = sum(times) / len(times) if times else None

    return stats, skipped
