#!/usr/bin/env python3
"""
SHA-256 File Integrity Checker
Recursively hashes files in the folder explicitly supplied by the user.
Supports baseline snapshots, integrity checks, and continuous folder watching.
"""

import argparse
import fnmatch
import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from reporting import generate_report


CHUNK_SIZE = 4096
SUPPORTED_ALGORITHMS = ("sha256", "sha1")
DEFAULT_LOG_FILE = "filewatch.log"
DEFAULT_IGNORE_FILE = ".filewatchignore"
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

ANSI_COLORS = {
    "ADDED": "\033[92m",      # green
    "MODIFIED": "\033[93m",   # yellow
    "DELETED": "\033[91m",    # red
    "ERROR": "\033[91m",      # red
    "RESET": "\033[0m",
}


def hash_file(path, algorithm="sha256"):
    """Return the hexadecimal hash of a file, reading it in small binary chunks."""
    if algorithm not in SUPPORTED_ALGORITHMS:
        raise ValueError(f"Unsupported algorithm: {algorithm}")

    digest = hashlib.new(algorithm)
    with Path(path).open("rb") as file:
        while True:
            chunk = file.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def load_ignore_patterns(config_path=DEFAULT_IGNORE_FILE):
    """Load fnmatch patterns from an ignore file, one pattern per line."""
    path = Path(config_path)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError) as exc:
        print(f"[!] Could not read ignore config: {exc}")
        return []

    patterns = []
    for line in lines:
        pattern = line.strip()
        if not pattern or pattern.startswith("#"):
            continue
        patterns.append(pattern.replace("\\", "/"))
    return patterns


def _has_explicit_log_pattern(patterns):
    """Return True if a pattern literally names filewatch.log."""
    for pattern in patterns:
        normalized = pattern.strip().replace("\\", "/")
        while normalized.startswith("./"):
            normalized = normalized[2:]
        normalized = normalized.lstrip("/")
        if any(char in normalized for char in "*?["):
            continue
        if normalized == DEFAULT_LOG_FILE or normalized.endswith(
            "/" + DEFAULT_LOG_FILE
        ):
            return True
    return False


def is_ignored(relative_path, patterns, protect_log=False):
    """Return True if a relative path matches any ignore pattern.

    Patterns without a slash match any path component (file or directory name)
    or the whole relative path. Patterns with a slash match relative paths via
    fnmatch and also match directory prefixes. When protect_log is True,
    filewatch.log is ignored only if an ignore pattern explicitly names it.
    """
    rel_path = str(relative_path).replace("\\", "/").strip("/")
    while rel_path.startswith("./"):
        rel_path = rel_path[2:]

    if not rel_path or not patterns:
        return False

    if (
        protect_log
        and rel_path == DEFAULT_LOG_FILE
        and not _has_explicit_log_pattern(patterns)
    ):
        return False

    parts = [part for part in rel_path.split("/") if part]
    for raw_pattern in patterns:
        pattern = raw_pattern.strip().replace("\\", "/")
        while pattern.startswith("./"):
            pattern = pattern[2:]
        pattern = pattern.lstrip("/").rstrip("/")
        if not pattern:
            continue

        if "/" in pattern:
            if fnmatch.fnmatch(rel_path, pattern):
                return True
            if rel_path == pattern or rel_path.startswith(pattern + "/"):
                return True
        else:
            if fnmatch.fnmatch(rel_path, pattern):
                return True
            if any(fnmatch.fnmatch(part, pattern) for part in parts):
                return True

    return False


def _scan_folder_details(
    folder, algorithm="sha256", ignore_patterns=None, protect_log=False
):
    """Recursively hash files and return (results, directory_errors)."""
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    patterns = ignore_patterns or []
    results = {}
    directory_errors = []

    def on_walk_error(exc):
        filename = getattr(exc, "filename", None)
        rel_dir = "."
        if filename:
            try:
                rel_dir = Path(filename).resolve().relative_to(
                    folder.resolve()
                ).as_posix()
            except (ValueError, OSError):
                rel_dir = "."
        if rel_dir in ("", "."):
            rel_dir = "."
        directory_errors.append((rel_dir, exc))

    for root, dirs, files in os.walk(folder, onerror=on_walk_error):
        root_path = Path(root)
        rel_root = root_path.relative_to(folder).as_posix()
        if rel_root == ".":
            rel_root = ""

        kept_dirs = []
        for dirname in sorted(dirs):
            rel_dir = f"{rel_root}/{dirname}" if rel_root else dirname
            if is_ignored(rel_dir, patterns):
                continue
            kept_dirs.append(dirname)
        dirs[:] = kept_dirs

        for filename in sorted(files):
            rel_path = f"{rel_root}/{filename}" if rel_root else filename
            if is_ignored(rel_path, patterns, protect_log=protect_log):
                continue

            path = root_path / filename
            try:
                path.stat()
            except (OSError, PermissionError) as exc:
                results[rel_path] = {
                    "hash": None,
                    "status": f"ERROR: {exc}",
                }
                continue

            if not path.is_file():
                continue

            try:
                results[rel_path] = {
                    "hash": hash_file(path, algorithm),
                    "status": "OK",
                }
            except (OSError, PermissionError) as exc:
                results[rel_path] = {
                    "hash": None,
                    "status": f"ERROR: {exc}",
                }

    return dict(sorted(results.items())), directory_errors


def scan_folder(folder, algorithm="sha256", ignore_patterns=None, protect_log=False):
    """Recursively hash regular files inside folder; report unreadable files safely.

    Returns a dictionary keyed by POSIX-style relative paths, for example:
        {"notes.txt": {"hash": "...", "status": "OK"},
         "subfolder/report.txt": {"hash": "...", "status": "OK"}}
    """
    results, _ = _scan_folder_details(
        folder,
        algorithm=algorithm,
        ignore_patterns=ignore_patterns,
        protect_log=protect_log,
    )
    return results


def load_baseline(path):
    try:
        with Path(path).open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[!] Could not read baseline: {exc}")
        return None


def save_baseline(path, folder, algorithm, results):
    data = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "folder": Path(folder).as_posix(),
        "algorithm": algorithm,
        "files": {
            name: item["hash"]
            for name, item in results.items()
            if item["hash"] is not None
        },
    }
    with Path(path).open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)
    print(f"[+] Baseline saved to: {Path(path).as_posix()} "
          f"({len(data['files'])} file(s))")


def compare_snapshots(previous, current):
    """Compare two {relative_path: hash} dictionaries.

    Returns sorted lists in four categories: added, modified, deleted, unchanged.
    """
    previous = previous or {}
    current = current or {}

    previous_names = set(previous)
    current_names = set(current)
    common_names = previous_names & current_names

    return {
        "added": sorted(current_names - previous_names),
        "modified": sorted(
            name for name in common_names if previous[name] != current[name]
        ),
        "deleted": sorted(previous_names - current_names),
        "unchanged": sorted(
            name for name in common_names if previous[name] == current[name]
        ),
    }


def print_results(results, previous=None):
    print("\nFILE INTEGRITY SCAN")
    print("=" * 78)
    if not results:
        print("No files found in the selected folder.")
    else:
        for name, item in results.items():
            current_hash = item["hash"]
            if current_hash is None:
                print(f"[ERROR] {name}: {item['status']}")
                continue

            state = ""
            if previous is not None:
                old_hash = previous.get(name)
                if old_hash is None:
                    state = " [NEW FILE]"
                elif old_hash != current_hash:
                    state = " [CHANGED]"
                else:
                    state = " [UNCHANGED]"
            print(f"{name}{state}")
            print(f"  {current_hash}")

        if previous is not None:
            current_names = set(results)
            for old_name in sorted(set(previous) - current_names):
                print(f"{old_name} [MISSING / REMOVED]")


def print_comparison(results, changes):
    print("\nINTEGRITY CHECK")
    print("=" * 78)

    for name, item in results.items():
        if item["hash"] is None:
            print(f"[ERROR] {name}: {item['status']}")

    def print_section(title, paths):
        print(f"\n{title} ({len(paths)})")
        print("-" * 78)
        if not paths:
            print("  (none)")
        else:
            for path in paths:
                print(f"  - {path}")

    print_section("ADDED", changes["added"])
    print_section("MODIFIED", changes["modified"])
    print_section("DELETED", changes["deleted"])

    print(f"\nUNCHANGED: {len(changes['unchanged'])} file(s)")
    print(f"Files scanned: {len(results)}")


def configure_logger(log_path=DEFAULT_LOG_FILE, logger_name="filewatch"):
    """Create/configure the file logger used by the watch command."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    try:
        handler = logging.FileHandler(log_path, encoding="utf-8")
    except OSError as exc:
        print(f"[!] Could not open log file {Path(log_path).as_posix()}: {exc}")
        handler = logging.NullHandler()

    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))
    logger.addHandler(handler)
    return logger


def close_logger(logger):
    """Remove and close handlers created for the watch logger."""
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        try:
            handler.close()
        except OSError:
            pass


def format_alert(
    event_type, relative_path, previous_hash=None, current_hash=None, color=True
):
    """Format a colored terminal alert for a detected file change."""
    lines = [f"[{event_type}] {relative_path}"]
    if previous_hash:
        lines.append(f"  previous hash: {previous_hash}")
    if current_hash:
        lines.append(f"  current hash:  {current_hash}")
    text = "\n".join(lines)

    if color:
        color_code = ANSI_COLORS.get(event_type, "")
        if color_code:
            return f"{color_code}{text}{ANSI_COLORS['RESET']}"
    return text


def log_and_alert_change(
    logger, event_type, relative_path, previous_hash, current_hash, color=True
):
    logger.info(
        "CHANGE event=%s path=%s previous_hash=%s current_hash=%s",
        event_type,
        relative_path,
        previous_hash if previous_hash else "N/A",
        current_hash if current_hash else "N/A",
    )
    print(
        format_alert(
            event_type,
            relative_path,
            previous_hash=previous_hash,
            current_hash=current_hash,
            color=color,
        ),
        flush=True,
    )


def log_error(logger, relative_path, message, color=True):
    logger.error(
        "ERROR event=FILE_ERROR path=%s error=%s", relative_path, message
    )
    text = f"[ERROR] {relative_path}: {message}"
    if color:
        print(f"{ANSI_COLORS['ERROR']}{text}{ANSI_COLORS['RESET']}", flush=True)
    else:
        print(text, flush=True)


def build_initial_snapshot(folder, ignore_patterns, logger, color=True):
    """Take the initial watch snapshot without emitting change alerts."""
    results, directory_errors = _scan_folder_details(
        folder, "sha256", ignore_patterns, protect_log=True
    )

    for rel_dir, exc in directory_errors:
        log_error(logger, rel_dir, str(exc), color=color)

    snapshot = {}
    for path, item in results.items():
        if item["hash"] is None:
            log_error(logger, path, item["status"], color=color)
        else:
            snapshot[path] = item["hash"]

    return snapshot, directory_errors


def run_watch_cycle(folder, previous, ignore_patterns, logger, color=True):
    """Scan once and report changes relative to previous snapshot.

    Inaccessible or disappearing files keep their previous known hash for this
    cycle so they are not incorrectly reported as deleted. Errors are logged
    and monitoring continues.
    """
    previous = previous or {}

    try:
        results, directory_errors = _scan_folder_details(
            folder, "sha256", ignore_patterns, protect_log=True
        )
    except (FileNotFoundError, NotADirectoryError, PermissionError, OSError) as exc:
        log_error(logger, ".", str(exc), color=color)
        return dict(previous), []

    for rel_dir, exc in directory_errors:
        log_error(logger, rel_dir, str(exc), color=color)

    current_hashes = {}
    inaccessible_files = set()
    for path, item in results.items():
        if item["hash"] is None:
            inaccessible_files.add(path)
            log_error(logger, path, item["status"], color=color)
        else:
            current_hashes[path] = item["hash"]

    for path in inaccessible_files:
        if path in previous:
            current_hashes[path] = previous[path]

    for rel_dir, _exc in directory_errors:
        prefix = "" if rel_dir in ("", ".") else rel_dir.rstrip("/") + "/"
        for path, old_hash in previous.items():
            if prefix == "" or path.startswith(prefix):
                current_hashes[path] = old_hash

    changes = compare_snapshots(previous, current_hashes)
    events = []

    for path in changes["added"]:
        events.append({
            "event": "ADDED",
            "path": path,
            "previous_hash": None,
            "current_hash": current_hashes[path],
        })
    for path in changes["modified"]:
        events.append({
            "event": "MODIFIED",
            "path": path,
            "previous_hash": previous[path],
            "current_hash": current_hashes[path],
        })
    for path in changes["deleted"]:
        events.append({
            "event": "DELETED",
            "path": path,
            "previous_hash": previous[path],
            "current_hash": None,
        })

    for event in events:
        log_and_alert_change(
            logger,
            event["event"],
            event["path"],
            event["previous_hash"],
            event["current_hash"],
            color=color,
        )

    return dict(sorted(current_hashes.items())), events


def watch_folder(
    folder,
    interval=3.0,
    config_path=DEFAULT_IGNORE_FILE,
    log_path=DEFAULT_LOG_FILE,
    logger=None,
    color=True,
):
    """Continuously monitor folder every interval seconds until Ctrl+C."""
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    patterns = load_ignore_patterns(config_path)
    owns_logger = logger is None
    if logger is None:
        logger = configure_logger(log_path)

    print(f"\nWatching: {folder.as_posix()}", flush=True)
    print("Algorithm: SHA256", flush=True)
    print(f"Interval: {interval} second(s)", flush=True)
    print(f"Log file: {Path(log_path).as_posix()}", flush=True)
    print(
        f"Ignore config: {Path(config_path).as_posix()} "
        f"({len(patterns)} pattern(s))",
        flush=True,
    )
    print("Press Ctrl+C to stop monitoring.\n", flush=True)

    try:
        try:
            previous, _ = build_initial_snapshot(
                folder, patterns, logger, color=color
            )
        except (FileNotFoundError, NotADirectoryError, PermissionError, OSError) as exc:
            log_error(logger, ".", f"Scan could not start: {exc}", color=color)
            return 1

        while True:
            time.sleep(interval)
            previous, _ = run_watch_cycle(
                folder, previous, patterns, logger, color=color
            )
    except KeyboardInterrupt:
        print("\nMonitoring stopped.", flush=True)
        return 0
    finally:
        if owns_logger:
            close_logger(logger)


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--algorithm", choices=SUPPORTED_ALGORITHMS, default=argparse.SUPPRESS,
        help="Hash algorithm (default: sha256)"
    )
    common.add_argument(
        "--baseline", default=argparse.SUPPRESS,
        help="Baseline JSON path (default: baseline.json)"
    )
    common.add_argument(
        "--save-baseline", action="store_true", default=argparse.SUPPRESS,
        help="Save current hashes to baseline.json (legacy flag)"
    )
    common.add_argument(
        "--compare", action="store_true", default=argparse.SUPPRESS,
        help="Compare current hashes with baseline.json (legacy flag)"
    )

    parser = argparse.ArgumentParser(
        description="Calculate file hashes and detect changes in your own test folder."
    )
    parser.add_argument(
        "--algorithm", choices=SUPPORTED_ALGORITHMS, default="sha256",
        help="Hash algorithm (default: sha256)"
    )
    parser.add_argument(
        "--baseline", default="baseline.json",
        help="Baseline JSON path (default: baseline.json)"
    )
    parser.add_argument(
        "--save-baseline", action="store_true",
        help="Save current hashes to baseline.json (legacy flag)"
    )
    parser.add_argument(
        "--compare", action="store_true",
        help="Compare current hashes with baseline.json (legacy flag)"
    )

    subparsers = parser.add_subparsers(dest="command")
    for name, help_text in (
        ("baseline", "Recursively scan a folder and save hashes to baseline.json"),
        ("check", "Recursively scan a folder and compare it with baseline.json"),
        ("scan", "Recursively scan a folder without comparing (legacy mode)"),
    ):
        subparser = subparsers.add_parser(name, parents=[common], help=help_text)
        subparser.add_argument(
            "folder", nargs="?", default="test_folder",
            help="Folder to scan recursively (default: ./test_folder)"
        )

    watch_parser = subparsers.add_parser(
        "watch", help="Continuously monitor a folder for file changes"
    )
    watch_parser.add_argument(
        "folder", nargs="?", default="test_folder",
        help="Folder to watch recursively (default: ./test_folder)"
    )
    watch_parser.add_argument(
        "--interval", type=float, default=3.0,
        help="Seconds between scans (default: 3)"
    )
    watch_parser.add_argument(
        "--config", default=DEFAULT_IGNORE_FILE,
        help="Ignore pattern file (default: .filewatchignore)"
    )
    watch_parser.add_argument(
        "--log-file", default=DEFAULT_LOG_FILE,
        help="Log file path (default: filewatch.log)"
    )
    watch_parser.add_argument(
        "--no-color", action="store_true",
        help="Disable colored terminal alerts"
    )

    report_parser = subparsers.add_parser(
        "report", help="Generate an HTML security report from filewatch.log"
    )
    report_parser.add_argument(
        "--log-file", default=DEFAULT_LOG_FILE,
        help="Log file to parse (default: filewatch.log)"
    )
    report_parser.add_argument(
        "--output", default="integrity_report.html",
        help="HTML report output path (default: integrity_report.html)"
    )
    report_parser.add_argument(
        "--limit", type=int, default=100,
        help="Maximum recent change events to include (default: 100)"
    )

    return parser


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    else:
        argv = list(argv)

    parser = build_parser()
    commands = {"baseline", "check", "scan", "watch", "report"}
    if not argv:
        argv = ["scan"]
    elif argv[0] in ("-h", "--help"):
        parser.parse_args(argv)
        return 0
    elif argv[0] not in commands:
        # Preserve the old interface: `python main.py test_folder --compare`
        argv.insert(0, "scan")

    args = parser.parse_args(argv)
    command = args.command or "scan"

    if command == "report":
        if args.limit <= 0:
            print("[!] Limit must be greater than 0.")
            return 2
        try:
            output_path = generate_report(
                args.log_file,
                args.output,
                recent_limit=args.limit,
            )
        except OSError as exc:
            print(f"[!] Could not generate report: {exc}")
            return 1
        print(f"[+] Integrity report saved to: {output_path.as_posix()}")
        return 0

    if command == "watch":
        if args.interval <= 0:
            print("[!] Interval must be greater than 0.")
            return 2
        try:
            return watch_folder(
                args.folder,
                interval=args.interval,
                config_path=args.config,
                log_path=args.log_file,
                color=not args.no_color,
            )
        except KeyboardInterrupt:
            print("\nMonitoring stopped.")
            return 0
        except (FileNotFoundError, NotADirectoryError, PermissionError, OSError) as exc:
            print(f"[!] Watch could not start: {exc}")
            return 1

    try:
        results = scan_folder(args.folder, args.algorithm)
    except (FileNotFoundError, NotADirectoryError, PermissionError, OSError) as exc:
        print(f"[!] Scan could not start: {exc}")
        return 1

    print(f"\nFolder: {Path(args.folder).as_posix()}")
    print(f"Algorithm: {args.algorithm.upper()}")

    if command == "baseline":
        try:
            save_baseline(args.baseline, args.folder, args.algorithm, results)
        except OSError as exc:
            print(f"[!] Could not save baseline: {exc}")
            return 1
        print("\n[+] Baseline creation completed.")
        return 0

    if command == "check":
        baseline = load_baseline(args.baseline)
        if baseline is None:
            print("[!] No valid baseline found. Run 'python main.py baseline "
                  f"{Path(args.folder).as_posix()}' first.")
            return 1
        if baseline.get("algorithm") != args.algorithm:
            print("[!] Baseline algorithm differs. Save a new baseline or use "
                  "the matching algorithm.")
            return 1

        previous = baseline.get("files", {})
        current_hashes = {
            name: item["hash"]
            for name, item in results.items()
            if item["hash"] is not None
        }
        changes = compare_snapshots(previous, current_hashes)
        print_comparison(results, changes)
        print("\n[+] Check completed.")
        return 0

    # Legacy scan mode, including --save-baseline and --compare flags.
    previous = None
    if args.compare:
        baseline = load_baseline(args.baseline)
        if baseline is None:
            print("[!] No valid baseline found. Run with --save-baseline first.")
        elif baseline.get("algorithm") != args.algorithm:
            print("[!] Baseline algorithm differs. Save a new baseline or use "
                  "the matching algorithm.")
        else:
            previous = baseline.get("files", {})

    print_results(results, previous)

    if args.save_baseline:
        try:
            save_baseline(args.baseline, args.folder, args.algorithm, results)
        except OSError as exc:
            print(f"[!] Could not save baseline: {exc}")
            return 1

    print("\n[+] Scan completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
