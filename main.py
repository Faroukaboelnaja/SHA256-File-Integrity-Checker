#!/usr/bin/env python3
"""
SHA-256 File Integrity Checker
Scans only the folder explicitly supplied by the user.
"""

import argparse
import hashlib
import json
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
    """Hash regular files directly inside folder; report unreadable files safely."""
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    results = {}
    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        try:
            results[path.name] = {"hash": hash_file(path, algorithm), "status": "OK"}
        except (OSError, PermissionError) as exc:
            results[path.name] = {"hash": None, "status": f"ERROR: {exc}"}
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
        "folder": str(Path(folder).resolve()),
        "algorithm": algorithm,
        "files": {
            name: item["hash"]
            for name, item in results.items()
            if item["hash"] is not None
        },
    }
    with Path(path).open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)
    print(f"[+] Baseline saved to: {path}")


def print_results(results, previous=None):
    print("\nFILE INTEGRITY SCAN")
    print("=" * 78)
    if not results:
        print("No files found in the selected folder.")
        return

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


def main():
    parser = argparse.ArgumentParser(
        description="Calculate file hashes and detect changes in your own test folder."
    )
    parser.add_argument(
        "folder", nargs="?", default="test_folder",
        help="Folder to scan (default: ./test_folder)"
    )
    parser.add_argument(
        "--algorithm", choices=SUPPORTED_ALGORITHMS, default="sha256",
        help="Hash algorithm (default: sha256)"
    )
    parser.add_argument(
        "--save-baseline", action="store_true",
        help="Save current hashes to baseline.json"
    )
    parser.add_argument(
        "--compare", action="store_true",
        help="Compare current hashes with baseline.json"
    )
    parser.add_argument(
        "--baseline", default="baseline.json",
        help="Baseline JSON path (default: baseline.json)"
    )
    args = parser.parse_args()

    try:
        results = scan_folder(args.folder, args.algorithm)
    except (FileNotFoundError, NotADirectoryError, PermissionError, OSError) as exc:
        print(f"[!] Scan could not start: {exc}")
        return 1

    previous = None
    if args.compare:
        baseline = load_baseline(args.baseline)
        if baseline is None:
            print("[!] No valid baseline found. Run with --save-baseline first.")
        elif baseline.get("algorithm") != args.algorithm:
            print("[!] Baseline algorithm differs. Save a new baseline or use the matching algorithm.")
        else:
            previous = baseline.get("files", {})

    print(f"\nFolder: {Path(args.folder).resolve()}")
    print(f"Algorithm: {args.algorithm.upper()}")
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
