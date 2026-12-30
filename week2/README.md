# PySentinel – Configurable System Monitor

PySentinel is a lightweight, configurable system monitoring application written in Python.

It was developed as the second-week project of the SkillMe Python Internship, extending the original System Health Snapshot project into an object-oriented monitoring application.

The application monitors disk availability, folder sizes, large files, and optionally backup file age. It supports configurable thresholds, terminal status indicators, and persistent execution history.

## Features

- Object-oriented monitoring engine using inheritance and polymorphism.
- Abstract base class shared by all monitoring checks.
- Disk space monitoring.
- Recursive folder size calculation.
- Recursive detection of large files.
- Optional backup file age monitoring.
- JSON-based configuration.
- Configurable warning and failure thresholds.
- Three monitoring statuses: OK, WARN, FAIL.
- Colored terminal output with a no-color option.
- Overall system health calculation.
- Persistent JSON execution history.
- Configurable history retention, up to 50 records.
- Historical failure and warning statistics.
- Command-line argument support.
- Error handling for inaccessible files and directories.
- No external Python dependencies.
- Offline operation.

## Project Purpose

The purpose of PySentinel is to demonstrate how a basic system monitoring script can be developed into a modular and configurable Python application.

The project focuses on:

- Object-oriented programming.
- Classes and inheritance.
- Abstract methods.
- File-system operations.
- JSON processing.
- Configuration validation.
- Exception handling.
- Command-line applications.
- Persistent data management.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python 3 | Application development |
| os | File-system operations |
| shutil | Disk usage information |
| time | File modification timestamps |
| pathlib | Path management |
| abc | Abstract base classes |
| math | Numeric validation |
| json | Configuration and history storage |
| collections.Counter | Historical statistics |
| tempfile | Safe temporary file handling |
| datetime | Execution timestamps |
| argparse | Command-line arguments |
| sys | Command-line and system interaction |

No third-party packages are required.

## Project Structure

```text
PySentinel/
├── monitor.py
├── README.md
├── health_log.txt
└── week2/
    ├── main.py
    ├── checks.py
    ├── config.py
    ├── config.json
    ├── history.py
    ├── history.json
    ├── README.md
    ├── requirements.txt
    └── .gitignore
```

### File Responsibilities

**main.py**

Application entry point, command-line argument handling, monitoring execution, check registration, and terminal presentation.

**checks.py**

Contains the abstract `Check` class and monitoring implementations:

- `DiskSpaceCheck`
- `FolderSizeCheck`
- `LargeFileCheck`
- `FileAgeCheck`

**config.py**

Loads and validates JSON configuration and resolves configured paths.

**config.json**

Contains user-editable monitoring settings and thresholds.

**history.py**

Manages persistent execution records, history retention, and historical statistics.

**history.json**

Stores execution history as a JSON list. The repository includes an empty initial history file.

## Requirements

- Python 3.10 or newer.
- Ubuntu Linux or another compatible operating system.
- Terminal access.

No internet connection is required to run the application.

## Installation

Clone the repository:

```bash
git clone https://github.com/MeehdiF/PySentinel.git
```

Enter the Week 2 project directory:

```bash
cd PySentinel/week2
```

Optionally create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

There are no external packages to install.

## Running PySentinel

Run the monitoring application from the `week2` directory:

```bash
python3 main.py
```

The application loads its configuration, executes the enabled checks, displays the monitoring report, and saves the execution record.

### Disable Terminal Colors

```bash
python3 main.py --no-color
```

### Specify a Different Configuration File

```bash
python3 main.py --config /path/to/config.json
```

### Specify a Different History File

```bash
python3 main.py --history /path/to/history.json
```

### Display Available Arguments

```bash
python3 main.py --help
```

## Configuration

Monitoring settings are stored in `config.json`.

Example:

```json
{
  "folders": [".", "~/Documents"],
  "disk_space": {
    "warn_below_percent": 20,
    "fail_below_percent": 10
  },
  "folder_size": {
    "warn_above_mb": 1024,
    "fail_above_mb": 2048
  },
  "large_files": {
    "warn_above_mb": 500,
    "fail_above_mb": 1000
  },
  "max_history": 50,
  "file_age": {
    "enabled": false,
    "folder": "~/Backups",
    "max_age_days": 7
  }
}
```

### Folders

The `folders` setting defines which directories are monitored.

Multiple directories are supported.

Paths can be:

- Absolute paths.
- Relative paths.
- Paths using `~` for the user's home directory.

Relative paths are resolved relative to the directory containing the configuration file.

The first configured folder is used for disk space monitoring. All configured folders are used for folder size and large file monitoring.

### Disk Space

| Setting | Description |
|---|---|
| `warn_below_percent` | Warning when free space is at or below this percentage |
| `fail_below_percent` | Failure when free space is at or below this percentage |

The failure threshold must be lower than the warning threshold.

### Folder Size

| Setting | Description |
|---|---|
| `warn_above_mb` | Warning threshold in MB |
| `fail_above_mb` | Failure threshold in MB |

Folder sizes include files inside nested directories.

### Large Files

| Setting | Description |
|---|---|
| `warn_above_mb` | Warning threshold in MB |
| `fail_above_mb` | Critical threshold in MB |

Files exceeding the warning threshold are reported.

Files exceeding the critical threshold cause a FAIL result.

### Execution History

`max_history` controls the maximum number of execution records retained.

The default value is:

```json
"max_history": 50
```

Only the latest configured number of executions are retained. The maximum allowed value is 50; larger values are rejected during configuration validation.

### Backup File Age

The optional `FileAgeCheck` can be enabled using:

```json
"file_age": {
  "enabled": true,
  "folder": "~/Backups",
  "max_age_days": 7
}
```

The check identifies the most recently modified accessible file and compares its age against the configured limit.

An empty backup folder produces a warning.

## Monitoring Statuses

PySentinel uses three monitoring statuses.

| Status | Meaning |
|---|---|
| OK | The measured condition is within acceptable limits |
| WARN | A warning threshold has been reached |
| FAIL | A critical threshold has been reached or a check could not be completed successfully |

Overall system status follows this priority:

```text
FAIL > WARN > OK
```

An operational error is also recorded separately in each result using `operational_error`.

Operational errors, such as inaccessible directories or file-system failures, can cause a check to return FAIL. This allows the application to distinguish between a critical measured condition and an inability to complete a check.

## Example Terminal Output

The following illustrates the report format:

```text
==========================================================
             PySentinel - System Health Report
==========================================================
Execution time: 2026-12-24T11:30:00+03:30

[OK] Disk Space
    Location: /home/user | Free: 42.5% | Total: 100.00 GB

[WARN] Folder Size
    /home/user/Documents: 1.40 GB [WARN]

[FAIL] Large Files
    Found 2 file(s) exceeding the warning threshold.
    Critical files: 2
    Warning-level files: 0

----------------------------------------------------------
RESULT SUMMARY
OK:   1
WARN: 1
FAIL: 1

OVERALL STATUS: FAIL
==========================================================
```

The displayed measurements above are illustrative. Actual results depend on the monitored system and configured thresholds.

## Execution History

Every normal monitoring execution is stored in `history.json`.

Example structure:

```json
[
  {
    "timestamp": "2026-12-24T11:30:00+03:30",
    "overall_status": "WARN",
    "results": [
      {
        "name": "Disk Space",
        "status": "OK",
        "detail": "Free disk space: 42.5%",
        "operational_error": false
      },
      {
        "name": "Folder Size",
        "status": "WARN",
        "detail": "Folder exceeds warning threshold",
        "operational_error": false
      }
    ]
  }
]
```

History is saved using UTF-8 encoding and formatted JSON.

The application writes new history through a temporary file before replacing the existing history file. This helps protect existing records if a write operation fails.

## History Summary

Display historical statistics:

```bash
python3 main.py --summary
```

The summary includes:

- Total recorded executions.
- Failure counts for individual checks.
- Warning counts for individual checks.
- The check with the highest number of failures.

All checks with a FAIL status, including operational errors, are included in failure statistics.

The summary command does not start a monitoring execution or intentionally modify existing history.

## Error Handling

The application accounts for common file-system and configuration problems.

Examples include:

- Missing directories.
- Invalid paths.
- Permission errors.
- Files disappearing during scanning.
- Invalid JSON.
- Missing configuration keys.
- Invalid threshold relationships.
- Corrupted history.
- History write failures.

Individual file-system errors are reported without intentionally terminating the entire monitoring process.

When history cannot be saved, the monitoring report remains available, but the application reports the persistence failure.

## Privacy

PySentinel operates locally.

It does not:

- Upload files.
- Send monitoring results to external servers.
- Execute discovered files.
- Read file contents to calculate their sizes.
- Require an internet connection.

Execution history contains monitoring measurements and file paths. Keep local history private when it includes sensitive information.

The repository includes an empty initial `history.json` file.

The history file is tracked by Git so the project includes its required data file. Before publishing, ensure it contains no personal paths or sensitive monitoring measurements.

After cloning, the application creates a new history file automatically if one is missing.

## Limitations

- Disk monitoring uses the filesystem associated with the first configured folder.
- Folder size calculations include accessible regular files, not symbolic-link targets.
- Large file detection reports at most ten file paths in the terminal detail.
- Backup age monitoring uses modification timestamps rather than backup creation metadata.
- File-system permissions can limit the completeness of scanning.
- The application does not automatically delete files or modify monitored directories.
- History is stored locally in a JSON file rather than a database.

## Internship

This project was developed during the remote Python internship at SkillMe.

**Track:** Python Internship

**Project:** PySentinel – Configurable System Monitor

**Verified Proof of Work:** [SkillMe Portfolio](https://www.skill-me-intern.in/portfolio.html?student_id=3418)

