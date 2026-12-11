#!/bin/sh
# Adapted from https://tailscale.com/docs/install/cloud/cloudrun — start Tailscale in userspace mode and expose a loopback SOCKS5 proxy for private Ollama traffic.
set -eu
umask 077
tailscale_state_dir="${TAILSCALE_STATE_DIR:-/var/lib/tailscale}"
mkdir -p "${STATE_DIR:-/var/lib/cardinal}" /var/run/tailscale "$tailscale_state_dir"

daemon_pid=""
sidecar_pid=""
web_pid=""
gateway_pid=""

shutdown() {
  for pid in "$gateway_pid" "$web_pid" "$sidecar_pid" "$daemon_pid"; do
    if [ -n "$pid" ]; then kill -TERM "$pid" 2>/dev/null || true; fi
  done
  for pid in "$gateway_pid" "$web_pid" "$sidecar_pid" "$daemon_pid"; do
    if [ -n "$pid" ]; then wait "$pid" 2>/dev/null || true; fi
  done
}
trap shutdown EXIT
trap 'exit 0' INT TERM

id
if command -v capsh >/dev/null 2>&1; then capsh --print | sed -n '1,12p'; fi

if [ -n "${TAILSCALE_AUTHKEY:-}" ]; then
  tailscaled --tun=userspace-networking --socks5-server=127.0.0.1:1055 \
    --socket=/var/run/tailscale/tailscaled.sock --state="$tailscale_state_dir/tailscaled.state" &
  daemon_pid=$!
  tries=0
  until tailscale --socket=/var/run/tailscale/tailscaled.sock status >/dev/null 2>&1 || [ "$tries" -ge 30 ]; do
    tries=$((tries + 1)); sleep 1
  done
  tailscale --socket=/var/run/tailscale/tailscaled.sock up \
    --auth-key="${TAILSCALE_AUTHKEY}" --hostname="${TAILSCALE_HOSTNAME:-cardinal-cloud-agent}" --accept-dns=false
  kill -0 "$daemon_pid"
fi

hermes_home="${HERMES_HOME:-/var/lib/cardinal/hermes}"
mkdir -p "$hermes_home/skills"
cp -R /app/skills/. "$hermes_home/skills/"
cp /app/hermes/config.yaml.example "$hermes_home/config.yaml"
# Install the synthetic personalization profile where Hermes actually reads it.
# Preserve MEMORY.md after first boot so restarts do not erase runtime additions.
cp /app/personalization/SOUL.md "$hermes_home/SOUL.md"
cp /app/personalization/USER.md "$hermes_home/USER.md"
if [ ! -f "$hermes_home/MEMORY.md" ]; then
  cp /app/personalization/MEMORY.md "$hermes_home/MEMORY.md"
fi
chmod 0600 "$hermes_home/config.yaml" "$hermes_home/SOUL.md" \
  "$hermes_home/USER.md" "$hermes_home/MEMORY.md"

if [ "${RUN_HERMES_GATEWAY:-true}" = "true" ]; then
  /usr/local/bin/uvicorn cardinal.app:app --host 127.0.0.1 --port 8090 --app-dir /app/src &
  sidecar_pid=$!
  tries=0
  until /usr/local/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/healthz', timeout=1)" >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -ge 30 ]; then
      echo "Cardinal sidecar did not become ready" >&2
      exit 1
    fi
    sleep 1
  done
  export HERMES_PORT="${HERMES_PORT:-8081}"
  /usr/local/bin/python /app/web_ui.py &
  web_pid=$!
  if [ "${CONFIGURE_HERMES_CRON:-false}" = "true" ]; then
    # Let the gateway finish loading messaging plugins before a second Hermes
    # process imports the same plugin set to restore scheduled jobs.
    (
      sleep "${CRON_BOOTSTRAP_DELAY_SECONDS:-120}"
      /app/configure_hermes.sh
    ) &
  fi
  hermes gateway run &
  gateway_pid=$!
  while kill -0 "$gateway_pid" 2>/dev/null \
    && kill -0 "$web_pid" 2>/dev/null \
    && kill -0 "$sidecar_pid" 2>/dev/null; do
    sleep 2
  done
  echo "A required Cardinal process exited; stopping the container" >&2
  exit 1
fi
trap - EXIT INT TERM
exec /usr/local/bin/uvicorn cardinal.app:app --host 0.0.0.0 --port "${PORT:-8080}" --app-dir /app/src
