#!/bin/sh
# Sanitized routing evidence for the Assignment 3 Zoom video.
set -eu

project_id="${PROJECT_ID:-cardinal-assignment-3-513817}"

gcloud logging read \
  'jsonPayload.kind="route_decision" OR jsonPayload.kind="model_call" OR jsonPayload.kind="route_result"' \
  --project="$project_id" --freshness=30m --order=desc --limit=40 \
  --format='table(timestamp.date("%H:%M:%S"),jsonPayload.kind,jsonPayload.requestId,jsonPayload.target,jsonPayload.servedModel,jsonPayload.reason,jsonPayload.succeeded,jsonPayload.latencyMs)'
