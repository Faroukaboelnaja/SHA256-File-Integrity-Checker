"""Parser and helpers for the structured filewatch.log change history."""

import re
from datetime import datetime
from pathlib import Path


DEFAULT_LOG_FILE = "filewatch.log"
VALID_EVENT_TYPES = ("ADDED", "MODIFIED", "DELETED")

_LOG_LINE_RE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})"
    r"(?:\.\d+)?\s*\|\s*(?P<level>[A-Za-z]+)\s*\|\s*(?P<message>.*)$"
)
_CHANGE_MESSAGE_RE = re.compile(
    r"^CHANGE\s+event=(?P<event>\S+)\s+"
    r"path=(?P<path>.+?)\s+"
    r"previous_hash=(?P<previous_hash>\S+)\s+"
    r"current_hash=(?P<current_hash>\S+)\s*$"
)


def _normalize_hash(value):
    """Convert placeholder values such as N/A into None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"n/a", "na", "none", "null", "-"}:
        return None
    return text


def parse_log_line(line):
    """Parse one filewatch.log line into a structured event dictionary.

    Returns None for blank lines, non-change lines (such as error entries),
    and malformed lines so callers can safely skip them.
    """
    if not isinstance(line, str):
        return None

    text = line.lstrip("\ufeff").strip()
    if not text:
        return None

    match = _LOG_LINE_RE.match(text)
    if not match:
        return None

    level = match.group("level").upper()
    message = match.group("message").strip()
    if not message.startswith("CHANGE "):
        return None

    change_match = _CHANGE_MESSAGE_RE.match(message)
    if not change_match:
        return None

    event_type = change_match.group("event").strip().upper()
    if event_type not in VALID_EVENT_TYPES:
        return None

    path = change_match.group("path").strip()
    if not path:
        return None

    timestamp_text = match.group("timestamp").replace("T", " ")
    try:
        timestamp = datetime.strptime(timestamp_text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None

    return {
        "timestamp": timestamp,
        "timestamp_text": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "level": level,
        "event_type": event_type,
        "path": path,
        "previous_hash": _normalize_hash(change_match.group("previous_hash")),
        "current_hash": _normalize_hash(change_match.group("current_hash")),
    }


def parse_log_file(log_path=DEFAULT_LOG_FILE):
    """Parse all valid change events from a log file.

    A missing, unreadable, or empty log file returns an empty list. Malformed
    lines are skipped without interrupting parsing of the remaining lines.
    """
    path = Path(log_path)
    try:
        with path.open("r", encoding="utf-8", errors="replace") as file:
            events = []
            for line in file:
                event = parse_log_line(line)
                if event is not None:
                    events.append(event)
            return events
    except (FileNotFoundError, OSError):
        return []


def count_events_by_type(events):
    """Return counts for ADDED, MODIFIED, and DELETED events."""
    counts = {event_type: 0 for event_type in VALID_EVENT_TYPES}
    for event in events or []:
        event_type = event.get("event_type")
        if event_type in counts:
            counts[event_type] += 1
    return counts
