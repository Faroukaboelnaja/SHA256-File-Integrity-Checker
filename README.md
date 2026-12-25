# SHA-256 File Integrity Checker

A beginner-friendly Python command-line tool that recursively hashes files, detects changes against a saved JSON baseline, and continuously watches a folder for additions, modifications, and deletions. It tracks files as relative paths, so the project keeps working if moved.

## Legal and ethical use

**Only monitor files, folders, and systems that you own or have explicit written permission to assess. Scanning or attacking systems you do not own or have permission to test may be illegal. This project is designed to monitor your own local test folder (`test_folder`) only.**

Do not use this project to access, scan, or monitor other people's data without authorization.

## What is a cryptographic hash?

A cryptographic hash function converts data of any size into a fixed-length string called a digest. SHA-256 produces a 256-bit (64-character hexadecimal) digest.

A tiny change to a file normally produces a completely different digest. This property makes hashes useful for checking file integrity. Hashing is one-way: it does not encrypt the file and cannot be used to recover its contents.

## Features

### Week 1 and Week 2 features

- SHA-256 hashing by default; optional SHA-1 educational demonstration.
- Reads files in binary mode (`rb`) in 4096-byte chunks.
- **Recursively scans** subfolders using `os.walk` and stores every file by its relative path (for example `subfolder/report.txt`).
- Saves baseline snapshots in `baseline.json` using JSON.
- Compares the current snapshot with the baseline and reports three separate categories: **ADDED**, **MODIFIED**, and **DELETED**, plus a count of unchanged files.
- Handles missing folders and unreadable files without an unhandled crash.
- Preserves the original `--save-baseline` and `--compare` flags for backward compatibility.

### Week 3 features

- **Continuous watch command** (`python main.py watch test_folder --interval 3`) that rescans the folder on a configurable interval and compares each snapshot with the previous one.
- Detects **ADDED**, **MODIFIED**, and **DELETED** files during monitoring using SHA-256.
- **Structured logging** with Python's built-in `logging` module to `filewatch.log`. Every change line includes a timestamp, event type, relative path, previous hash (when available), and current hash (when available).
- **Ignore configuration** via `.filewatchignore` using `fnmatch` patterns such as `*.tmp`, `*.log`, `.git`, `__pycache__`, and `*.pyc`. Ignored files and directories never trigger alerts.
- **Robust error handling** for permission errors, files disappearing during a scan, and locked or temporarily inaccessible files. Errors are logged without crashing the monitor, and inaccessible files are not incorrectly reported as deleted.
- **Colored terminal alerts**: green for ADDED, yellow for MODIFIED, and red for DELETED, using ANSI colors (no desktop notifications required).
- **Clean shutdown** with Ctrl+C: prints `Monitoring stopped.` without a Python traceback.
- Uses only Python's standard library at runtime.

## Requirements

- Python 3.8 or newer
- `pytest` for running the test suite (see `requirements.txt`)

## Installation

Open a terminal in the project folder.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The tool itself has no runtime third-party dependencies; `pytest` is only needed to run the tests.

## Project structure

```text
sha256-file-integrity-checker/
├── main.py
├── README.md
├── requirements.txt
├── .filewatchignore       # ignore patterns for watch mode
├── baseline.json          # generated baseline snapshot (ignored by git)
├── filewatch.log          # generated watch log (created when watch runs)
├── .gitignore
├── test_folder/
│   ├── demo.txt
│   ├── notes.txt
│   └── ... sample files
├── tests/
│   ├── test_main.py
│   └── test_watch.py
└── screenshots/
    └── Add your project screenshots here
```

## Commands

### 1. Create a baseline

```bash
python main.py baseline test_folder
```

This recursively scans `test_folder` (including nested subfolders) and writes the relative paths and SHA-256 hashes to `baseline.json`.

Example `baseline.json`:

```json
{
    "created_utc": "2026-12-24T12:20:53.743671+00:00",
    "folder": "test_folder",
    "algorithm": "sha256",
    "files": {
        "demo.txt": "966bd8d1...",
        "subfolder/report.txt": "4b14184e..."
    }
}
```

Use a different baseline file with `--baseline`:

```bash
python main.py baseline test_folder --baseline my_baseline.json
```

### 2. Check a folder against the baseline

```bash
python main.py check test_folder
```

The output lists changes in three separate sections:

```text
INTEGRITY CHECK
==============================================================================

ADDED (1)
------------------------------------------------------------------------------
  - subfolder/new_file.txt

MODIFIED (1)
------------------------------------------------------------------------------
  - demo.txt

DELETED (1)
------------------------------------------------------------------------------
  - old_notes.txt

UNCHANGED: 5 file(s)
Files scanned: 7
```

### 3. Watch a folder continuously

```bash
python main.py watch test_folder --interval 3
```

- `--interval SECONDS` sets how often the folder is scanned (default: `3`). Must be greater than 0.
- The initial scan sets the starting snapshot without alarming on existing files.
- Each later scan compares against the previous snapshot and prints colored alerts for **ADDED**, **MODIFIED**, and **DELETED** files.
- Monitoring continues after changes are detected.

Optional watch flags:

```bash
python main.py watch test_folder --interval 1 --config .filewatchignore --log-file filewatch.log
python main.py watch test_folder --interval 3 --no-color
```

Example terminal alert:

```text
[MODIFIED] demo.txt
  previous hash: 966bd8d1788b5ae7d00c2b4c31604a34cb1c27a4a987aeebba57e370ee5396ee
  current hash:  a32e63d1efbcaa7000a320303117b50d464435d5cfeff0b7e01c75d9d3bf6783
```

### 4. Stop monitoring

Press **Ctrl+C** in the terminal. The watch command stops cleanly and prints:

```text
Monitoring stopped.
```

No Python traceback is displayed.

### 5. Try the baseline and watch workflows

Baseline/check workflow:

1. `python main.py baseline test_folder`
2. Edit `test_folder/demo.txt`, add a file, or delete a file.
3. Run `python main.py check test_folder` and verify the ADDED / MODIFIED / DELETED sections.

Watch workflow:

1. Open one terminal and run `python main.py watch test_folder --interval 3`.
2. In another terminal or file explorer, add, edit, or delete a file in `test_folder`.
3. Watch for the colored alert in the terminal and check `filewatch.log`.
4. Press Ctrl+C to stop.

### 6. Optional SHA-1 demonstration

```bash
python main.py baseline test_folder --algorithm sha1 --baseline baseline_sha1.json
python main.py check test_folder --algorithm sha1 --baseline baseline_sha1.json
```

`--algorithm` and `--baseline` work with both `baseline` and `check`. Watch mode always uses SHA-256 for integrity checking.

### Legacy commands (still supported)

```bash
python main.py test_folder
python main.py test_folder --save-baseline
python main.py test_folder --compare
python main.py test_folder --algorithm sha1
```

## Ignore configuration (`.filewatchignore`)

Watch mode reads `.filewatchignore` from the current directory by default (use `--config PATH` to choose another file). Each non-empty line is an `fnmatch` pattern; lines starting with `#` are comments.

Example `.filewatchignore`:

```text
# Ignore temporary and log files
*.tmp
*.log

# Ignore directories by name
.git
__pycache__

# Ignore compiled Python files
*.pyc
```

Pattern behavior:

- Patterns without `/` match any file or directory name component (for example `.git` skips the whole `.git` directory, and `*.tmp` skips any `.tmp` file in any subfolder).
- Patterns with `/` match relative paths, such as `build/*.tmp` or `cache/`.
- Ignored files and directories are skipped entirely and never trigger alerts.
- `filewatch.log` is **not** ignored by broad patterns such as `*.log` unless you explicitly add a literal `filewatch.log` pattern to `.filewatchignore`.
- If `.filewatchignore` is missing, watch mode runs with no ignore patterns.

## Logging information

Watch mode uses Python's built-in `logging` module and writes to `filewatch.log` in the current directory by default (use `--log-file PATH` to change it). The log format is:

```text
YYYY-MM-DD HH:MM:SS | LEVEL | MESSAGE
```

Each detected change is logged as a structured line containing timestamp, event type, relative path, and hashes:

```text
2026-12-24 16:30:01 | INFO | CHANGE event=ADDED path=sub/new.txt previous_hash=N/A current_hash=5f2b...
2026-12-24 16:30:01 | INFO | CHANGE event=MODIFIED path=demo.txt previous_hash=966b... current_hash=a32e...
2026-12-24 16:30:01 | INFO | CHANGE event=DELETED path=old.txt previous_hash=7c1d... current_hash=N/A
```

Scan errors are also logged without stopping the monitor:

```text
2026-12-24 16:30:01 | ERROR | ERROR event=FILE_ERROR path=locked.txt error=ERROR: Access is denied
```

If a file is locked, inaccessible, or disappears during a scan, the error is logged and that file keeps its previous known hash for that cycle, so it is not falsely reported as deleted. Other accessible files continue to be monitored.

## Running the tests

Install the test dependency and run pytest from the project root:

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

The test suite uses pytest's `tmp_path` fixture and covers:

Week 1/Week 2 tests (`tests/test_main.py`):

- Unchanged files
- Added files
- Modified files
- Deleted files
- Nested subfolder scanning
- Relative paths in `baseline.json`
- SHA-1 educational support
- Missing folder error handling

Week 3 tests (`tests/test_watch.py`):

- Detecting a modified file
- Detecting an added file
- Detecting a deleted file
- Ignoring `*.tmp` files
- Ignoring `.git` directories
- Logging detected changes with timestamps and hashes
- Handling inaccessible and disappearing files without false deletions
- Stopping monitoring cleanly with Ctrl+C / `KeyboardInterrupt`
- Running the watch command end-to-end and detecting a change
- Protecting `filewatch.log` from broad `*.log` patterns
- Default ignore configuration patterns
- Distinct colored terminal alerts

## Verify with Windows

You can independently verify a file's SHA-256 digest using:

```powershell
certutil -hashfile .\test_folder\demo.txt SHA256
```

Compare the resulting digest with the one printed by this Python tool.

On Linux:

```bash
sha256sum test_folder/demo.txt
```

## Why SHA-256 instead of SHA-1?

SHA-256 is part of the SHA-2 family and is currently preferred for security-sensitive integrity checks. SHA-1 has known collision weaknesses and should not be selected for new security-sensitive designs. SHA-1 is included here only as an educational comparison.

## Limitations

- A baseline is only trustworthy if it is stored somewhere protected from unauthorized modification.
- A hash can show that file contents changed, but it does not explain who changed them or why.
- Unreadable files are reported as errors and are not stored in the baseline; permission-restricted subfolders may be skipped by `os.walk`.
- Watch mode polls the folder at the configured interval rather than using operating-system file events, so very brief changes between scans may not be observed.
- If an inaccessible file remains inaccessible indefinitely, it is logged as an error and not reported as deleted until it becomes visible as absent on a later scan.
- Colored alerts use ANSI escape codes; terminals that do not support ANSI colors may show raw escape codes, in which case use `--no-color`.
- SHA-1 mode is for demonstration only.

## Learning outcomes

By completing this project, you practice Python file handling, binary reading, chunk-based processing, `hashlib`, recursive directory traversal, JSON serialization, Python `logging`, ignore-pattern matching with `fnmatch`, terminal output formatting, exception handling, command-line argument parsing, automated testing with pytest, and basic file-integrity monitoring.
