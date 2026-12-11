#!/usr/bin/env python3
"""Extract focused recovery evidence from a canonical Cloud Logging export."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

RECOVERY_TOKENS = (
    "memory_restored",
    "state_snapshot_completed",
    "starting new instance",
    "gcs fuse",
    "startup",
    "recovered",
)


def entry_text(entry: dict) -> str:
    """Normalize all Cloud Logging payload formats for evidence matching."""
    if "textPayload" in entry:
        return str(entry["textPayload"])
    if "jsonPayload" in entry:
        return json.dumps(entry["jsonPayload"], sort_keys=True)
    if "protoPayload" in entry:
        return json.dumps(entry["protoPayload"], sort_keys=True)
    return json.dumps(entry, sort_keys=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="Canonical raw Cloud Logging JSON")
    parser.add_argument("output", type=Path, help="Focused recovery JSON output")
    args = parser.parse_args()

    records = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise SystemExit(f"Expected a JSON list in {args.input}")

    matches = [
        record
        for record in records
        if any(token in entry_text(record).lower() for token in RECOVERY_TOKENS)
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(matches, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Extracted {len(matches)} recovery record(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
