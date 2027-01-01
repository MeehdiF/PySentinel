import json
from pathlib import Path
import math

MAX_HISTORY = 50
REQ_KEYS = {
    "folders",
    "disk_space",
    "folder_size",
    "large_files",
    "max_history",
    "file_age",
}


class ConfigurationError(Exception):
    pass


def _num(sec, k, val, lo=None, hi=None):
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ConfigurationError(f"'{sec}.{k}' must be a number.")
    if not math.isfinite(val):
        raise ConfigurationError(f"'{sec}.{k}' must be a finite number.")
    if lo is not None and val < lo:
        raise ConfigurationError(f"'{sec}.{k}' must be at least {lo}.")
    if hi is not None and val > hi:
        raise ConfigurationError(f"'{sec}.{k}' must not exceed {hi}.")
    return float(val)


def _pos_int(k, val):
    if isinstance(val, bool) or not isinstance(val, int):
        raise ConfigurationError(f"'{k}' must be an integer.")
    if val <= 0:
        raise ConfigurationError(f"'{k}' must be positive.")
    return val


def _clean_str(msg, val):
    if not isinstance(val, str) or not val.strip():
        raise ConfigurationError(msg)
    return val.strip()


def _resolve_dir(raw_path, base):
    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        p = base / p
    return str(p.resolve())


def _check_mb_bounds(sec_name, sec):
    w = _num(sec_name, "warn_above_mb", sec.get("warn_above_mb"), lo=0)
    f = _num(sec_name, "fail_above_mb", sec.get("fail_above_mb"), lo=0)
    if f <= w:
        raise ConfigurationError(
            f"'{sec_name}.fail_above_mb' must be greater "
            f"than '{sec_name}.warn_above_mb'."
        )


def _check_web(data):
    sites = data.get("sites", [])
    if not isinstance(sites, list):
        raise ConfigurationError("'sites' must be a list.")

    seen = set()
    urls = []
    for raw_url in sites:
        u = _clean_str("Every site must be a non-empty string.", raw_url)
        if u not in seen:
            seen.add(u)
            urls.append(u)

    web = data.get("website_monitoring", {})
    if not isinstance(web, dict):
        raise ConfigurationError("'website_monitoring' must be a JSON object.")

    name = "website_monitoring"
    timeout = _num(name, "timeout", web.get("timeout", 5))
    slow = _num(name, "slow_response_ms", web.get("slow_response_ms", 1500), lo=0)
    if timeout <= 0:
        raise ConfigurationError("'website_monitoring.timeout' must be greater than zero.")

    agent = web.get("user_agent", "PySentinel/4.0")
    if (
        not isinstance(agent, str)
        or not agent.strip()
        or not agent.isascii()
        or not agent.isprintable()
    ):
        raise ConfigurationError("'website_monitoring.user_agent' must be plain text.")

    cfg_web = {
        "timeout": timeout,
        "slow_response_ms": slow,
        "user_agent": agent.strip(),
    }
    return urls, cfg_web


def validate_config(data):
    if not isinstance(data, dict):
        raise ConfigurationError("The configuration root must be a JSON object.")

    missing = REQ_KEYS - data.keys()
    if missing:
        raise ConfigurationError(
            "Missing configuration keys: " + ", ".join(sorted(missing))
        )

    folders = data["folders"]
    if not isinstance(folders, list) or not folders:
        raise ConfigurationError("'folders' must be a non-empty list.")

    clean_folders = []
    for d in folders:
        clean_folders.append(
            _clean_str("Every configured folder must be a non-empty string.", d)
        )

    for sec_label in ("disk_space", "folder_size", "large_files", "file_age"):
        if not isinstance(data[sec_label], dict):
            raise ConfigurationError(f"'{sec_label}' must be a JSON object.")

    disk = data["disk_space"]
    fsize = data["folder_size"]
    lfiles = data["large_files"]
    fage = data["file_age"]

    d_warn = _num("disk_space", "warn_below_percent", disk.get("warn_below_percent"), lo=0, hi=100)
    d_fail = _num("disk_space", "fail_below_percent", disk.get("fail_below_percent"), lo=0, hi=100)
    if d_fail >= d_warn:
        raise ConfigurationError(
            "'disk_space.fail_below_percent' must be lower "
            "than 'disk_space.warn_below_percent'."
        )

    _check_mb_bounds("folder_size", fsize)
    _check_mb_bounds("large_files", lfiles)

    max_hist = _pos_int("max_history", data["max_history"])
    if max_hist > MAX_HISTORY:
        raise ConfigurationError(f"'max_history' cannot exceed {MAX_HISTORY}.")

    if not isinstance(fage.get("enabled"), bool):
        raise ConfigurationError("'file_age.enabled' must be a boolean.")

    age_dir = _clean_str(
        "'file_age.folder' must be a non-empty string.", fage.get("folder")
    )

    max_days = _num("file_age", "max_age_days", fage.get("max_age_days"), lo=0)
    if max_days <= 0:
        raise ConfigurationError("'file_age.max_age_days' must be greater than zero.")

    sites, web = _check_web(data)

    # week 4 extras stay optional so week 3 configs still pass
    interval = _pos_int("watch_interval", data.get("watch_interval", 60))
    threshold = _pos_int("alert_threshold", data.get("alert_threshold", 2))
    if threshold < 2:
        raise ConfigurationError("'alert_threshold' must be at least 2.")

    # keeping raw mb values instead of float() from _check_mb_bounds
    return {
        "folders": clean_folders,
        "disk_space": {
            "warn_below_percent": d_warn,
            "fail_below_percent": d_fail,
        },
        "folder_size": {
            "warn_above_mb": fsize["warn_above_mb"],
            "fail_above_mb": fsize["fail_above_mb"],
        },
        "large_files": {
            "warn_above_mb": lfiles["warn_above_mb"],
            "fail_above_mb": lfiles["fail_above_mb"],
        },
        "max_history": max_hist,
        "sites": sites,
        "watch_interval": interval,
        "alert_threshold": threshold,
        "website_monitoring": web,
        "file_age": {
            "enabled": fage["enabled"],
            "folder": age_dir,
            "max_age_days": max_days,
        },
    }


def load_config(config_path):
    cfg_path = Path(config_path).expanduser().resolve()
    if not cfg_path.is_file():
        raise ConfigurationError(f"Configuration file was not found: {cfg_path}")

    try:
        with cfg_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except json.JSONDecodeError as err:
        raise ConfigurationError(f"Invalid JSON in {cfg_path}: {err}") from err
    except OSError as err:
        raise ConfigurationError(f"Unable to read configuration file: {err}") from err

    cfg = validate_config(raw)

    # print("cfg dirs:", cfg["folders"])
    resolved = []
    for folder in cfg["folders"]:
        resolved.append(_resolve_dir(folder, cfg_path.parent))
    cfg["folders"] = resolved
    cfg["file_age"]["folder"] = _resolve_dir(cfg["file_age"]["folder"], cfg_path.parent)

    return cfg
