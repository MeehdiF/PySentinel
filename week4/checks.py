import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
import time

MIB = 1024 * 1024
UNITS = ("B", "KB", "MB", "GB", "TB", "PB")


def format_size(size_bytes):
    val = float(size_bytes)
    for unit in UNITS:
        if val < 1024 or unit == "PB":
            return f"{val:.2f} {unit}"
        val /= 1024
    return f"{val:.2f} PB"


def create_result(name, status, detail, operational_error=False):
    if status not in {"OK", "WARN", "FAIL"}:
        raise ValueError(f"Invalid monitoring status: {status}")
    return {
        "name": name,
        "status": status,
        "detail": detail,
        "operational_error": operational_error,
    }


def validate_thresholds(warn, fail):
    if warn < 0 or fail < 0:
        raise ValueError("Thresholds cannot be negative.")
    if fail <= warn:
        raise ValueError(
            "The failure threshold must be greater than the warning threshold."
        )


def walk_files(folder, errors):
    # Skip symlinks to avoid loops and double-counting files.
    for root, dirs, files in os.walk(
        folder,
        onerror=lambda err: errors.append(str(err)),
        followlinks=False,
    ):
        kept = []
        for d in dirs:
            if not (Path(root) / d).is_symlink():
                kept.append(d)
        dirs[:] = kept

        for name in files:
            path = Path(root) / name
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                st = path.stat()
            except OSError as err:
                errors.append(f"{path}: {err}")
                continue
            yield path, st


def _add_err_lines(lines, errs, limit=3, more=False):
    if not errs:
        return
    lines.append(f"Scanning issues: {len(errs)}")
    for e in errs[:limit]:
        lines.append(f"  - {e}")
    if more and len(errs) > limit:
        lines.append(f"  - And {len(errs) - limit} additional issue(s).")


class Check(ABC):
    def __init__(self, name):
        self.name = name

    @abstractmethod
    def run(self):
        raise NotImplementedError


class DiskSpaceCheck(Check):
    def __init__(self, path, warn_below_percent, fail_below_percent):
        super().__init__("Disk Space")
        if not 0 <= fail_below_percent < warn_below_percent <= 100:
            raise ValueError(
                "Disk thresholds must satisfy 0 <= failure < warning <= 100."
            )
        self.path = Path(path)
        self.warn_below_percent = warn_below_percent
        self.fail_below_percent = fail_below_percent

    def run(self):
        try:
            if not self.path.exists():
                raise FileNotFoundError(f"Path does not exist: {self.path}")
            if not self.path.is_dir():
                raise NotADirectoryError(
                    f"Disk monitoring path is not a directory: {self.path}"
                )

            usage = shutil.disk_usage(self.path)
            if usage.total <= 0:
                raise OSError("The disk reported an invalid total capacity.")

            free_pct = (usage.free / usage.total) * 100
            if free_pct <= self.fail_below_percent:
                status = "FAIL"
            elif free_pct <= self.warn_below_percent:
                status = "WARN"
            else:
                status = "OK"

            detail = (
                f"Location: {self.path} | "
                f"Free: {free_pct:.1f}% | "
                f"Total: {format_size(usage.total)} | "
                f"Used: {format_size(usage.used)} | "
                f"Available: {format_size(usage.free)}"
            )
            return create_result(self.name, status, detail)
        except (OSError, ValueError) as err:
            return create_result(
                self.name,
                "FAIL",
                f"Unable to check disk space: {err}",
                operational_error=True,
            )


class FolderSizeCheck(Check):
    def __init__(self, folders, warn_above_mb, fail_above_mb):
        super().__init__("Folder Size")
        validate_thresholds(warn_above_mb, fail_above_mb)
        self.folders = [Path(f) for f in folders]
        self.warn_bytes = warn_above_mb * MIB
        self.fail_bytes = fail_above_mb * MIB

    @staticmethod
    def get_folder_size(folder):
        errors = []
        if not folder.exists():
            return 0, [f"Folder does not exist: {folder}"]
        if not folder.is_dir():
            return 0, [f"Not a directory: {folder}"]

        total = 0
        for _, st in walk_files(folder, errors):
            total += st.st_size
        return total, errors

    def run(self):
        if not self.folders:
            return create_result(
                self.name,
                "FAIL",
                "No folders have been configured.",
                operational_error=True,
            )

        status = "OK"
        lines = []
        had_errors = False

        for folder in self.folders:
            size, errs = self.get_folder_size(folder)
            if size > self.fail_bytes:
                folder_status = "FAIL"
                status = "FAIL"
            elif size > self.warn_bytes:
                folder_status = "WARN"
                if status == "OK":
                    status = "WARN"
            else:
                folder_status = "OK"

            if errs:
                folder_status = "FAIL"
                status = "FAIL"
                had_errors = True

            lines.append(f"{folder}: {format_size(size)} [{folder_status}]")
            _add_err_lines(lines, errs, more=True)

        if had_errors:
            status = "FAIL"
        return create_result(
            self.name,
            status,
            "\n".join(lines),
            operational_error=had_errors,
        )


class LargeFileCheck(Check):
    def __init__(self, folders, warn_above_mb, fail_above_mb):
        super().__init__("Large Files")
        validate_thresholds(warn_above_mb, fail_above_mb)
        self.folders = [Path(f) for f in folders]
        self.warn_bytes = warn_above_mb * MIB
        self.fail_bytes = fail_above_mb * MIB

    def run(self):
        if not self.folders:
            return create_result(
                self.name,
                "FAIL",
                "No folders have been configured.",
                operational_error=True,
            )

        seen = {}
        errors = []

        for folder in self.folders:
            if not folder.exists():
                errors.append(f"Folder does not exist: {folder}")
                continue
            if not folder.is_dir():
                errors.append(f"Not a directory: {folder}")
                continue

            for path, st in walk_files(folder, errors):
                if st.st_size <= self.warn_bytes:
                    continue
                # resolve() can be slow on network shares
                key = os.path.normcase(str(path.resolve()))
                seen[key] = (path, st.st_size)

        def by_size(item):
            return item[1]

        files = sorted(seen.values(), key=by_size, reverse=True)
        critical = []
        warnings = []
        for item in files:
            if item[1] > self.fail_bytes:
                critical.append(item)
            else:
                warnings.append(item)

        if critical or errors:
            status = "FAIL"
        elif warnings:
            status = "WARN"
        else:
            status = "OK"

        if not files:
            lines = ["No files exceed the warning threshold."]
        else:
            lines = [
                f"Found {len(files)} file(s) exceeding the warning threshold.",
                f"Critical files: {len(critical)}",
                f"Warning-level files: {len(warnings)}",
                "Largest files:",
            ]
            for path, size in files[:10]:
                level = "FAIL" if size > self.fail_bytes else "WARN"
                lines.append(f"  [{level}] {path} - {format_size(size)}")
            if len(files) > 10:
                lines.append(f"  And {len(files) - 10} additional file(s).")

        # print("DEBUG large files:", len(files), len(errors))
        _add_err_lines(lines, errors, more=False)

        return create_result(
            self.name,
            status,
            "\n".join(lines),
            operational_error=bool(errors),
        )


class FileAgeCheck(Check):
    def __init__(self, folder, max_age_days=7):
        super().__init__("Backup File Age")
        if max_age_days <= 0:
            raise ValueError("max_age_days must be greater than zero.")
        self.folder = Path(folder)
        self.max_age_days = max_age_days

    def run(self):
        if not self.folder.exists():
            return create_result(
                self.name,
                "FAIL",
                f"Backup folder does not exist: {self.folder}",
                operational_error=True,
            )
        if not self.folder.is_dir():
            return create_result(
                self.name,
                "FAIL",
                f"Backup path is not a directory: {self.folder}",
                operational_error=True,
            )

        latest_file = None
        latest_mtime = None
        errors = []

        for path, st in walk_files(self.folder, errors):
            if latest_mtime is None or st.st_mtime > latest_mtime:
                latest_mtime = st.st_mtime
                latest_file = path

        if latest_file is None:
            detail = "No accessible backup files were found."
            if errors:
                detail += f" Scanning issues: {len(errors)}."
            return create_result(
                self.name,
                "WARN" if not errors else "FAIL",
                detail,
                operational_error=bool(errors),
            )

        age_days = max(0.0, (time.time() - latest_mtime) / 86400)
        if errors:
            status = "FAIL"
        elif age_days > self.max_age_days:
            status = "WARN"
        else:
            status = "OK"
        detail = (
            f"Latest file: {latest_file.name} | "
            f"Age: {age_days:.2f} days | "
            f"Maximum allowed: {self.max_age_days:g} days"
        )
        if errors:
            detail += f"\nScanning issues: {len(errors)}"

        return create_result(
            self.name,
            status,
            detail,
            operational_error=bool(errors),
        )
