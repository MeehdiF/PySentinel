"""history storage helpers"""

from pathlib import Path
from collections import Counter
import tempfile
import json
import os


def save_history(history, history_path, max_history=50):
    # atomic write via temp file in same dir so replace() doesn't cross filesystems
    if isinstance(max_history, bool) or not isinstance(max_history, int):
        raise ValueError("max_history must be an integer.")
    if max_history <= 0:
        raise ValueError("max_history must be positive.")
    if not isinstance(history, list):
        raise ValueError("History must be a list.")

    p = Path(history_path)
    p.parent.mkdir(parents=True, exist_ok=True)

    trimmed = history[-max_history:]
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=p.parent,
            prefix=f".{p.name}.",
            suffix=".tmp",
            delete=False,
        ) as tf:
            tmp_path = Path(tf.name)
            json.dump(trimmed, tf, indent=2, ensure_ascii=False)
            tf.write("\n")
            tf.flush()
            os.fsync(tf.fileno())

        tmp_path.replace(p)
    except (OSError, TypeError, ValueError) as e:
        raise OSError(f"Unable to save history to '{p}': {e}") from e
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def load_history(history_path):
    p = Path(history_path)
    if not p.exists():
        save_history([], p)
        return []

    try:
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as err:
        raise ValueError(f"Unable to load history file '{p}': {err}") from err

    if not isinstance(data, list):
        raise ValueError(f"History file must contain a JSON list: {p}")

    # TODO: maybe pull record validation out if history schema grows
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"Invalid history record at index {i}.")
        if not isinstance(rec.get("timestamp"), str):
            raise ValueError(f"Missing or invalid timestamp in record {i}.")
        if rec.get("overall_status") not in {"OK", "WARN", "FAIL"}:
            raise ValueError(f"Invalid overall status in record {i}.")

        res_list = rec.get("results")
        if not isinstance(res_list, list):
            raise ValueError(f"Invalid results list in record {i}.")

        for item in res_list:
            # print("hist item:", item)
            if not isinstance(item, dict):
                raise ValueError(f"Invalid check result in record {i}.")
            if not isinstance(item.get("name"), str):
                raise ValueError(f"Invalid check name in record {i}.")
            if item.get("status") not in {"OK", "WARN", "FAIL"}:
                raise ValueError(f"Invalid check status in record {i}.")
            if not isinstance(item.get("detail"), str):
                raise ValueError(f"Invalid check detail in record {i}.")

    return data


def add_execution(history_path, record, max_history=50):
    hist = load_history(history_path)
    hist.append(record)
    save_history(hist, history_path, max_history=max_history)


def calculate_failure_counts(history):
    """Count every failed check, including operational failures."""
    counts = Counter()
    for rec in history:
        for res in rec.get("results", []):
            if res.get("status") == "FAIL":
                name = res["name"]
                counts[name] += 1
    return counts


def calculate_warning_counts(history):
    counts = Counter()
    for rec in history:
        for res in rec.get("results", []):
            if res.get("status") == "WARN":
                counts[res["name"]] += 1
    return counts


def create_execution_record(timestamp, overall_status, results):
    return {
        "timestamp": timestamp,
        "overall_status": overall_status,
        "results": results,
    }
