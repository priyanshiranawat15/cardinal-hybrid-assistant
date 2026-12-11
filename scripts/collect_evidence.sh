#!/bin/sh
set -eu
: "${STATE_DIR:=state}"
: "${EVIDENCE_DIR:=evidence/runtime}"
mkdir -p "$EVIDENCE_DIR"
if [ -n "${GCS_AUDIT_URI:-}" ]; then
  gcloud storage cp "$GCS_AUDIT_URI" "$EVIDENCE_DIR/audit.jsonl"
else
  cp "$STATE_DIR/audit.jsonl" "$EVIDENCE_DIR/audit.jsonl"
fi
python3 scripts/summarize_evidence.py "$EVIDENCE_DIR/audit.jsonl" > "$EVIDENCE_DIR/summary.txt"
