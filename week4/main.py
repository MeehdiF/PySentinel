import argparse
import csv
import sys
import webbrowser
from pathlib import Path
from datetime import datetime
import time

from checks import (
    LargeFileCheck,
    FileAgeCheck,
    DiskSpaceCheck,
    FolderSizeCheck,
    create_result,
)
from history import (
    calculate_warning_counts,
    create_execution_record,
    load_history,
    add_execution,
    calculate_failure_counts,
)
from website import WebsiteCheck
from uptime import append_results, build_report
from alerts import AlertManager
from dashboard import write_dashboard
from config import load_config, ConfigurationError

BASE_DIR = Path(__file__).resolve().parent
CFG_FILE = BASE_DIR / "config.json"
HIST_FILE = BASE_DIR / "history.json"
UPTIME_FILE = BASE_DIR / "uptime.csv"
ALERT_FILE = BASE_DIR / "alerts.log"
DASH_FILE = BASE_DIR / "status.html"

ANSI = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m",
    "CYAN": "\033[96m",
    "RESET": "\033[0m",
}

REQ_KEYS = {"name", "status", "detail", "operational_error"}


def paint(s, col, use_color=True):
    if not use_color or col not in ANSI:
        return s
    return ANSI[col] + s + ANSI["RESET"]


def calc_overall(res_list):
    # empty check list shouldn't really happen, treat as fail
    if not res_list:
        return "FAIL"

    seen = set()
    for x in res_list:
        seen.add(x["status"])

    if "FAIL" in seen:
        return "FAIL"
    if "WARN" in seen:
        return "WARN"
    return "OK"


def make_checks(cfg):
    out = []
    # TODO: support multiple disk mount points later?
    out.append(
        DiskSpaceCheck(
            path=cfg["folders"][0],
            warn_below_percent=cfg["disk_space"]["warn_below_percent"],
            fail_below_percent=cfg["disk_space"]["fail_below_percent"],
        )
    )
    out.append(
        FolderSizeCheck(
            folders=cfg["folders"],
            warn_above_mb=cfg["folder_size"]["warn_above_mb"],
            fail_above_mb=cfg["folder_size"]["fail_above_mb"],
        )
    )
    out.append(
        LargeFileCheck(
            folders=cfg["folders"],
            warn_above_mb=cfg["large_files"]["warn_above_mb"],
            fail_above_mb=cfg["large_files"]["fail_above_mb"],
        )
    )

    fa = cfg["file_age"]
    if fa["enabled"]:
        out.append(
            FileAgeCheck(
                folder=fa["folder"],
                max_age_days=fa["max_age_days"],
            )
        )

    web = cfg["website_monitoring"]
    sites = cfg.get("sites", [])
    for url in sites:
        out.append(
            WebsiteCheck(
                url,
                timeout=web["timeout"],
                slow_ms=web["slow_response_ms"],
                user_agent=web["user_agent"],
            )
        )
    return out


def check_res_shape(r):
    if not isinstance(r, dict) or not REQ_KEYS.issubset(r):
        raise ValueError("bad result dict")
    if r["status"] not in {"OK", "WARN", "FAIL"}:
        raise ValueError("bad status")
    if not isinstance(r["detail"], str):
        raise ValueError("detail not str")


def run_all_checks(chk_list):
    out = []
    for c in chk_list:
        try:
            res = c.run()
            # print("DEBUG:", c.name, res)
            check_res_shape(res)
            out.append(res)
        except Exception as e:
            out.append(
                create_result(
                    c.name,
                    "FAIL",
                    f"Check could not execute: {e}",
                    operational_error=True,
                )
            )
    return out


def show_report(results, ts, use_color=True):
    overall = calc_overall(results)
    cnt = {"OK": 0, "WARN": 0, "FAIL": 0}

    print()
    print(paint("=" * 58, "CYAN", use_color))
    print(paint("              PySentinel - System Health Report", "CYAN", use_color))
    print(paint("=" * 58, "CYAN", use_color))
    print(f"Execution time: {ts}\n")

    for item in results:
        st = item["status"]
        cnt[st] = cnt[st] + 1
        tag = paint(f"[{st}]", st, use_color)
        print(f"{tag} {item['name']}")
        print(f"    {item['detail']}\n")

    print(paint("-" * 58, "CYAN", use_color))
    print("RESULT SUMMARY")
    print(f"OK:   {cnt['OK']}")
    print(f"WARN: {cnt['WARN']}")
    print(f"FAIL: {cnt['FAIL']}\n")

    print(paint(f"OVERALL STATUS: {overall}", overall, use_color))
    print(paint("=" * 58, "CYAN", use_color))
    print()
    return overall


def _collect_names(hist):
    names_set = set()
    for rec in hist:
        for r in rec["results"]:
            names_set.add(r["name"])
    return sorted(names_set)


def show_hist_summary(hist_path, use_color=True):
    try:
        hist = load_history(hist_path)
    except (ValueError, OSError) as err:
        print(f"History error: {err}", file=sys.stderr)
        return 1

    print()
    print(paint("PySentinel - History Summary", "CYAN", use_color))
    print("=" * 45)
    print(f"Total Runs: {len(hist)}")

    if not hist:
        print("\nNo execution history is available.")
        return 0

    fails = calculate_failure_counts(hist)
    warns = calculate_warning_counts(hist)
    names = _collect_names(hist)

    print("\nFailure Counts:")
    if not names:
        print("No checks have been recorded.")
    for n in names:
        print(f"{n:<25} {fails[n]} failures")

    print("\nWarning Counts:")
    for n in names:
        print(f"{n:<25} {warns[n]} warnings")

    if fails:
        # Counter.most_common(1) is enough here
        best_n = fails.most_common(1)[0][1]
        tied = []
        for k, v in fails.items():
            if v == best_n:
                tied.append(k)
        if len(tied) == 1:
            print(f"\nMost Frequent Failure: {tied[0]}")
        else:
            print("\nMost Frequent Failure: " + ", ".join(tied) + " (tie)")
    else:
        print("\nNo genuine monitoring failures recorded.")

    print()
    return 0


def show_uptime(path, use_color=True):
    try:
        stats, skipped = build_report(path)
    except (OSError, csv.Error) as err:
        print(f"Report error: {err}", file=sys.stderr)
        return 1

    print()
    print(paint("PySentinel - Website Uptime Report", "CYAN", use_color))
    print("=" * 45)
    if not stats:
        print("No uptime records are available.")
    for url, s in stats.items():
        avg = "N/A" if s["avg_ms"] is None else f"{s['avg_ms']:.1f} ms"
        print(f"\n{url}")
        print(f"  Checks: {s['total']} | Up: {s['up']} | Failed: {s['failed']}")
        print(f"  Uptime: {s['uptime']:.1f}% | Average response: {avg}")
    if skipped:
        print(f"\nSkipped malformed rows: {skipped}")
    return 0


def positive_int(text):
    try:
        num = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a whole number of seconds") from None
    if num <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return num


def get_args(argv=None):
    p = argparse.ArgumentParser(
        prog="pysentinel",
        description="PySentinel - Automated Web Intelligence & System Monitor",
    )
    p.add_argument(
        "command",
        nargs="?",
        choices=["watch"],
        help="'watch' repeats the checks until Ctrl+C. Omit for a single run.",
    )
    p.add_argument("--every", type=positive_int, help="Seconds between watch rounds.")
    p.add_argument(
        "--no-browser", action="store_true", help="Do not open the dashboard."
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--report",
        action="store_true",
        help="Display website uptime statistics without running checks.",
    )
    mode.add_argument(
        "--summary",
        action="store_true",
        help="Display historical failure statistics without running checks.",
    )
    p.add_argument(
        "--no-color", action="store_true", help="Disable ANSI terminal colors."
    )
    specs = (
        ("--config", CFG_FILE, "JSON configuration file."),
        ("--history", HIST_FILE, "Execution history file."),
        ("--uptime", UPTIME_FILE, "Website uptime CSV file."),
        ("--alerts", ALERT_FILE, "Alert log file."),
        ("--dashboard", DASH_FILE, "HTML dashboard file."),
    )
    for flag, default, text in specs:
        p.add_argument(flag, type=Path, default=default, help=text)

    args = p.parse_args(argv)
    if args.command == "watch" and (args.report or args.summary):
        p.error("watch cannot be combined with --report or --summary")
    if args.command is None and args.every is not None:
        p.error("--every only works with watch")
    return args


def load_setup(path):
    cfg = load_config(path)
    return cfg, make_checks(cfg)


def run_round(args, cfg, chks, use_color):
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    results = run_all_checks(chks)
    final_status = show_report(results, now_iso, use_color=use_color)

    saved = True
    try:
        append_results(args.uptime, results)
    except (OSError, ValueError) as err:
        print(f"Warning: uptime data could not be saved: {err}", file=sys.stderr)
        saved = False

    rec = create_execution_record(now_iso, final_status, results)
    try:
        add_execution(args.history, rec, max_history=cfg["max_history"])
    except (ValueError, OSError, TypeError) as err:
        print(
            f"Warning: Monitoring completed, but history could not be saved: {err}",
            file=sys.stderr,
        )
        saved = False
    return results, now_iso, final_status, saved


def open_dashboard(path):
    # browser launch fails in headless shells, just print the path
    try:
        opened = webbrowser.open(Path(path).resolve().as_uri())
    except (webbrowser.Error, OSError):
        opened = False
    if not opened:
        print(f"Could not open a browser. Open this file yourself: {path}")


def _watch_step(args, alerts, opened, round_num, use_color):
    # reload so config edits apply without restarting
    cfg, chks = load_setup(args.config)
    alerts.threshold = cfg["alert_threshold"]
    every = args.every or cfg["watch_interval"]

    print(f"\nRound {round_num}")
    results, now_iso, _, _ = run_round(args, cfg, chks, use_color)
    alerts.update(results)
    write_dashboard(args.dashboard, results, alerts.counts, now_iso, every)
    print(f"Dashboard updated: {args.dashboard}")

    if not opened and not args.no_browser:
        opened = True
        open_dashboard(args.dashboard)
    return every, opened


def watch(args, use_color):
    try:
        cfg, _ = load_setup(args.config)
    except (ConfigurationError, ValueError, OSError) as err:
        print(f"Configuration error: {err}", file=sys.stderr)
        return 1

    try:
        alerts = AlertManager(args.alerts, cfg["alert_threshold"])
    except OSError as err:
        print(f"Alert log error: {err}", file=sys.stderr)
        return 1

    every = args.every or cfg["watch_interval"]
    opened = False
    round_num = 0
    print(f"Watching every {every} seconds. Press Ctrl+C to stop.")

    try:
        while True:
            round_num += 1
            try:
                every, opened = _watch_step(args, alerts, opened, round_num, use_color)
            except Exception as err:  # keep watching whatever one round does
                print(f"Round {round_num} failed: {err}", file=sys.stderr)

            print(f"Next round in {every} seconds.", flush=True)
            time.sleep(every)
    except KeyboardInterrupt:
        print("\nPySentinel stopped. Goodbye!")
        return 0
    finally:
        alerts.close()


def main(argv=None):
    args = get_args(argv)
    use_color = (not args.no_color) and sys.stdout.isatty()

    if args.report:
        return show_uptime(args.uptime, use_color=use_color)

    if args.summary:
        return show_hist_summary(args.history, use_color=use_color)

    if args.command == "watch":
        return watch(args, use_color)

    try:
        cfg, chks = load_setup(args.config)
    except (ConfigurationError, ValueError, OSError) as err:
        print(f"Configuration error: {err}", file=sys.stderr)
        return 1

    if not chks:
        print("No monitoring checks are configured.", file=sys.stderr)
        return 1

    _, _, final_status, saved = run_round(args, cfg, chks, use_color)
    if final_status == "OK" and saved:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
