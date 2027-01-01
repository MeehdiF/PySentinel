import json
import os
import tempfile
from pathlib import Path
from collections import Counter

ALLOWED_STATES = {"OK", "WARN", "FAIL"}


def _check_one_record(rec, pos):
    if not isinstance(rec, dict):
        raise ValueError(f"Invalid history record at index {pos}.")
    if not isinstance(rec.get("timestamp"), str):
        raise ValueError(f"Missing or invalid timestamp in record {pos}.")
    if rec.get("overall_status") not in ALLOWED_STATES:
        raise ValueError(f"Invalid overall status in record {pos}.")

    items = rec.get("results")
    if not isinstance(items, list):
        raise ValueError(f"Invalid results list in record {pos}.")

    for entry in items:
        # print("entry:", pos, entry)
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid check result in record {pos}.")
        if not isinstance(entry.get("name"), str):
            raise ValueError(f"Invalid check name in record {pos}.")
        if entry.get("status") not in ALLOWED_STATES:
            raise ValueError(f"Invalid check status in record {pos}.")
        if not isinstance(entry.get("detail"), str):
            raise ValueError(f"Invalid check detail in record {pos}.")


def _count_by_status(hist, wanted):
    tally = Counter()
    for row in hist:
        res_list = row.get("results")
        if not res_list:
            continue
        for entry in res_list:
            if entry.get("status") == wanted:
                k = entry["name"]
                tally[k] += 1
    return tally


def save_history(history, history_path, max_history=50):
    # atomic write via temp file in same dir so replace() doesn't cross filesystems
    if isinstance(max_history, bool) or not isinstance(max_history, int):
        raise ValueError("max_history must be an integer.")
    if max_history <= 0:
        raise ValueError("max_history must be positive.")
    if not isinstance(history, list):
        raise ValueError("History must be a list.")

    dest = Path(history_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    slice_kept = history[-max_history:]
    tmp_file = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_file = Path(handle.name)
            json.dump(slice_kept, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        tmp_file.replace(dest)
    except (OSError, TypeError, ValueError) as err:
        raise OSError(f"Unable to save history to '{dest}': {err}") from err
    finally:
        if tmp_file is not None and tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass


def load_history(history_path):
    dest = Path(history_path)
    if not dest.exists():
        save_history([], dest)
        return []

    try:
        with dest.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (json.JSONDecodeError, OSError) as err:
        raise ValueError(f"Unable to load history file '{dest}': {err}") from err

    if not isinstance(payload, list):
        raise ValueError(f"History file must contain a JSON list: {dest}")

    # TODO: maybe pull record validation out if history schema grows
    i = 0
    for rec in payload:
        _check_one_record(rec, i)
        i += 1

    return payload


def add_execution(history_path, record, max_history=50):
    existing = load_history(history_path)
    existing.append(record)
    save_history(existing, history_path, max_history=max_history)


def calculate_failure_counts(history):
    """Count every failed check, including operational failures."""
    return _count_by_status(history, "FAIL")


def calculate_warning_counts(history):
    return _count_by_status(history, "WARN")


def create_execution_record(timestamp, overall_status, results):
    return {
        "timestamp": timestamp,
        "overall_status": overall_status,
        "results": results,
    }
