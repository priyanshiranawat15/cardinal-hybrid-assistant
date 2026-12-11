#!/usr/bin/env python3
"""Fail if an evidence export appears to contain a credential."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

PATTERNS = {
    "NVIDIA API key": re.compile(r"nvapi-[A-Za-z0-9_-]{16,}"),
    "Google API key": re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    "Google OAuth refresh token": re.compile(r"1//[0-9A-Za-z_-]{12,}"),
    "Telegram bot token": re.compile(r"\b\d{7,12}:[A-Za-z0-9_-]{20,}\b"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "bearer token": re.compile(r"Authorization.{0,40}Bearer\s+[A-Za-z0-9._~+/-]{20,}"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    findings: list[tuple[Path, str]] = []
    for path in args.paths:
        text = path.read_text(errors="replace")
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append((path, label))
    if findings:
        for path, label in findings:
            print(f"BLOCKED: possible {label} in {path}")
        return 1
    print(f"Secret scan passed for {len(args.paths)} evidence file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
