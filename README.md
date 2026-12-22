

# PySentinel – System Health Snapshot

This is a small Python project I made to practice working with files, folders, and basic system information.

The program checks disk space and scans a folder to show its total size and the largest files inside it. It also saves a short summary each time the program runs.

## What it does

- Shows total, used, and free disk space.
- Calculates the size of a folder.
- Finds the 5 largest files in that folder.
- Displays file sizes in a readable format (KB, MB, GB).
- Saves a summary in `health_log.txt`.
- Handles invalid folder paths and files it cannot access.

## How to run

You only need Python 3. No extra packages are required.

Run the program from your terminal:

```bash
python3 monitor.py
```

When it asks for a folder path, enter the path you want to check. You can also press Enter to use the current folder.

## Built with

- Python 3
- os
- shutil
- datetime


Internship
This project was built during the remote Python internship at SkillMe. Each weekly milestone was reviewed and approved by the SkillMe team.

SkillMe
Python internship

Verified Proof of Work: www.skill-me-intern.in/portfolio.html?student_id=3418