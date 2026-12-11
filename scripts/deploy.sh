#!/bin/sh
# Adapted from https://docs.cloud.google.com/run/docs/instances/create-and-manage-instances — deploy a long-running Cloud Run Instance with a default HTTPS URL.
# Adapted from https://docs.cloud.google.com/run/docs/instances/cloud-storage-volume-mounts — mount the private Cloud Storage bucket with restricted UID and file modes.
set -eu
: "${PROJECT_ID:?set PROJECT_ID}"
: "${REGION:?set REGION (not us-central1/us-east1/europe-west1)}"
: "${INSTANCE_NAME:?set INSTANCE_NAME}"
: "${IMAGE_URL:?set IMAGE_URL}"
: "${BUCKET_NAME:?set BUCKET_NAME}"
: "${SERVICE_ACCOUNT:?set SERVICE_ACCOUNT}"
: "${ENV_VARS_FILE:=.deploy.env.yaml}"

case "$REGION" in us-central1|us-east1|europe-west1) echo "Region excluded by current Cloud Run Instances docs" >&2; exit 2;; esac

gcloud builds submit --project "$PROJECT_ID" --tag "$IMAGE_URL" .
gcloud beta run instances deploy "$INSTANCE_NAME" \
  --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE_URL" \
  --service-account "$SERVICE_ACCOUNT" --port 8080 --memory 2Gi --cpu 1 \
  --public --restart-policy=always --default-url \
  --startup-probe="initialDelaySeconds=10,timeoutSeconds=5,periodSeconds=10,failureThreshold=30,httpGet.port=8080,httpGet.path=/health" \
  --clear-volumes \
  --add-volume "mount-path=/mnt/agent-state,type=cloud-storage,bucket=${BUCKET_NAME},readonly=false,mount-options=uid=1000;gid=1000;file-mode=600;dir-mode=700" \
  --env-vars-file "$ENV_VARS_FILE" \
  --set-secrets "ASSISTANT_API_KEY=cardinal-api-key:latest,API_SERVER_KEY=cardinal-api-key:latest,NVIDIA_API_KEY=nvidia-api-key:latest,TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,GMAIL_OAUTH_CLIENT_ID=gmail-oauth-client-id:latest,GMAIL_OAUTH_CLIENT_SECRET=gmail-oauth-client-secret:latest,GMAIL_OAUTH_REFRESH_TOKEN=gmail-oauth-refresh-token:latest,CALENDAR_ICS_URL=calendar-ics-url:latest,BRAVE_SEARCH_API_KEY=brave-search-api-key:latest,TAILSCALE_AUTHKEY=tailscale-authkey:latest"
gcloud beta run instances describe "$INSTANCE_NAME" --project "$PROJECT_ID" --region "$REGION"
