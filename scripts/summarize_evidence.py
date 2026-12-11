#!/usr/bin/env python3
import json
import sys
from collections import Counter
from datetime import datetime

with open(sys.argv[1], encoding="utf-8") as evidence_file:
    records = [json.loads(line) for line in evidence_file if line.strip()]
if not records:
    raise SystemExit("no evidence records")
times = [datetime.fromisoformat(row["timestamp"]) for row in records]
print(f"first={min(times).isoformat()}")
print(f"last={max(times).isoformat()}")
print(f"duration_hours={(max(times)-min(times)).total_seconds()/3600:.2f}")
for event, count in Counter(row["event"] for row in records).most_common():
    print(f"{event}={count}")
