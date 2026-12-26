"""Streamlit SOC-style dashboard for SHA-256 File Integrity Monitor."""

import html
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from history import (
    DEFAULT_LOG_FILE,
    VALID_EVENT_TYPES,
    count_events_by_type,
    parse_log_file,
)


def filter_events(events, event_type="All"):
    """Filter parsed events by event type; 'All' returns every event."""
    if not event_type or str(event_type).lower() == "all":
        return list(events or [])
    selected = str(event_type).upper()
    return [
        event for event in (events or [])
        if event.get("event_type") == selected
    ]


def build_summary(events):
    """Build summary metric values for the dashboard cards."""
    counts = count_events_by_type(events)
    return {
        "total": len(events or []),
        "added": counts["ADDED"],
        "modified": counts["MODIFIED"],
        "deleted": counts["DELETED"],
    }


def prepare_event_rows(events, limit=50):
    """Prepare newest-first table rows for recent changes."""
    def sort_key(event):
        timestamp = event.get("timestamp")
        if isinstance(timestamp, datetime):
            return timestamp
        return datetime.min

    ordered = sorted(events or [], key=sort_key, reverse=True)
    if limit is not None:
        ordered = ordered[:limit]

    rows = []
    for event in ordered:
        timestamp = event.get("timestamp_text")
        if not timestamp and isinstance(event.get("timestamp"), datetime):
            timestamp = event["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
        rows.append({
            "Timestamp": timestamp or "N/A",
            "Event": event.get("event_type", "UNKNOWN"),
            "File Path": event.get("path", "N/A"),
            "Previous Hash": event.get("previous_hash") or "N/A",
            "Current Hash": event.get("current_hash") or "N/A",
        })
    return rows


def build_timeline(events):
    """Group events into per-minute buckets for the timeline chart."""
    buckets = {}
    for event in events or []:
        timestamp = event.get("timestamp")
        if not isinstance(timestamp, datetime):
            continue
        bucket_time = timestamp.replace(second=0, microsecond=0)
        bucket = buckets.setdefault(
            bucket_time,
            {
                "Timestamp": bucket_time,
                "ADDED": 0,
                "MODIFIED": 0,
                "DELETED": 0,
            },
        )
        event_type = event.get("event_type")
        if event_type in VALID_EVENT_TYPES:
            bucket[event_type] += 1
    return [buckets[key] for key in sorted(buckets)]


def prepare_dashboard_data(events, event_type="All", limit=50):
    """Build all dashboard datasets from parsed events without Streamlit UI."""
    events = list(events or [])
    filtered = filter_events(events, event_type)
    return {
        "summary": build_summary(events),
        "filtered_events": filtered,
        "recent_changes": prepare_event_rows(filtered, limit=limit),
        "timeline": build_timeline(filtered),
    }


def load_dashboard_data(
    log_path=DEFAULT_LOG_FILE, event_type="All", limit=50
):
    """Load and prepare dashboard data from the log file."""
    path = Path(log_path)
    events = parse_log_file(path)
    data = prepare_dashboard_data(events, event_type=event_type, limit=limit)
    data["log_path"] = path.as_posix()
    data["log_exists"] = path.exists()
    data["all_events"] = events
    return data


def _format_hash(value):
    if not value:
        return "N/A"
    return value


def render_dashboard():
    """Render the Streamlit dashboard page."""
    st.set_page_config(
        page_title="SHA256 File Integrity Monitor",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at 15% 0%, #10251d 0%, transparent 35%),
                radial-gradient(circle at 85% 100%, #251314 0%, transparent 35%),
                #070b0a;
            color: #d8ffe9;
            font-family: "Consolas", "SFMono-Regular", "Menlo", monospace;
        }
        [data-testid="stSidebar"] {
            background: #0b1210;
            border-right: 1px solid #1d3b30;
        }
        h1, h2, h3 {
            color: #e9fff4;
            letter-spacing: 0.04em;
        }
        .soc-header {
            border: 1px solid #1e4d3b;
            border-left: 6px solid #00ff9c;
            background: linear-gradient(90deg, #0c1a15 0%, #0a1210 100%);
            border-radius: 10px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 0 24px rgba(0, 255, 156, 0.08);
        }
        .soc-header .kicker {
            color: #00ff9c;
            font-size: 0.78rem;
            letter-spacing: 0.18em;
            text-transform: uppercase;
            margin-bottom: 0.35rem;
        }
        .soc-header h1 {
            margin: 0;
            font-size: 2rem;
        }
        .soc-header p {
            color: #8bb7a5;
            margin: 0.45rem 0 0 0;
            font-size: 0.9rem;
        }
        .led {
            display: inline-block;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            margin-right: 0.5rem;
            vertical-align: middle;
        }
        .led-green {
            background: #00ff9c;
            box-shadow: 0 0 10px #00ff9c, 0 0 20px rgba(0, 255, 156, 0.5);
        }
        .led-red {
            background: #ff4d4d;
            box-shadow: 0 0 10px #ff4d4d, 0 0 20px rgba(255, 77, 77, 0.5);
        }
        .metric-card {
            background: #0b1411;
            border: 1px solid #1d3b30;
            border-radius: 10px;
            padding: 1rem 1.1rem;
            min-height: 112px;
            box-shadow: inset 0 0 22px rgba(0, 255, 156, 0.03);
        }
        .metric-card .label {
            color: #8bb7a5;
            font-size: 0.78rem;
            letter-spacing: 0.12em;
            text-transform: uppercase;
        }
        .metric-card .value {
            color: #e9fff4;
            font-size: 2.1rem;
            font-weight: 700;
            margin-top: 0.45rem;
        }
        .metric-total { border-left: 4px solid #00ff9c; }
        .metric-added { border-left: 4px solid #00ff9c; }
        .metric-modified { border-left: 4px solid #ffd166; }
        .metric-deleted { border-left: 4px solid #ff4d4d; }
        .panel {
            background: #0b1411;
            border: 1px solid #1d3b30;
            border-radius: 10px;
            padding: 0.9rem 1.1rem;
            margin-top: 0.5rem;
        }
        .soc-note {
            color: #8bb7a5;
            font-size: 0.85rem;
        }
        .stButton > button {
            background: #00b36b;
            color: #04110b;
            border: 1px solid #00ff9c;
            font-weight: 700;
            border-radius: 6px;
        }
        .stButton > button:hover {
            background: #00ff9c;
            color: #04110b;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("### 🛡️ Control Panel")
        log_path = st.text_input("Log file path", value=DEFAULT_LOG_FILE)
        event_type = st.selectbox(
            "Event type filter",
            ["All", "ADDED", "MODIFIED", "DELETED"],
            index=0,
        )
        refresh_clicked = st.button("🔄 Refresh data", use_container_width=True)
        st.markdown("---")
        st.markdown(
            '<span class="led led-green"></span>Monitor link: filewatch.log<br>'
            '<span class="led led-red"></span>Alerts: ADDED / MODIFIED / DELETED',
            unsafe_allow_html=True,
        )
        st.caption("File integrity monitoring is detection, not prevention.")

    if refresh_clicked:
        st.rerun()

    data = load_dashboard_data(log_path, event_type=event_type)
    summary = data["summary"]
    all_events = data["all_events"]

    st.markdown(
        """
        <div class="soc-header">
            <div class="kicker"><span class="led led-green"></span>
            Security Operations Center · File Integrity Telemetry</div>
            <h1>SHA256 File Integrity Monitor</h1>
            <p>Continuous SHA-256 change detection dashboard powered by
            structured filewatch.log history.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    refreshed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    st.caption(
        f"Log source: {html.escape(data['log_path'])} · Last refreshed: "
        f"{refreshed_at} · Showing filter: {event_type}"
    )

    if not data["log_exists"]:
        st.warning(
            f"Log file '{data['log_path']}' was not found. Start the monitor "
            "with `python main.py watch test_folder --interval 3` or generate "
            "a sample log, then refresh."
        )
    elif not all_events:
        st.info(
            f"Log file '{data['log_path']}' exists but contains no valid "
            "change events yet. Waiting for file activity."
        )

    card_data = [
        ("metric-total", "Total Events", summary["total"], "led-green"),
        ("metric-added", "Added Files", summary["added"], "led-green"),
        ("metric-modified", "Modified Files", summary["modified"], "led-green"),
        ("metric-deleted", "Deleted Files", summary["deleted"], "led-red"),
    ]
    columns = st.columns(4)
    for column, (css_class, label, value, led_class) in zip(columns, card_data):
        with column:
            st.markdown(
                f'<div class="metric-card {css_class}">'
                f'<div class="label"><span class="led {led_class}"></span>'
                f"{html.escape(label)}</div>"
                f'<div class="value">{value}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )

    st.markdown("### 📊 Change Timeline")
    timeline = data["timeline"]
    if timeline:
        chart_data = {
            "Timestamp": [row["Timestamp"] for row in timeline],
            "ADDED": [row["ADDED"] for row in timeline],
            "MODIFIED": [row["MODIFIED"] for row in timeline],
            "DELETED": [row["DELETED"] for row in timeline],
        }
        st.bar_chart(chart_data, x="Timestamp", y=["ADDED", "MODIFIED", "DELETED"])
    else:
        st.markdown(
            '<div class="panel soc-note">No timeline data available for the '
            "current filter.</div>",
            unsafe_allow_html=True,
        )

    st.markdown("### 📋 Recent Changes")
    recent_rows = data["recent_changes"]
    if recent_rows:
        st.dataframe(
            recent_rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Event": st.column_config.TextColumn("Event", width="small"),
                "File Path": st.column_config.TextColumn("File Path", width="large"),
                "Previous Hash": st.column_config.TextColumn(
                    "Previous Hash", width="medium"
                ),
                "Current Hash": st.column_config.TextColumn(
                    "Current Hash", width="medium"
                ),
            },
        )
    else:
        st.markdown(
            '<div class="panel soc-note">No change events to display for the '
            "current filter.</div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.caption(
        "SHA256 File Integrity Monitor · Reads filewatch.log read-only · "
        "No monitoring workflow changes are made by this dashboard."
    )


if __name__ == "__main__":
    render_dashboard()
