# SHA-256 File Integrity Checker

A Python file-integrity monitoring toolkit for learning and practical SOC-style workflows. It recursively hashes files with SHA-256, compares snapshots against a saved JSON baseline, continuously watches a folder for changes, parses the structured change log, renders a Streamlit security dashboard, and generates a professional HTML security report.

Files are tracked as relative paths so the project keeps working if moved.

## Overview

The project is organized around a simple detection pipeline:

1. **Baseline** — recursively hash a folder and save relative paths and hashes to `baseline.json`.
2. **Check** — compare the current folder state with the baseline and report ADDED, MODIFIED, and DELETED files.
3. **Watch** — continuously scan a folder, compare against the previous snapshot, print colored terminal alerts, and write structured change events to `filewatch.log`.
4. **Analyze** — parse `filewatch.log` into structured events, view them in the Streamlit dashboard, and generate `integrity_report.html`.

## Legal and ethical use statement

**Only monitor files, folders, and systems that you own or have explicit written permission to assess. Scanning or attacking systems you do not own or have permission to test may be illegal. This project is designed to monitor your own local test folder (`test_folder`) only.**

Do not use this project to access, scan, or monitor other people's data without authorization. File integrity monitoring can reveal sensitive file names and hashes; handle logs and reports according to your organization's data-handling and privacy policies.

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

### Week 4 features

- **Change history parser** (`history.py`) for `filewatch.log` that extracts timestamp, event type, relative path, previous hash, and current hash into structured event dictionaries. Malformed, blank, and non-change lines are skipped gracefully; missing or unreadable logs return an empty history.
- **Streamlit security dashboard** (`dashboard.py`) with a dark SOC-inspired design, green/red LED-style accents, summary metric cards, recent changes table, timeline chart, event-type filtering, refresh button, and graceful handling of missing or empty logs.
- **HTML security report generation** via `python main.py report`, saved as `integrity_report.html` with generation timestamp, event counts, recent change history, relative file paths, and available hashes.
- **Security limitations and SOC context** documented below, including practical mitigations.
- **Expanded automated tests** covering parsing, malformed entries, event counting, empty logs, report generation, HTML content, escaping, CLI report command, and dashboard data preparation.

## Requirements

- Python 3.8 or newer
- `pytest` for running the test suite
- `streamlit` for the dashboard (the CLI and report generator use only the Python standard library)

See `requirements.txt` for the tested dependency ranges.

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

If you only need the CLI and report generator, you can skip Streamlit, but installing `requirements.txt` is recommended so the dashboard and tests work.

## Project structure

```text
sha256-file-integrity-checker/
├── main.py
├── history.py             # filewatch.log parser and event counting
├── reporting.py           # HTML security report renderer
├── dashboard.py           # Streamlit SOC-style dashboard
├── README.md
├── requirements.txt
├── .filewatchignore       # ignore patterns for watch mode
├── baseline.json          # generated baseline snapshot (ignored by git)
├── filewatch.log          # generated watch log (ignored by git)
├── integrity_report.html  # generated HTML report
├── .gitignore
├── test_folder/
│   ├── demo.txt
│   ├── notes.txt
│   └── ... sample files
├── tests/
│   ├── test_main.py
│   ├── test_watch.py
│   └── test_week4.py
└── screenshots/
    └── Add your project screenshots here
```

## CLI commands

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

### 5. Generate an HTML security report

```bash
python main.py report
```

This parses `filewatch.log` and writes `integrity_report.html` in the current directory. The report includes:

- Report generation timestamp (UTC)
- Log source path
- Total, ADDED, MODIFIED, and DELETED event counts
- Recent change history table
- Relative file paths
- Previous and current hashes when available (`N/A` otherwise)
- A clear message when the log is missing or contains no valid events

Optional report flags:

```bash
python main.py report --log-file filewatch.log --output integrity_report.html
python main.py report --log-file my_watch.log --output reports/week4_report.html --limit 50
```

`--limit` controls the maximum number of recent events included (default: `100`). The report is self-contained HTML with inline CSS and no external assets.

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

## Streamlit security dashboard

Start the dashboard from the project folder:

```bash
python -m streamlit run dashboard.py
```

Using `python -m streamlit` avoids PATH issues if the Streamlit script directory is not on your PATH. If `streamlit` is on PATH, `streamlit run dashboard.py` works too.

Optional headless/custom-port startup:

```bash
python -m streamlit run dashboard.py --server.headless true --server.port 8501
```

Dashboard features:

- Project title: **SHA256 File Integrity Monitor**
- Dark cybersecurity/SOC-inspired theme with green and red LED-style accents
- Summary metric cards: **Total Events**, **Added Files**, **Modified Files**, **Deleted Files**
- **Recent Changes** table with timestamp, event, relative file path, previous hash, and current hash
- **Timeline** bar chart showing file changes over time (grouped per minute)
- **Event type filter** in the sidebar: All, ADDED, MODIFIED, DELETED
- **Refresh data** button to reload `filewatch.log`
- Configurable log file path in the sidebar
- Graceful warnings when `filewatch.log` is missing or contains no valid events

The dashboard only reads `filewatch.log`; it does not modify the monitoring workflow or log file. Run `python main.py watch test_folder --interval 3` in another terminal to generate live events, then refresh the dashboard.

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

The parser in `history.py` reads this format into structured event dictionaries and skips malformed, blank, and error lines safely. The dashboard and HTML report both use this parser.

## Screenshots

Save evidence screenshots in the `screenshots/` folder before publishing or presenting the project. Suggested screenshots:

- `01-project-files.png` — project structure
- `02-baseline-check.png` — baseline and check output
- `03-watch-alerts.png` — colored watch alerts for ADDED / MODIFIED / DELETED
- `04-filewatch-log.png` — structured `filewatch.log` entries
- `05-dashboard.png` — Streamlit SOC dashboard with metric cards and timeline
- `06-integrity-report.png` — generated `integrity_report.html`
- `07-tests-passing.png` — `python -m pytest -v` output
- `08-certutil-verification.png` — independent SHA-256 verification

## Running the tests

Install dependencies and run pytest from the project root:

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

Week 4 tests (`tests/test_week4.py`):

- Parsing valid log entries (including paths with spaces)
- Handling malformed, blank, error, and invalid-timestamp log entries
- Counting events by type
- Empty and missing log files
- Report generation
- HTML report content and event counts
- HTML escaping of untrusted log content
- CLI `report` command
- Dashboard data preparation, filtering, timeline buckets, and recent rows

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

## Limitations and mitigations

### 1. An attacker who can modify both monitored files and the baseline may hide changes

If an attacker has write access to the monitored files, `baseline.json`, and `filewatch.log`, they can alter a file and then update the baseline or delete log entries so the change appears legitimate. The tool cannot detect tampering it is not shown.

**Practical mitigations:**

- Store baselines and logs off-host in append-only, write-once (WORM), or centralized SIEM storage.
- Restrict filesystem permissions so the monitored account cannot modify the baseline or log store.
- Sign or HMAC baselines and log exports with a key held outside the monitored host.
- Monitor the baseline and log files themselves for unexpected changes.
- Use versioned or immutable storage and forward logs in near real time to a separate collector.
- Keep separate credentials for monitoring, administration, and log review.

### 2. File integrity monitoring does not prevent malware or unauthorized modifications

FIM is a **detective** control, not a preventive one. It can alert that a file changed, but it does not block malware, stop an attacker, or undo damage. A change alert may also be a legitimate software update or administrator action.

**Practical mitigations:**

- Layer FIM with preventive and response controls: EDR/antivirus, application allowlisting, least-privilege access, patching, network segmentation, backups, and an incident response process.
- Tune ignore rules and approved-change windows to reduce false positives.
- Investigate alerts in context using process, user, and network telemetry.
- Maintain tested offline/immutable backups for recovery.

### 3. Hash collisions and limitations of the selected hashing algorithm

A hash-based check assumes the algorithm is collision-resistant. MD5 and SHA-1 are unsuitable for security-sensitive integrity checks because practical collision attacks exist. Even SHA-256 has theoretical limits and may need migration if weaknesses are discovered in the future. Hashing also does not prove who made a change or whether the content was malicious.

**Practical mitigations:**

- Use SHA-256 (or SHA-3) for integrity checks; keep SHA-1 mode for education only.
- Combine hashes with file size, metadata, digital signatures, or authenticated baselines where stronger assurance is needed.
- Plan for crypto agility so the algorithm can be upgraded and baselines regenerated.
- Monitor and alert on unexpected changes to the hashing configuration or baseline algorithm.
- Treat a hash match as evidence of content equality, not proof of trustworthiness.

### 4. Monitoring may miss changes while the system or monitor is offline

Watch mode polls at a configured interval. Changes made while the monitor is stopped, the host is powered off, or the process has crashed will not produce live alerts. Very brief changes between scans may also be missed.

**Practical mitigations:**

- Run the monitor as a managed service/daemon with automatic restart and health monitoring.
- Forward logs to a centralized collector and alert on missing heartbeats or log gaps.
- Run a full `check` against a trusted baseline after boot, after maintenance, and on a schedule.
- Use redundant monitors or host/agent-based file integrity tools for critical systems.
- Reconcile snapshots after downtime and review logs for gaps before trusting the timeline.

### Other operational limitations

- Unreadable files are reported as errors and are not stored in the baseline; permission-restricted subfolders may be skipped by `os.walk`.
- If an inaccessible file remains inaccessible indefinitely, it is logged as an error and not reported as deleted until it becomes visible as absent on a later scan.
- Colored alerts use ANSI escape codes; terminals that do not support ANSI colors may show raw escape codes, in which case use `--no-color`.
- The dashboard and HTML report are local, read-only views of `filewatch.log`; they do not provide tamper-proof storage, authentication, or remote alerting.
- SHA-1 mode is for demonstration only.

## Where File Integrity Monitoring fits in a real SOC / security defence environment

File Integrity Monitoring is a **detective security control** used alongside prevention, identity, endpoint, network, and response controls. In a real SOC or security defence program, it typically contributes in these ways:

- **Host and endpoint visibility:** monitor critical binaries, configuration files, web roots, scripts, cron/scheduled tasks, SSH keys, and security agent configuration for unexpected changes.
- **SIEM correlation and alerting:** forward structured change logs to a SIEM so file changes can be correlated with authentication events, process execution, network activity, and vulnerability data.
- **Compliance and audit evidence:** support controls such as PCI DSS file-integrity monitoring requirements, HIPAA audit/integrity expectations, and ISO 27001 change and monitoring controls by retaining baseline and change history.
- **Incident response and threat hunting:** use change timelines to scope compromise, identify persistence mechanisms, and verify cleanup or restoration from known-good state.
- **Baseline governance:** maintain approved baselines for production systems, review changes during change-management windows, and alert on out-of-band modifications.
- **Defense in depth:** complement EDR/antivirus, least-privilege access, patching, application allowlisting, backups, and network segmentation. FIM does not replace those controls; it provides evidence and early warning that something changed.

A mature deployment keeps baselines and logs outside the monitored host's trust boundary, tunes ignore rules carefully, routes alerts to a monitored queue, and integrates findings into SOC triage and incident-response playbooks.

## Learning outcomes

By completing this project, you practice Python file handling, binary reading, chunk-based processing, `hashlib`, recursive directory traversal, JSON serialization, Python `logging`, ignore-pattern matching with `fnmatch`, log parsing, terminal output formatting, exception handling, command-line argument parsing, HTML report generation, Streamlit dashboard development, automated testing with pytest, and basic file-integrity monitoring in a SOC context.
