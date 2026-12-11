#!/usr/bin/env python3
"""Trigger a named job through the already-running Hermes gateway.

This helper is intended for the Zoom demonstration. It discovers the current
restart-generated job ID, reads the API key from PID 1 without printing it, and
queues the job on the live scheduler process so Telegram delivery remains
connected.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import urllib.request

ALLOWED_JOBS = {
    "Cardinal morning briefing",
    "Cardinal end-of-day recap",
    "Cardinal proactive alerts",
}


def pid1_environment() -> dict[bytes, bytes]:
    return dict(
        item.split(b"=", 1)
        for item in open("/proc/1/environ", "rb").read().split(b"\0")
        if b"=" in item
    )


def discover_job_id(name: str, hermes_home: str) -> str:
    environment = {**os.environ, "HERMES_HOME": hermes_home}
    result = subprocess.run(
        ["/opt/hermes-venv/bin/hermes", "cron", "list"],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )
    current_id: str | None = None
    for line in result.stdout.splitlines():
        match = re.match(r"\s*([0-9a-f]+)\s+\[active\]", line)
        if match:
            current_id = match.group(1)
        if current_id and line.strip() == f"Name:      {name}":
            return current_id
    raise SystemExit(f"Active Hermes job not found: {name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=sorted(ALLOWED_JOBS))
    args = parser.parse_args()

    environment = pid1_environment()
    api_key = environment.get(b"API_SERVER_KEY")
    if not api_key:
        raise SystemExit("API_SERVER_KEY is not configured in the live container")
    hermes_home = environment.get(b"HERMES_HOME", b"/var/lib/cardinal/hermes").decode()
    job_id = discover_job_id(args.name, hermes_home)
    request = urllib.request.Request(
        f"http://127.0.0.1:8081/api/jobs/{job_id}/run",
        data=b"{}",
        method="POST",
        headers={
            "Authorization": "Bearer " + api_key.decode(),
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        if response.status >= 300:
            raise SystemExit(f"Hermes returned HTTP {response.status}")
    print(f"Queued live scheduler job: {args.name} ({job_id})")


if __name__ == "__main__":
    main()
