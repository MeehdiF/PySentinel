"""config loader + checks"""

import math
from pathlib import Path
import json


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
    for url in sites:
        if not isinstance(url, str) or not url.strip():
            raise ConfigurationError("Every site must be a non-empty string.")

    web = data.get("website_monitoring", {})
    if not isinstance(web, dict):
        raise ConfigurationError("'website_monitoring' must be a JSON object.")

    name = "website_monitoring"
    timeout = _num(name, "timeout", web.get("timeout", 5))
    slow = _num(name, "slow_response_ms", web.get("slow_response_ms", 1500), lo=0)
    if timeout <= 0:
        raise ConfigurationError("'website_monitoring.timeout' must be greater than zero.")

    agent = web.get("user_agent", "PySentinel/3.0")
    if not isinstance(agent, str) or not agent.strip() or not agent.isascii() or not agent.isprintable():
        raise ConfigurationError("'website_monitoring.user_agent' must be plain text.")

    urls = []
    for url in sites:
        urls.append(url.strip())
    return urls, {"timeout": timeout, "slow_response_ms": slow, "user_agent": agent.strip()}


def validate_config(data):
    if not isinstance(data, dict):
        raise ConfigurationError("The configuration root must be a JSON object.")

    req = {
        "folders",
        "disk_space",
        "folder_size",
        "large_files",
        "max_history",
        "file_age",
    }
    missing = req - data.keys()
    if missing:
        raise ConfigurationError(
            "Missing configuration keys: " + ", ".join(sorted(missing))
        )

    folders = data["folders"]
    if not isinstance(folders, list) or not folders:
        raise ConfigurationError("'folders' must be a non-empty list.")

    bad_folder = False
    for d in folders:
        if not isinstance(d, str) or not d.strip():
            bad_folder = True
            break
    if bad_folder:
        raise ConfigurationError("Every configured folder must be a non-empty string.")

    disk = data["disk_space"]
    fsize = data["folder_size"]
    lfiles = data["large_files"]
    fage = data["file_age"]

    for sec_label, sec_obj in (
        ("disk_space", disk),
        ("folder_size", fsize),
        ("large_files", lfiles),
        ("file_age", fage),
    ):
        if not isinstance(sec_obj, dict):
            raise ConfigurationError(f"'{sec_label}' must be a JSON object.")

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
    if max_hist > 50:
        raise ConfigurationError(
            "'max_history' cannot exceed 50."
        )
    if not isinstance(fage.get("enabled"), bool):
        raise ConfigurationError("'file_age.enabled' must be a boolean.")

    age_dir = fage.get("folder")
    if not isinstance(age_dir, str) or not age_dir.strip():
        raise ConfigurationError("'file_age.folder' must be a non-empty string.")

    max_days = _num("file_age", "max_age_days", fage.get("max_age_days"), lo=0)
    if max_days <= 0:
        raise ConfigurationError("'file_age.max_age_days' must be greater than zero.")

    sites, web = _check_web(data)

    # keeping original mb values here instead of float() from _check_mb_bounds
    return {
        "folders": folders.copy(),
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

    # was a local helper before, kept inline-ish
    resolved_folders = []
    for folder in cfg["folders"]:
        p = Path(folder).expanduser()
        if not p.is_absolute():
            p = cfg_path.parent / p
        resolved_folders.append(str(p.resolve()))
    cfg["folders"] = resolved_folders

    age_p = Path(cfg["file_age"]["folder"]).expanduser()
    if not age_p.is_absolute():
        age_p = cfg_path.parent / age_p
    # print("resolved age dir:", age_p)
    cfg["file_age"]["folder"] = str(age_p.resolve())

    return cfg
