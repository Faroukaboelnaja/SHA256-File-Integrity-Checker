# SHA-256 File Integrity Checker

A beginner-friendly Python command-line tool that calculates cryptographic hashes for files and helps identify changes by comparing them with a saved baseline.

## Legal and ethical use

**Only monitor files, folders, and systems that you own or have explicit written permission to assess. Scanning or attacking systems you do not own or have permission to test may be illegal. This project is designed to monitor your own local test folder (`test_folder`) only.**

Do not use this project to access, scan, or monitor other people's data without authorization.

## What is a cryptographic hash?

A cryptographic hash function converts data of any size into a fixed-length string called a digest. SHA-256 produces a 256-bit (64-character hexadecimal) digest.

A tiny change to a file normally produces a completely different digest. This property makes hashes useful for checking file integrity. Hashing is one-way: it does not encrypt the file and cannot be used to recover its contents.

## Features

- SHA-256 hashing by default; optional SHA-1 demonstration.
- Reads files in binary mode (`rb`) in 4096-byte chunks.
- Scans regular files in the selected folder.
- Handles missing folders and unreadable files without an unhandled crash.
- Optional baseline saving and comparison to show changed, unchanged, new, and removed files.
- Uses only Python's standard library.

## Requirements

- Python 3.8 or newer
- No third-party packages required

## Project structure

```text
sha256-file-integrity-checker/
├── main.py
├── README.md
├── .gitignore
├── test_folder/
│   ├── demo.txt
│   ├── notes.txt
│   └── ... sample files
└── screenshots/
    └── Add your project screenshots here
```

## Run it

Open a terminal in the project folder.

### 1. Scan the sample folder

```bash
python main.py
```

Or specify a folder:

```bash
python main.py test_folder
```

### 2. Save a baseline

```bash
python main.py test_folder --save-baseline
```

This creates `baseline.json`, containing the current hashes.

### 3. Change a file

Open `test_folder/demo.txt`, change one character, and save it.

### 4. Compare against the baseline

```bash
python main.py test_folder --compare
```

The changed file should be marked `[CHANGED]`; unchanged files should be marked `[UNCHANGED]`.

### 5. Optional SHA-1 demonstration

```bash
python main.py test_folder --algorithm sha1
```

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

- The tool scans files directly inside the selected folder; it does not recursively scan subfolders.
- A baseline is only trustworthy if it is stored somewhere protected from unauthorized modification.
- A hash can show that file contents changed, but it does not explain who changed them or why.
- SHA-1 mode is for demonstration only.

## Learning outcomes

By completing this project, you practice Python file handling, binary reading, chunk-based processing, `hashlib`, exception handling, command-line arguments, and basic file-integrity monitoring.
