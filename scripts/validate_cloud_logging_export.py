#!/usr/bin/env python3
"""Validate a raw Cloud Logging JSON export for an exact 48-hour window."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(UTC)


def entry_timestamp(entry: dict) -> datetime | None:
    value = entry.get("timestamp") or entry.get("receiveTimestamp")
    return parse_timestamp(value) if value else None


def entry_text(entry: dict) -> str:
    if "textPayload" in entry:
        return str(entry["textPayload"])
    if "jsonPayload" in entry:
        return json.dumps(entry["jsonPayload"], sort_keys=True)
    if "protoPayload" in entry:
        return json.dumps(entry["protoPayload"], sort_keys=True)
    return ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("export", type=Path)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    start = parse_timestamp(args.start)
    end = parse_timestamp(args.end)
    expected = timedelta(hours=48)
    if end - start != expected:
        raise SystemExit(f"Window must be exactly 48 hours; got {end - start}")

    records = json.loads(args.export.read_text())
    if not isinstance(records, list):
        raise SystemExit("Cloud Logging export must be a JSON list")

    timed = sorted(
        ((timestamp, record) for record in records if (timestamp := entry_timestamp(record))),
        key=lambda item: item[0],
    )
    in_window = [(timestamp, record) for timestamp, record in timed if start <= timestamp <= end]

    hourly = Counter()
    severities = Counter()
    scheduler = 0
    recovery = 0
    chat = 0
    for timestamp, record in in_window:
        bucket = int((timestamp - start).total_seconds() // 3600)
        if 0 <= bucket < 48:
            hourly[bucket] += 1
        severities[str(record.get("severity", "DEFAULT"))] += 1
        text = entry_text(record).lower()
        if "post /v1/chat/completions" in text:
            chat += 1
        if any(
            token in text
            for token in (
                "cardinal morning briefing",
                "cardinal end-of-day recap",
                "cardinal proactive alerts",
                "morning_briefing_completed",
                "end_of_day_completed",
                "proactive_alert_generated",
                "cronjob response",
            )
        ):
            scheduler += 1
        if any(
            token in text
            for token in (
                "memory_restored",
                "state_snapshot_completed",
                "starting new instance",
                "gcs fuse",
                "startup",
                "recovered",
            )
        ):
            recovery += 1

    missing = [bucket for bucket in range(48) if hourly[bucket] == 0]
    gaps = [
        (current[0] - previous[0]).total_seconds()
        for previous, current in pairwise(in_window)
    ]
    max_gap_minutes = max(gaps, default=0) / 60

    lines = [
        "Cloud Run Instance 48-hour primary-log validation",
        f"requested_start_utc={start.isoformat()}",
        f"requested_end_utc={end.isoformat()}",
        f"requested_duration_hours={(end - start).total_seconds() / 3600:.2f}",
        f"records_in_window={len(in_window)}",
        f"first_record_utc={in_window[0][0].isoformat() if in_window else 'NONE'}",
        f"last_record_utc={in_window[-1][0].isoformat() if in_window else 'NONE'}",
        f"hourly_buckets_with_records={len(hourly)}/48",
        f"missing_hourly_buckets={','.join(map(str, missing)) if missing else 'NONE'}",
        f"maximum_adjacent_log_gap_minutes={max_gap_minutes:.2f}",
        f"chat_completion_records={chat}",
        f"scheduler_records={scheduler}",
        f"recovery_records={recovery}",
        "severity_counts=" + json.dumps(dict(sorted(severities.items()))),
    ]
    passed = bool(in_window) and not missing
    lines.append(f"primary_log_hourly_coverage={'PASS' if passed else 'FAIL'}")
    output = "\n".join(lines) + "\n"
    print(output, end="")
    if args.output:
        args.output.write_text(output)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
