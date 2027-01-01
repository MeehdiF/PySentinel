# PySentinel Week 3: System and Website Monitor

Extends the Week 2 monitor with website uptime checks.

## Features
- Disk space, folder size, large file and optional backup age checks (from Week 2)
- Website checks with response time, CSV logging and an uptime report
- JSON configuration and history (up to 50 runs), colored output

## Requirements and installation
Python 3.10+ and `requests`.

```bash
cd PySentinel/week3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration
Week 2 settings are unchanged (see `../week2/README.md`). New, optional keys in `config.json`:

```json
"sites": ["https://github.com", "https://example.com"],
"website_monitoring": {"timeout": 5, "slow_response_ms": 1500, "user_agent": "PySentinel/3.0"}
```

## Usage and options
| Command | Effect |
|---|---|
| `python3 main.py` | Run system and website checks |
| `python3 main.py --report` | Uptime report from the CSV, no requests sent |
| `python3 main.py --summary` | Run history statistics |
| `--config`, `--history`, `--uptime PATH` | Use other files |
| `--no-color`, `--help` | Plain output, help |

The exit code is 0 only when every check is OK and data was saved (report modes return 0 if readable).

## Statuses
| Result | Status |
|---|---|
| 2xx | OK (WARN if slow) |
| 3xx (redirects are not followed) | WARN |
| 4xx, 5xx, other codes | FAIL |
| Timeout, connection or request error | FAIL |

## Example output (illustrative)
```text
[OK] Website: https://example.com
    HTTP 200 in 182.4 ms
[FAIL] Website: https://this-domain-should-not-exist.invalid
    Could not establish a connection.
```

```text
https://example.com
  Checks: 4 | Up: 3 | Failed: 1
  Uptime: 75.0% | Average response: 190.2 ms
```

## CSV data
`uptime.csv` columns: `timestamp,url,status_code,response_ms,status`. Rows are appended.
Failed connections leave the code and time empty. OK and WARN count as up.
The average uses only valid times. Malformed rows are skipped and counted.

## Error handling
Each site is checked independently. The timeout limits waiting for a connection and between
received bytes, not the total request time (DNS lookup can also add delay).
Sites are checked one after another.


## Project Structure

```text
week3/
├── main.py
├── checks.py
├── config.py
├── history.py
├── website.py
├── uptime.py
├── config.json
├── requirements.txt
├── README.md
└── .gitignore

## Internship

This project was built during the remote [Python internship](https://www.skill-me-intern.in/internships/python?utm_source=github&utm_medium=readme&utm_campaign=project_readme) at [SkillMe](https://www.skill-me-intern.in/?utm_source=github&utm_medium=readme). Each weekly milestone was reviewed and approved by the SkillMe team.

[![SkillMe Python internship](https://img.shields.io/static/v1?label=SkillMe&message=Python%20internship&color=4f46e5)](https://www.skill-me-intern.in/portfolio.html?student_id=3418)

Verified Proof of Work: https://www.skill-me-intern.in/portfolio.html?student_id=3418
