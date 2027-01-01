# PySentinel Week 4: Automated Web Intelligence & System Monitor

A command-line monitor for disk space, folders, files and websites. It can run repeatedly,
alert on consecutive failures and write an HTML status dashboard. Built during the SkillMe internship.

## Features
- Disk space, folder size, large file and optional backup age checks
- Website checks with response time, uptime CSV and run history
- Watch mode, alerts after consecutive failures, recovery messages, `alerts.log`
- Self-refreshing `status.html`
- pytest suite that uses no network

## Technologies
Python 3.10+, requests, pytest. Everything else is the standard library.

## Architecture
Each watch round: load config, run checks, save uptime and history, update alerts,
write the dashboard, wait. The wait starts after the round ends, so rounds never overlap.

| File | Job |
|---|---|
| `main.py` | CLI, single run, watch loop |
| `checks.py`, `website.py` | the checks |
| `config.py` | loads and validates JSON |
| `alerts.py` | failure counters and alert log |
| `dashboard.py` | builds `status.html` |
| `history.py`, `uptime.py` | run history and uptime report |
| `config.json`, `demo_config.json` | normal and local demo settings |
| `tests/`, `pytest.ini` | automated tests |

## Installation
```bash
cd ~/Documents/Projects/pysentinel/week4
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
On Windows, activate with `.venv\Scripts\activate`.

## Configuration
Week 3 config files still work. Two optional keys are new:

| Key | Default | Meaning |
|---|---|---|
| `watch_interval` | 60 | seconds between rounds when `--every` is omitted |
| `alert_threshold` | 2 | failures in a row before an alert (minimum 2) |

Other keys: `folders`, `disk_space` (free percent limits), `folder_size` and `large_files`
(MB limits), `file_age`, `max_history`, `sites`, `website_monitoring`.
Relative folders are resolved from the config file's location.

## Usage
| Command | Effect |
|---|---|
| `python main.py` | one monitoring round |
| `python main.py watch --every 60` | repeat until Ctrl+C |
| `python main.py watch --no-browser` | repeat without opening the dashboard |
| `python main.py --report` | uptime report |
| `python main.py --summary` | history statistics |

`--config`, `--history`, `--uptime`, `--alerts`, `--dashboard` change file paths.

## Alerts
Each check has its own counter. One failure is silent. The second in a row logs one `ALERT`,
with no repeats while it stays down. The next non-failing result logs `RECOVERED` and resets
the counter. `WARN` counts as not failed. Entries are appended to `alerts.log`:

```text
2027-01-01 10:30:00 | ALERT | Website: http://127.0.0.1:8765 | Failed 2 consecutive times
2027-01-01 10:30:30 | RECOVERED | Website: http://127.0.0.1:8765 | Service operational again
```

Config edits apply on the next round. If the file is invalid, that round is skipped.

## Dashboard
Watch mode rewrites `status.html` after every round and opens it once. It reloads at the
watch interval. Green is OK, yellow is WARNING, red is FAILED. Single runs do not write it.

## Demo
No internet is needed. Use two terminals inside `week4`.

1. Terminal A: `python3 -m http.server 8765 --bind 127.0.0.1`
2. Terminal B (venv active): `python main.py watch --every 10 --config demo_config.json`
3. Wait for an OK round.
4. Press Ctrl+C in terminal A. The next round fails without an alert, the one after raises `ALERT`.
5. Show the terminal, `cat alerts.log` and the dashboard.
6. Start the server again in terminal A. The next round prints `RECOVERED`.
7. Press Ctrl+C in both terminals.

You can also add `"http://127.0.0.1:9"` to `sites` while watching to show a new failing site
(assuming nothing listens on port 9).

## Tests
```bash
pytest -v
```
Covers thresholds and boundaries, alert counting and logging, uptime math including zero
checks, website failures with a mocked `requests.get`, dashboard content and escaping,
and three watch rounds ending with Ctrl+C.

## Screenshots
Add your own images to `week4/screenshots/`, then link them here:
terminal alert, dashboard with a failure, recovery, passing tests.

## Limitations
- Failure counters reset when the program restarts.
- Checks run one after another, so slow sites lengthen a round.
- `uptime.csv` and `alerts.log` grow without rotation.
- Run only one watch process per set of data files.

## Future improvements
Email or chat notifications, parallel checks, log rotation, saved alert state.
