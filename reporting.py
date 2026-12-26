"""HTML security report generation for the file integrity monitor."""

import html
from datetime import datetime, timezone
from pathlib import Path

from history import (
    DEFAULT_LOG_FILE,
    VALID_EVENT_TYPES,
    count_events_by_type,
    parse_log_file,
)


def _format_generated_at(generated_at=None):
    if generated_at is None:
        generated_at = datetime.now(timezone.utc)
    if isinstance(generated_at, datetime):
        if generated_at.tzinfo is not None:
            generated_at = generated_at.astimezone(timezone.utc)
        return generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")
    return str(generated_at)


def _recent_events(events, limit=100):
    def sort_key(event):
        timestamp = event.get("timestamp")
        if isinstance(timestamp, datetime):
            return timestamp
        return datetime.min

    ordered = sorted(events or [], key=sort_key, reverse=True)
    if limit is not None:
        ordered = ordered[:limit]
    return ordered


def render_report_html(
    events,
    generated_at=None,
    log_path=DEFAULT_LOG_FILE,
    log_exists=True,
    recent_limit=100,
):
    """Render a self-contained HTML security report from parsed events."""
    events = list(events or [])
    counts = count_events_by_type(events)
    total = len(events)
    recent = _recent_events(events, limit=recent_limit)
    generated_label = html.escape(_format_generated_at(generated_at))
    source_label = html.escape(Path(log_path).as_posix())

    if not log_exists:
        status_note = (
            f"Log file <code>{source_label}</code> was not found. "
            "The report shows zero recorded events."
        )
    elif not events:
        status_note = (
            f"Log file <code>{source_label}</code> exists but contains no "
            "valid change events."
        )
    elif len(recent) < total:
        status_note = (
            f"Showing the {len(recent)} most recent events out of "
            f"{total} total recorded events."
        )
    else:
        status_note = f"Showing all {total} recorded change events."

    rows_html = []
    for event in recent:
        event_type = event.get("event_type", "UNKNOWN")
        css_class = event_type.lower()
        if event_type not in VALID_EVENT_TYPES:
            css_class = "unknown"
        timestamp = html.escape(
            event.get("timestamp_text")
            or (
                event["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
                if isinstance(event.get("timestamp"), datetime)
                else "N/A"
            )
        )
        path = html.escape(str(event.get("path", "N/A")))
        previous_hash = html.escape(event.get("previous_hash") or "N/A")
        current_hash = html.escape(event.get("current_hash") or "N/A")
        rows_html.append(
            f"""
            <tr>
                <td class="mono">{timestamp}</td>
                <td><span class="badge {css_class}">{html.escape(event_type)}</span></td>
                <td class="path">{path}</td>
                <td class="mono hash">{previous_hash}</td>
                <td class="mono hash">{current_hash}</td>
            </tr>
            """
        )

    if not rows_html:
        rows_html.append(
            '<tr><td colspan="5" class="empty">No change events to display.</td></tr>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SHA256 File Integrity Monitor - Security Report</title>
<style>
    :root {{
        --bg: #070b0a;
        --panel: #0b1411;
        --border: #1d3b30;
        --text: #d8ffe9;
        --muted: #8bb7a5;
        --green: #00ff9c;
        --yellow: #ffd166;
        --red: #ff4d4d;
    }}
    * {{ box-sizing: border-box; }}
    body {{
        margin: 0;
        padding: 2rem;
        background:
            radial-gradient(circle at 15% 0%, #10251d 0%, transparent 35%),
            radial-gradient(circle at 85% 100%, #251314 0%, transparent 35%),
            var(--bg);
        color: var(--text);
        font-family: "Segoe UI", Arial, sans-serif;
        line-height: 1.45;
    }}
    .wrap {{ max-width: 1200px; margin: 0 auto; }}
    header {{
        border: 1px solid var(--border);
        border-left: 6px solid var(--green);
        border-radius: 10px;
        background: linear-gradient(90deg, #0c1a15 0%, #0a1210 100%);
        padding: 1.4rem 1.6rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 0 24px rgba(0, 255, 156, 0.08);
    }}
    .kicker {{
        color: var(--green);
        font-family: Consolas, "Courier New", monospace;
        font-size: 0.75rem;
        letter-spacing: 0.18em;
        text-transform: uppercase;
    }}
    h1 {{
        margin: 0.35rem 0 0.4rem 0;
        font-size: 1.9rem;
        letter-spacing: 0.03em;
    }}
    .meta {{
        color: var(--muted);
        font-family: Consolas, "Courier New", monospace;
        font-size: 0.86rem;
    }}
    .cards {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 0.9rem;
        margin: 1.1rem 0;
    }}
    .card {{
        background: var(--panel);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 1rem 1.1rem;
    }}
    .card.total {{ border-left: 4px solid var(--green); }}
    .card.added {{ border-left: 4px solid var(--green); }}
    .card.modified {{ border-left: 4px solid var(--yellow); }}
    .card.deleted {{ border-left: 4px solid var(--red); }}
    .card .label {{
        color: var(--muted);
        font-size: 0.76rem;
        letter-spacing: 0.12em;
        text-transform: uppercase;
    }}
    .card .value {{
        font-size: 2rem;
        font-weight: 700;
        margin-top: 0.35rem;
    }}
    .note {{
        background: var(--panel);
        border: 1px solid var(--border);
        border-radius: 8px;
        color: var(--muted);
        padding: 0.75rem 1rem;
        font-size: 0.88rem;
        margin-bottom: 1rem;
    }}
    h2 {{
        font-size: 1.15rem;
        margin: 1.4rem 0 0.6rem 0;
        letter-spacing: 0.04em;
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        background: var(--panel);
        border: 1px solid var(--border);
        border-radius: 10px;
        overflow: hidden;
    }}
    th {{
        text-align: left;
        color: var(--muted);
        font-size: 0.75rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        padding: 0.75rem 0.8rem;
        background: #0e1a16;
        border-bottom: 1px solid var(--border);
    }}
    td {{
        padding: 0.7rem 0.8rem;
        border-bottom: 1px solid #13261f;
        vertical-align: top;
        font-size: 0.86rem;
    }}
    tr:last-child td {{ border-bottom: none; }}
    .mono {{
        font-family: Consolas, "Courier New", monospace;
        font-size: 0.8rem;
    }}
    .hash {{
        color: #a8d8c4;
        word-break: break-all;
    }}
    .path {{
        color: #e9fff4;
        font-weight: 600;
        word-break: break-word;
    }}
    .badge {{
        display: inline-block;
        padding: 0.18rem 0.5rem;
        border-radius: 999px;
        font-family: Consolas, "Courier New", monospace;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
    }}
    .badge.added {{
        color: #04110b;
        background: var(--green);
        box-shadow: 0 0 12px rgba(0, 255, 156, 0.45);
    }}
    .badge.modified {{
        color: #1b1400;
        background: var(--yellow);
        box-shadow: 0 0 12px rgba(255, 209, 102, 0.35);
    }}
    .badge.deleted {{
        color: #ffffff;
        background: var(--red);
        box-shadow: 0 0 12px rgba(255, 77, 77, 0.45);
    }}
    .badge.unknown {{
        color: var(--text);
        background: #2a3a34;
    }}
    .empty {{
        color: var(--muted);
        text-align: center;
        padding: 1.4rem;
    }}
    footer {{
        color: var(--muted);
        font-size: 0.78rem;
        margin-top: 1.4rem;
        border-top: 1px solid var(--border);
        padding-top: 0.8rem;
    }}
    @media print {{
        body {{ background: #ffffff; color: #111111; padding: 0; }}
        header, .card, table, .note {{
            background: #ffffff;
            color: #111111;
            border-color: #cccccc;
            box-shadow: none;
        }}
        .meta, .kicker, .note, footer, th, .empty {{ color: #444444; }}
        .path {{ color: #111111; }}
        .hash {{ color: #333333; }}
    }}
</style>
</head>
<body>
<div class="wrap">
    <header>
        <div class="kicker">Security Operations Center · Integrity Report</div>
        <h1>SHA256 File Integrity Monitor</h1>
        <div class="meta">Report generated: {generated_label}</div>
        <div class="meta">Log source: {source_label}</div>
    </header>

    <div class="cards">
        <div class="card total">
            <div class="label">Total Events</div>
            <div class="value">{total}</div>
        </div>
        <div class="card added">
            <div class="label">Added Files</div>
            <div class="value">{counts['ADDED']}</div>
        </div>
        <div class="card modified">
            <div class="label">Modified Files</div>
            <div class="value">{counts['MODIFIED']}</div>
        </div>
        <div class="card deleted">
            <div class="label">Deleted Files</div>
            <div class="value">{counts['DELETED']}</div>
        </div>
    </div>

    <div class="note">{status_note}</div>

    <h2>Recent Change History</h2>
    <table>
        <thead>
            <tr>
                <th>Timestamp</th>
                <th>Event</th>
                <th>Relative File Path</th>
                <th>Previous Hash</th>
                <th>Current Hash</th>
            </tr>
        </thead>
        <tbody>
            {''.join(rows_html)}
        </tbody>
    </table>

    <footer>
        Generated by SHA256 File Integrity Monitor. File integrity monitoring is
        a detective control; it does not prevent malware or unauthorized changes.
    </footer>
</div>
</body>
</html>
"""


def generate_report(
    log_path=DEFAULT_LOG_FILE,
    output_path="integrity_report.html",
    generated_at=None,
    recent_limit=100,
):
    """Generate the HTML report from log_path and write it to output_path."""
    source = Path(log_path)
    log_exists = source.exists()
    events = parse_log_file(source)
    html_text = render_report_html(
        events,
        generated_at=generated_at,
        log_path=source,
        log_exists=log_exists,
        recent_limit=recent_limit,
    )
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html_text, encoding="utf-8")
    return destination
