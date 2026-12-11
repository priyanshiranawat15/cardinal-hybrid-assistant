#!/bin/sh
set -eu

hermes_cli="/opt/hermes-venv/bin/hermes"
telegram_chat="${TELEGRAM_HOME_CHANNEL:-${TELEGRAM_ALLOWED_USERS:-${TELEGRAM_ALLOWED_USER_IDS:-}}}"
telegram_chat="${telegram_chat%%,*}"

if [ -z "$telegram_chat" ]; then
  echo "TELEGRAM_HOME_CHANNEL or a Telegram allowlist is required for scheduled delivery" >&2
  exit 1
fi

jobs="$($hermes_cli cron list 2>&1 || true)"

if ! printf '%s\n' "$jobs" | grep -Fq "Cardinal morning briefing"; then
  "$hermes_cli" cron create "30 7 * * *" \
    "Use the terminal tool to run: cardinal briefing. Deliver its exact output." \
    --deliver "telegram:$telegram_chat" \
    --skill calendar-intelligence --skill safe-email --skill local-weather \
    --skill defended-web-search --name "Cardinal morning briefing"
fi

if ! printf '%s\n' "$jobs" | grep -Fq "Cardinal end-of-day recap"; then
  "$hermes_cli" cron create "0 18 * * *" \
    "Use the terminal tool to run: cardinal recap. Deliver its exact output." \
    --deliver "telegram:$telegram_chat" \
    --skill calendar-intelligence --name "Cardinal end-of-day recap"
fi

if ! printf '%s\n' "$jobs" | grep -Fq "Cardinal proactive alerts"; then
  "$hermes_cli" cron create "every 10m" \
    "Use the terminal tool to run: cardinal alerts. Deliver only non-empty alert output." \
    --deliver "telegram:$telegram_chat" --skill calendar-intelligence \
    --name "Cardinal proactive alerts"
fi

"$hermes_cli" cron list
