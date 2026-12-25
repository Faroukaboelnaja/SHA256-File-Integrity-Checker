import hashlib
import re
import sys
from contextlib import contextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import main  # noqa: E402


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot(folder, patterns=None):
    results = main.scan_folder(folder, ignore_patterns=patterns)
    return {
        path: item["hash"]
        for path, item in results.items()
        if item["hash"] is not None
    }


@contextmanager
def watch_logger(tmp_path):
    logger = main.configure_logger(tmp_path / "filewatch.log")
    try:
        yield logger
    finally:
        main.close_logger(logger)


def test_detects_modified_file(tmp_path):
    folder = tmp_path / "watch"
    folder.mkdir()
    target = folder / "note.txt"
    target.write_text("before", encoding="utf-8")
    previous = snapshot(folder)

    target.write_text("after", encoding="utf-8")

    with watch_logger(tmp_path) as logger:
        new_snapshot, events = main.run_watch_cycle(
            folder, previous, [], logger, color=False
        )

    assert len(events) == 1
    event = events[0]
    assert event["event"] == "MODIFIED"
    assert event["path"] == "note.txt"
    assert event["previous_hash"] == sha256_text("before")
    assert event["current_hash"] == sha256_text("after")
    assert new_snapshot["note.txt"] == sha256_text("after")


def test_detects_added_file(tmp_path):
    folder = tmp_path / "watch"
    folder.mkdir()
    previous = snapshot(folder)

    (folder / "new_file.txt").write_text("hello", encoding="utf-8")

    with watch_logger(tmp_path) as logger:
        new_snapshot, events = main.run_watch_cycle(
            folder, previous, [], logger, color=False
        )

    assert len(events) == 1
    event = events[0]
    assert event["event"] == "ADDED"
    assert event["path"] == "new_file.txt"
    assert event["previous_hash"] is None
    assert event["current_hash"] == sha256_text("hello")
    assert "new_file.txt" in new_snapshot


def test_detects_deleted_file(tmp_path):
    folder = tmp_path / "watch"
    folder.mkdir()
    target = folder / "gone.txt"
    target.write_text("delete me", encoding="utf-8")
    previous = snapshot(folder)

    target.unlink()

    with watch_logger(tmp_path) as logger:
        new_snapshot, events = main.run_watch_cycle(
            folder, previous, [], logger, color=False
        )

    assert len(events) == 1
    event = events[0]
    assert event["event"] == "DELETED"
    assert event["path"] == "gone.txt"
    assert event["previous_hash"] == sha256_text("delete me")
    assert event["current_hash"] is None
    assert "gone.txt" not in new_snapshot


def test_ignores_tmp_files(tmp_path):
    config = tmp_path / ".filewatchignore"
    config.write_text("*.tmp\n", encoding="utf-8")
    patterns = main.load_ignore_patterns(config)
    folder = tmp_path / "watch"
    folder.mkdir()
    (folder / "keep.txt").write_text("keep", encoding="utf-8")
    (folder / "existing.tmp").write_text("temp one", encoding="utf-8")

    previous = snapshot(folder, patterns)
    assert set(previous) == {"keep.txt"}

    (folder / "existing.tmp").write_text("temp changed", encoding="utf-8")
    (folder / "another.tmp").write_text("temp two", encoding="utf-8")

    with watch_logger(tmp_path) as logger:
        new_snapshot, events = main.run_watch_cycle(
            folder, previous, patterns, logger, color=False
        )

    assert events == []
    assert new_snapshot == previous
    assert all(not path.endswith(".tmp") for path in new_snapshot)


def test_ignores_git_directories(tmp_path):
    config = tmp_path / ".filewatchignore"
    config.write_text(".git\n", encoding="utf-8")
    patterns = main.load_ignore_patterns(config)
    folder = tmp_path / "watch"
    git_dir = folder / ".git"
    git_dir.mkdir(parents=True)
    (git_dir / "config").write_text("initial", encoding="utf-8")
    (folder / "visible.txt").write_text("visible", encoding="utf-8")

    previous = snapshot(folder, patterns)
    assert set(previous) == {"visible.txt"}

    (git_dir / "config").write_text("modified", encoding="utf-8")
    (git_dir / "HEAD").write_text("ref: refs/heads/main", encoding="utf-8")
    objects = git_dir / "objects"
    objects.mkdir()
    (objects / "abc123").write_text("object", encoding="utf-8")

    with watch_logger(tmp_path) as logger:
        new_snapshot, events = main.run_watch_cycle(
            folder, previous, patterns, logger, color=False
        )

    assert events == []
    assert set(new_snapshot) == {"visible.txt"}
    assert all(not path.startswith(".git") for path in new_snapshot)


def test_logs_detected_changes(tmp_path):
    folder = tmp_path / "watch"
    folder.mkdir()
    modified = folder / "modified.txt"
    deleted = folder / "deleted.txt"
    modified.write_text("old", encoding="utf-8")
    deleted.write_text("bye", encoding="utf-8")
    previous = snapshot(folder)

    modified.write_text("new", encoding="utf-8")
    (folder / "added.txt").write_text("fresh", encoding="utf-8")
    deleted.unlink()

    with watch_logger(tmp_path) as logger:
        main.run_watch_cycle(folder, previous, [], logger, color=False)

    log_text = (tmp_path / "filewatch.log").read_text(encoding="utf-8")
    change_lines = [
        line for line in log_text.splitlines() if "CHANGE " in line
    ]

    assert len(change_lines) == 3
    for line in change_lines:
        assert re.match(
            r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| INFO \| ", line
        )

    assert any(
        "event=ADDED path=added.txt previous_hash=N/A current_hash="
        + sha256_text("fresh") in line
        for line in change_lines
    )
    assert any(
        "event=MODIFIED path=modified.txt previous_hash="
        + sha256_text("old")
        + " current_hash="
        + sha256_text("new") in line
        for line in change_lines
    )
    assert any(
        "event=DELETED path=deleted.txt previous_hash="
        + sha256_text("bye")
        + " current_hash=N/A" in line
        for line in change_lines
    )


def test_handles_inaccessible_and_disappearing_files(tmp_path, monkeypatch):
    folder = tmp_path / "watch"
    folder.mkdir()
    locked = folder / "locked.txt"
    vanishing = folder / "vanishing.txt"
    normal = folder / "normal.txt"
    locked.write_text("locked content", encoding="utf-8")
    vanishing.write_text("vanishing content", encoding="utf-8")
    normal.write_text("normal old", encoding="utf-8")
    previous = snapshot(folder)

    normal.write_text("normal new", encoding="utf-8")
    original_hash_file = main.hash_file

    def flaky_hash_file(path, algorithm="sha256"):
        path = Path(path)
        if path.name == "locked.txt":
            raise PermissionError("Access is denied")
        if path.name == "vanishing.txt":
            raise FileNotFoundError("File disappeared during scan")
        return original_hash_file(path, algorithm)

    with monkeypatch.context() as patch:
        patch.setattr(main, "hash_file", flaky_hash_file)
        with watch_logger(tmp_path) as logger:
            new_snapshot, events = main.run_watch_cycle(
                folder, previous, [], logger, color=False
            )

    assert [(e["event"], e["path"]) for e in events] == [
        ("MODIFIED", "normal.txt")
    ]
    assert new_snapshot["locked.txt"] == previous["locked.txt"]
    assert new_snapshot["vanishing.txt"] == previous["vanishing.txt"]

    log_text = (tmp_path / "filewatch.log").read_text(encoding="utf-8")
    assert "ERROR event=FILE_ERROR path=locked.txt" in log_text
    assert "ERROR event=FILE_ERROR path=vanishing.txt" in log_text

    # If the file is truly gone on a later scan, it is then reported deleted.
    vanishing.unlink()
    with watch_logger(tmp_path) as logger:
        _, later_events = main.run_watch_cycle(
            folder, new_snapshot, [], logger, color=False
        )

    assert [(e["event"], e["path"]) for e in later_events] == [
        ("DELETED", "vanishing.txt")
    ]


def test_monitoring_stops_cleanly_on_keyboard_interrupt(
    tmp_path, monkeypatch, capsys
):
    folder = tmp_path / "watch"
    folder.mkdir()
    (folder / "file.txt").write_text("hello", encoding="utf-8")
    config = tmp_path / ".filewatchignore"
    config.write_text("", encoding="utf-8")
    log_file = tmp_path / "filewatch.log"

    def stop_sleep(_seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(main.time, "sleep", stop_sleep)

    result = main.main([
        "watch", str(folder),
        "--interval", "0.1",
        "--config", str(config),
        "--log-file", str(log_file),
        "--no-color",
    ])
    captured = capsys.readouterr()

    assert result == 0
    assert "Monitoring stopped." in captured.out
    assert "Traceback" not in captured.out
    assert "Traceback" not in captured.err


def test_watch_command_detects_change_then_stops(
    tmp_path, monkeypatch, capsys
):
    folder = tmp_path / "watch"
    folder.mkdir()
    target = folder / "note.txt"
    target.write_text("before", encoding="utf-8")
    config = tmp_path / ".filewatchignore"
    config.write_text("", encoding="utf-8")
    log_file = tmp_path / "filewatch.log"

    sleep_calls = {"count": 0}

    def fake_sleep(_seconds):
        sleep_calls["count"] += 1
        if sleep_calls["count"] == 1:
            target.write_text("after", encoding="utf-8")
            return
        raise KeyboardInterrupt

    monkeypatch.setattr(main.time, "sleep", fake_sleep)

    result = main.main([
        "watch", str(folder),
        "--interval", "0.1",
        "--config", str(config),
        "--log-file", str(log_file),
        "--no-color",
    ])
    output = capsys.readouterr().out

    assert result == 0
    assert "[MODIFIED] note.txt" in output
    assert "Monitoring stopped." in output
    assert "CHANGE event=MODIFIED path=note.txt" in log_file.read_text(
        encoding="utf-8"
    )


def test_filewatch_log_not_ignored_by_broad_log_pattern():
    patterns = ["*.log"]
    assert main.is_ignored("debug.log", patterns)
    assert not main.is_ignored("filewatch.log", patterns, protect_log=True)
    assert main.is_ignored(
        "filewatch.log", patterns + ["filewatch.log"], protect_log=True
    )


def test_default_ignore_configuration_contains_week3_patterns():
    patterns = main.load_ignore_patterns(PROJECT_ROOT / ".filewatchignore")
    for expected in ("*.tmp", "*.log", ".git", "__pycache__", "*.pyc"):
        assert expected in patterns


def test_terminal_alerts_use_distinct_colors():
    alerts = {
        event: main.format_alert(event, "file.txt", "old", "new", color=True)
        for event in ("ADDED", "MODIFIED", "DELETED")
    }
    assert len(set(alerts.values())) == 3
    for event, alert in alerts.items():
        assert alert.startswith(main.ANSI_COLORS[event])
        assert "file.txt" in alert
        assert alert.endswith(main.ANSI_COLORS["RESET"])
