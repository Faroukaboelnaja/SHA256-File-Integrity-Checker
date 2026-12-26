import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import dashboard  # noqa: E402
import history  # noqa: E402
import main  # noqa: E402
import reporting  # noqa: E402


HASH_A = "a" * 64
HASH_B = "b" * 64
HASH_C = "c" * 64

SAMPLE_LOG = "\n".join([
    f"2026-12-25 20:40:59 | INFO | CHANGE event=ADDED path=watch-demo.txt previous_hash=N/A current_hash={HASH_A}",
    f"2026-12-25 20:41:47 | INFO | CHANGE event=MODIFIED path=sub folder/notes file.txt previous_hash={HASH_A} current_hash={HASH_B}",
    f"2026-12-25 20:42:12 | INFO | CHANGE event=DELETED path=old.txt previous_hash={HASH_B} current_hash=N/A",
])


def write_log(tmp_path, text=SAMPLE_LOG, name="filewatch.log"):
    path = tmp_path / name
    path.write_text(text + ("\n" if text else ""), encoding="utf-8")
    return path


def test_parse_valid_log_entries(tmp_path):
    event = history.parse_log_line(SAMPLE_LOG.splitlines()[0])

    assert event is not None
    assert event["timestamp"] == datetime(2026, 12, 25, 20, 40, 59)
    assert event["timestamp_text"] == "2026-12-25 20:40:59"
    assert event["event_type"] == "ADDED"
    assert event["path"] == "watch-demo.txt"
    assert event["previous_hash"] is None
    assert event["current_hash"] == HASH_A

    modified = history.parse_log_line(SAMPLE_LOG.splitlines()[1])
    assert modified["event_type"] == "MODIFIED"
    assert modified["path"] == "sub folder/notes file.txt"
    assert modified["previous_hash"] == HASH_A
    assert modified["current_hash"] == HASH_B

    log_path = write_log(tmp_path)
    events = history.parse_log_file(log_path)
    assert [event["event_type"] for event in events] == [
        "ADDED", "MODIFIED", "DELETED"
    ]
    assert events[2]["current_hash"] is None
    assert "path" in events[0]


def test_parse_handles_malformed_and_error_lines_gracefully(tmp_path):
    lines = [
        "",
        "garbage line",
        "2026-12-25 20:42:13 | ERROR | ERROR event=FILE_ERROR path=locked.txt error=denied",
        "2026-13-40 99:99:99 | INFO | CHANGE event=ADDED path=bad.txt previous_hash=N/A current_hash=abc",
        "2026-12-25 20:42:13 | INFO | CHANGE event=ADDED path=missing_current.txt previous_hash=N/A",
        "2026-12-25 20:42:13 | INFO | CHANGE event=UNKNOWN path=x.txt previous_hash=N/A current_hash=abc",
    ]
    assert history.parse_log_line("") is None
    assert history.parse_log_line("not a log line") is None
    for line in lines[2:]:
        assert history.parse_log_line(line) is None

    # Valid entries are still returned when malformed lines are mixed in.
    mixed = "\n".join([
        lines[1],
        SAMPLE_LOG.splitlines()[0],
        lines[2],
        lines[4],
        SAMPLE_LOG.splitlines()[2],
    ])
    log_path = write_log(tmp_path, mixed)
    events = history.parse_log_file(log_path)
    assert [event["event_type"] for event in events] == ["ADDED", "DELETED"]


def test_count_events_by_type(tmp_path):
    events = history.parse_log_file(write_log(tmp_path))
    counts = history.count_events_by_type(events)

    assert counts == {"ADDED": 1, "MODIFIED": 1, "DELETED": 1}

    extra = events + [events[0], events[0]]
    assert history.count_events_by_type(extra) == {
        "ADDED": 3, "MODIFIED": 1, "DELETED": 1
    }


def test_empty_and_missing_log_files(tmp_path):
    empty_log = write_log(tmp_path, "", name="empty.log")
    assert history.parse_log_file(empty_log) == []
    assert history.count_events_by_type([]) == {
        "ADDED": 0, "MODIFIED": 0, "DELETED": 0
    }

    missing_log = tmp_path / "missing.log"
    assert history.parse_log_file(missing_log) == []

    data = dashboard.load_dashboard_data(missing_log)
    assert data["log_exists"] is False
    assert data["all_events"] == []
    assert data["summary"] == {
        "total": 0, "added": 0, "modified": 0, "deleted": 0
    }
    assert data["recent_changes"] == []
    assert data["timeline"] == []


def test_report_generation_and_html_content(tmp_path):
    log_path = write_log(tmp_path)
    output_path = tmp_path / "integrity_report.html"
    generated_at = datetime(2026, 12, 26, 12, 30, 0, tzinfo=timezone.utc)

    result = reporting.generate_report(
        log_path,
        output_path,
        generated_at=generated_at,
    )

    assert result == output_path
    assert output_path.exists()
    html_text = output_path.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert "SHA256 File Integrity Monitor" in html_text
    assert "2026-12-26 12:30:00 UTC" in html_text
    assert "Total Events" in html_text
    assert "Added Files" in html_text
    assert "Modified Files" in html_text
    assert "Deleted Files" in html_text
    assert "watch-demo.txt" in html_text
    assert "sub folder/notes file.txt" in html_text
    assert "old.txt" in html_text
    assert HASH_A in html_text
    assert HASH_B in html_text
    assert "ADDED" in html_text
    assert "MODIFIED" in html_text
    assert "DELETED" in html_text
    # Three events: one in each category.
    assert '<div class="value">3</div>' in html_text
    assert html_text.count('<span class="badge ') == 3


def test_report_escapes_untrusted_log_content(tmp_path):
    log_path = write_log(
        tmp_path,
        f"2026-12-25 20:40:59 | INFO | CHANGE event=ADDED path=<script>alert(1)</script>.txt previous_hash=N/A current_hash={HASH_A}",
    )
    output_path = tmp_path / "report.html"
    reporting.generate_report(log_path, output_path)

    html_text = output_path.read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;.txt" in html_text


def test_report_handles_missing_and_empty_logs(tmp_path):
    missing_log = tmp_path / "no_such.log"
    for log_path, expected_text in (
        (missing_log, "was not found"),
        (write_log(tmp_path, "", name="empty.log"), "contains no valid change events"),
    ):
        output_path = tmp_path / f"{log_path.stem}_report.html"
        reporting.generate_report(
            log_path,
            output_path,
            generated_at=datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc),
        )
        html_text = output_path.read_text(encoding="utf-8")
        assert expected_text in html_text
        assert "No change events to display." in html_text
        assert '<div class="value">0</div>' in html_text


def test_cli_report_command(tmp_path, capsys):
    log_path = write_log(tmp_path)
    output_path = tmp_path / "cli_report.html"

    result = main.main([
        "report",
        "--log-file", str(log_path),
        "--output", str(output_path),
    ])
    output = capsys.readouterr().out

    assert result == 0
    assert "Integrity report saved to:" in output
    assert output_path.exists()
    html_text = output_path.read_text(encoding="utf-8")
    assert "SHA256 File Integrity Monitor" in html_text
    assert "watch-demo.txt" in html_text


def test_dashboard_data_preparation_and_filtering(tmp_path):
    log_path = write_log(tmp_path)
    events = history.parse_log_file(log_path)

    data = dashboard.prepare_dashboard_data(events, event_type="All", limit=2)
    assert data["summary"] == {
        "total": 3, "added": 1, "modified": 1, "deleted": 1
    }
    # limit applies to recent changes; newest event is first.
    assert len(data["recent_changes"]) == 2
    assert data["recent_changes"][0]["Event"] == "DELETED"
    assert data["recent_changes"][0]["File Path"] == "old.txt"
    assert data["recent_changes"][0]["Current Hash"] == "N/A"
    assert data["recent_changes"][1]["Event"] == "MODIFIED"
    assert len(data["timeline"]) == 3
    assert sum(row["ADDED"] for row in data["timeline"]) == 1
    assert sum(row["MODIFIED"] for row in data["timeline"]) == 1
    assert sum(row["DELETED"] for row in data["timeline"]) == 1

    added_only = dashboard.prepare_dashboard_data(
        events, event_type="ADDED", limit=50
    )
    assert len(added_only["filtered_events"]) == 1
    assert added_only["recent_changes"][0]["Event"] == "ADDED"
    assert added_only["recent_changes"][0]["File Path"] == "watch-demo.txt"
    assert added_only["summary"]["total"] == 3
    assert len(added_only["timeline"]) == 1
    assert added_only["timeline"][0]["ADDED"] == 1
    assert added_only["timeline"][0]["MODIFIED"] == 0

    loaded = dashboard.load_dashboard_data(log_path, event_type="All")
    assert loaded["log_exists"] is True
    assert len(loaded["all_events"]) == 3
    assert loaded["summary"]["total"] == 3


def test_dashboard_event_row_formatting_for_empty_and_hashes(tmp_path):
    events = history.parse_log_file(write_log(tmp_path))
    rows = dashboard.prepare_event_rows(events, limit=50)

    assert [row["Event"] for row in rows] == ["DELETED", "MODIFIED", "ADDED"]
    added_row = rows[-1]
    assert added_row["Timestamp"] == "2026-12-25 20:40:59"
    assert added_row["Previous Hash"] == "N/A"
    assert added_row["Current Hash"] == HASH_A
    assert dashboard.prepare_event_rows([], limit=50) == []
    assert dashboard.build_timeline([]) == []
    assert dashboard.build_summary([]) == {
        "total": 0, "added": 0, "modified": 0, "deleted": 0
    }
