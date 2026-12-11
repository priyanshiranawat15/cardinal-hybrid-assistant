#!/bin/sh
# Export primary Cloud Run Instance logs and focused scheduler/recovery evidence.
set -eu

: "${PROJECT_ID:?set PROJECT_ID}"
: "${REGION:?set REGION}"
: "${INSTANCE_NAME:?set INSTANCE_NAME}"
: "${START_UTC:?set START_UTC, for example 2026-11-12T02:00:00Z}"
: "${END_UTC:?set END_UTC exactly 48 hours after START_UTC}"
: "${EVIDENCE_DIR:=evidence/runtime/final-48h}"
: "${BUCKET_NAME:=cardinal-a3-state-1002329393529}"

mkdir -p "$EVIDENCE_DIR"

BASE_FILTER="resource.type=\"cloud_run_instance\"
resource.labels.location=\"${REGION}\"
timestamp>=\"${START_UTC}\"
timestamp<=\"${END_UTC}\""

gcloud logging read "$BASE_FILTER" \
  --project "$PROJECT_ID" \
  --order asc \
  --limit 50000 \
  --format json > "$EVIDENCE_DIR/cloud_run_instance_raw.json"

gcloud logging read "$BASE_FILTER
(textPayload:\"Cardinal morning briefing\" OR textPayload:\"Cardinal end-of-day recap\" OR textPayload:\"Cardinal proactive alerts\" OR textPayload:\"morning_briefing_completed\" OR textPayload:\"end_of_day_completed\" OR textPayload:\"proactive_alert_generated\" OR textPayload:\"Cronjob Response\")" \
  --project "$PROJECT_ID" \
  --order asc \
  --limit 10000 \
  --format json > "$EVIDENCE_DIR/scheduled_jobs_raw.json"

# Derive focused recovery evidence from the canonical primary export. Recovery
# markers can be structured under jsonPayload rather than textPayload, so a
# textPayload-only Cloud Logging query can silently omit genuine records.
python3 scripts/extract_recovery_logs.py \
  "$EVIDENCE_DIR/cloud_run_instance_raw.json" \
  "$EVIDENCE_DIR/recovery_raw.json"

cat > "$EVIDENCE_DIR/recovery_extraction_note.txt" <<'EOF'
Recovery evidence extraction correction

The original focused Cloud Logging query searched only textPayload. During the
official window, the recovery markers were structured records under
jsonPayload.event="state_snapshot_completed", so that query returned an empty
list even though the canonical primary export contained the matching records.

recovery_raw.json is now derived from cloud_run_instance_raw.json using the same
payload normalization and recovery-token logic used by the primary-log
validator. This correction only selects existing raw log entries. It does not
modify their timestamps or payloads, create synthetic evidence, or require a
new 48-hour run.
EOF

gcloud logging read "$BASE_FILTER
severity>=ERROR" \
  --project "$PROJECT_ID" \
  --order asc \
  --limit 10000 \
  --format json > "$EVIDENCE_DIR/errors_raw.json"

gcloud beta run instances describe "$INSTANCE_NAME" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --format json > "$EVIDENCE_DIR/final_instance_description.json"

# Preserve the primary durable state used by the final deployment. These are
# raw exports from Cloud Storage, not summaries reconstructed after the run.
gcloud storage ls --long --recursive "gs://$BUCKET_NAME" \
  > "$EVIDENCE_DIR/gcs_inventory.txt"

gcloud storage cat "gs://$BUCKET_NAME/snapshots/audit.jsonl" \
  > "$EVIDENCE_DIR/durable_audit_raw.jsonl"

gcloud storage cat "gs://$BUCKET_NAME/snapshots/memory.json" \
  > "$EVIDENCE_DIR/durable_memory_snapshot.json"

cat > "$EVIDENCE_DIR/window.txt" <<EOF
project_id=$PROJECT_ID
region=$REGION
instance_name=$INSTANCE_NAME
bucket_name=$BUCKET_NAME
start_utc=$START_UTC
end_utc=$END_UTC
exported_at_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)
EOF

python3 scripts/validate_cloud_logging_export.py \
  "$EVIDENCE_DIR/cloud_run_instance_raw.json" \
  --start "$START_UTC" \
  --end "$END_UTC" \
  --output "$EVIDENCE_DIR/validation_summary.txt"

set -- \
  "$EVIDENCE_DIR/cloud_run_instance_raw.json" \
  "$EVIDENCE_DIR/scheduled_jobs_raw.json" \
  "$EVIDENCE_DIR/recovery_raw.json" \
  "$EVIDENCE_DIR/recovery_extraction_note.txt" \
  "$EVIDENCE_DIR/errors_raw.json" \
  "$EVIDENCE_DIR/final_instance_description.json" \
  "$EVIDENCE_DIR/durable_audit_raw.jsonl" \
  "$EVIDENCE_DIR/durable_memory_snapshot.json"

if [ -f "$EVIDENCE_DIR/scheduler_recovery.txt" ]; then
  set -- "$@" "$EVIDENCE_DIR/scheduler_recovery.txt"
fi

if python3 scripts/scan_evidence_secrets.py "$@" \
  > "$EVIDENCE_DIR/secret_scan.txt" 2>&1; then
  cat "$EVIDENCE_DIR/secret_scan.txt"
else
  cat "$EVIDENCE_DIR/secret_scan.txt" >&2
  exit 1
fi

echo "Export complete: $EVIDENCE_DIR"
