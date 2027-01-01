import math
import csv
from pathlib import Path

FIELDS = ["timestamp", "url", "status_code", "response_ms", "status"]
VALID_STATUSES = ("OK", "WARN", "FAIL")


def _check_tail(path):
    # hand-edited csvs sometimes miss a trailing newline
    with path.open("rb") as fh:
        hdr = fh.readline().decode("utf-8-sig", errors="replace").strip()
        fh.seek(-1, 2)
        missing_nl = fh.read(1) != b"\n"
    if hdr != ",".join(FIELDS):
        raise ValueError(f"Unexpected CSV header in {path}")
    return missing_nl


def _read_ms(val):
    if not val:
        return None
    try:
        ms = float(val)
    except ValueError:
        return None
    if math.isfinite(ms) and ms >= 0:
        return ms
    return None


def append_results(path, results):
    rows = []
    for res in results:
        if "url" in res:
            rows.append(res)
    if not rows:
        return

    target = Path(path)
    is_new = not target.exists() or target.stat().st_size == 0
    needs_nl = False if is_new else _check_tail(target)

    # print("uptime rows:", len(rows))
    with target.open("a", encoding="utf-8", newline="") as fh:
        if needs_nl:
            fh.write("\n")
        writer = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerows(rows)


def build_report(path):
    """Return (stats per url, number of skipped rows)."""
    stats = {}
    skipped = 0
    target = Path(path)
    if not target.exists():
        return stats, skipped

    with target.open("r", encoding="utf-8-sig", errors="replace", newline="") as fh:
        for row in csv.DictReader(fh):
            url = row.get("url")
            st = row.get("status")
            if not url or st not in VALID_STATUSES:
                skipped += 1
                continue

            entry = stats.get(url)
            if entry is None:
                entry = {"total": 0, "up": 0, "times": []}
                stats[url] = entry

            entry["total"] += 1
            if st != "FAIL":
                entry["up"] += 1

            ms = _read_ms(row.get("response_ms"))
            if ms is not None:
                entry["times"].append(ms)

    for url, entry in stats.items():
        times = entry.pop("times")
        entry["failed"] = entry["total"] - entry["up"]
        entry["uptime"] = entry["up"] / entry["total"] * 100
        entry["avg_ms"] = sum(times) / len(times) if times else None

    return stats, skipped
