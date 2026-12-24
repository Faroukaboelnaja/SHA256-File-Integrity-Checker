#!/usr/bin/env python3
"""
SHA-256 File Integrity Checker
Recursively hashes files in the folder explicitly supplied by the user.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


CHUNK_SIZE = 4096
SUPPORTED_ALGORITHMS = ("sha256", "sha1")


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


def scan_folder(folder, algorithm="sha256"):
    """Recursively hash regular files inside folder; report unreadable files safely.

    Returns a dictionary keyed by POSIX-style relative paths, for example:
        {"notes.txt": {"hash": "...", "status": "OK"},
         "subfolder/report.txt": {"hash": "...", "status": "OK"}}
    """
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    results = {}
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        files.sort()
        for filename in files:
            path = Path(root) / filename
            if not path.is_file():
                continue

            relative_path = path.relative_to(folder).as_posix()
            try:
                results[relative_path] = {
                    "hash": hash_file(path, algorithm),
                    "status": "OK",
                }
            except (OSError, PermissionError) as exc:
                results[relative_path] = {
                    "hash": None,
                    "status": f"ERROR: {exc}",
                }

    return dict(sorted(results.items()))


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

    return parser


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    else:
        argv = list(argv)

    parser = build_parser()
    commands = {"baseline", "check", "scan"}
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
