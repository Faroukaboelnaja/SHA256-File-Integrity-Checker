# SHA-256 File Integrity Checker

A beginner-friendly Python command-line tool that recursively hashes files and detects changes by comparing a folder against a saved JSON baseline. It tracks files as relative paths, so the project keeps working if moved.

## Legal and ethical use

**Only monitor files, folders, and systems that you own or have explicit written permission to assess. Scanning or attacking systems you do not own or have permission to test may be illegal. This project is designed to monitor your own local test folder (`test_folder`) only.**

Do not use this project to access, scan, or monitor other people's data without authorization.

## What is a cryptographic hash?

A cryptographic hash function converts data of any size into a fixed-length string called a digest. SHA-256 produces a 256-bit (64-character hexadecimal) digest.

A tiny change to a file normally produces a completely different digest. This property makes hashes useful for checking file integrity. Hashing is one-way: it does not encrypt the file and cannot be used to recover its contents.

## Features

- SHA-256 hashing by default; optional SHA-1 educational demonstration.
- Reads files in binary mode (`rb`) in 4096-byte chunks.
- **Recursively scans** subfolders using `os.walk` and stores every file by its relative path (for example `subfolder/report.txt`).
- Saves baseline snapshots in `baseline.json` using JSON.
- Compares the current snapshot with the baseline and reports three separate categories: **ADDED**, **MODIFIED**, and **DELETED**, plus a count of unchanged files.
- Handles missing folders and unreadable files without an unhandled crash.
- Preserves the original `--save-baseline` and `--compare` flags for backward compatibility.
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
├── baseline.json          # generated baseline snapshot (ignored by git)
├── .gitignore
├── test_folder/
│   ├── demo.txt
│   ├── notes.txt
│   └── ... sample files
├── tests/
│   └── test_main.py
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

### 3. Try it with sample changes

1. Create the baseline: `python main.py baseline test_folder`
2. Edit `test_folder/demo.txt` and save it.
3. Add a new file inside `test_folder` (or a nested subfolder).
4. Delete another file.
5. Run `python main.py check test_folder` and verify that the file appears under ADDED, MODIFIED, or DELETED.

### 4. Optional SHA-1 demonstration

```bash
python main.py baseline test_folder --algorithm sha1 --baseline baseline_sha1.json
python main.py check test_folder --algorithm sha1 --baseline baseline_sha1.json
```

`--algorithm` and `--baseline` work with both `baseline` and `check`.

### Legacy commands (still supported)

```bash
python main.py test_folder
python main.py test_folder --save-baseline
python main.py test_folder --compare
python main.py test_folder --algorithm sha1
```

## Running the tests

Install the test dependency and run pytest from the project root:

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

The test suite uses pytest's `tmp_path` fixture and covers:

- Unchanged files
- Added files
- Modified files
- Deleted files
- Nested subfolder scanning
- Relative paths in `baseline.json`
- SHA-1 educational support
- Missing folder error handling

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
- SHA-1 mode is for demonstration only.

## Learning outcomes

By completing this project, you practice Python file handling, binary reading, chunk-based processing, `hashlib`, recursive directory traversal, JSON serialization, exception handling, command-line argument parsing, automated testing with pytest, and basic file-integrity monitoring.
