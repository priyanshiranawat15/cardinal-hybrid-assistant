#!/bin/sh
set -eu

project_id="${PROJECT_ID:-cardinal-assignment-3-513817}"
instance_url="${INSTANCE_URL:-https://cardinal-a3-1002329393529.us-west1.run.app}"
api_key="$(gcloud secrets versions access latest --secret=cardinal-api-key --project="$project_id")"
trap 'unset api_key' EXIT HUP INT TERM
started_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

call_route() {
  label="$1"
  prompt="$2"
  printf '\n%s\n' "$label"
  curl --fail --silent --show-error \
    -H "Authorization: Bearer $api_key" \
    -H 'Content-Type: application/json' \
    -d "$(jq -cn --arg prompt "$prompt" '{messages:[{role:"user",content:$prompt}],max_tokens:500}')" \
    "$instance_url/v1/chat/completions" \
    | jq '{gateway: .model, response_preview: (.choices[0].message.content | if length > 320 then .[0:320] + "..." else . end)}'
}

printf 'Live Cloud Run Instance: %s\n' "$instance_url"
curl --fail --silent --show-error "$instance_url/health"
printf '\n'

call_route 'LOCAL / PRIVATE REQUEST' \
  'Summarize this private email body locally only in one sentence: The synthetic project check-in is Friday at 2 PM.'

call_route 'CLOUD / REASONING REQUEST' \
  'Compare cloud and local assistant architectures. Analyze privacy, latency, and availability, then recommend a hybrid routing strategy in exactly two sentences.'

printf '\nSAVING APPEND-ONLY ROUTE EVIDENCE\n'
curl --fail --silent --show-error \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Use the terminal tool to run exactly: cardinal snapshot. After it succeeds, return only snapshot-complete."}],"max_tokens":200}' \
  "$instance_url/v1/chat/completions" >/dev/null

printf '\nAUDIT PROOF FOR THIS LIVE RUN\n'
gcloud storage cat "gs://cardinal-a3-state-1002329393529/snapshots/audit.jsonl" \
  | jq -s --arg start "$started_at" '
      map(select(
        .event == "route_completed"
        and ((.timestamp[0:19] + "Z") >= $start)
      ))
      | group_by(.final)
      | map(last)
      | .[]
      | {timestamp, selected, final, reason, attempts, model, latency_seconds}
    '
