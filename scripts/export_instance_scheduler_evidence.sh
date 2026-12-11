#!/bin/sh
# Run inside the Cloud Run Instance container and redirect stdout to a file.
set -eu

: "${HERMES_HOME:=/var/lib/cardinal/hermes}"
: "${HERMES_BIN:=/opt/hermes-venv/bin/hermes}"

echo "captured_at_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "hermes_home=$HERMES_HOME"
echo "=== cron list ==="
HERMES_HOME="$HERMES_HOME" "$HERMES_BIN" cron list

JOB_IDS=$(HERMES_HOME="$HERMES_HOME" "$HERMES_BIN" cron list | awk '/^  [0-9a-f]+ \[/{print $1}')
for JOB_ID in $JOB_IDS; do
  echo "=== cron runs $JOB_ID ==="
  HERMES_HOME="$HERMES_HOME" "$HERMES_BIN" cron runs "$JOB_ID" || true
done

echo "=== persisted audit (complete file) ==="
if [ -f /var/lib/cardinal/audit.jsonl ]; then
  wc -l /var/lib/cardinal/audit.jsonl
  cat /var/lib/cardinal/audit.jsonl
else
  echo "No /var/lib/cardinal/audit.jsonl present"
fi

echo "=== durable snapshot inventory ==="
find /mnt/agent-state -maxdepth 3 -type f -print 2>/dev/null | sort || true
