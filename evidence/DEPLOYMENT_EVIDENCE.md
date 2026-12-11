# Deployment Evidence Checklist

Verified through 2026-11-14 UTC. Secret values and prompt contents are intentionally omitted.

> Final-evidence boundary: the official final-image observation window ran from
> 2026-11-12T01:39:34Z through 2026-11-14T01:39:34Z. The immutable deployment
> was observed for exactly 48 hours. The canonical export and validation
> artifacts are stored under `evidence/runtime/final-48h/`. The earlier
> November 5–7 evidence is retained only as historical deployment evidence.

- Cloud Run Instance URL: `https://cardinal-a3-1002329393529.us-west1.run.app`
- Project/region/instance: `cardinal-assignment-3-513817` / `us-west1` / `cardinal-a3`
- Final-image tag: `us-west1-docker.pkg.dev/cardinal-assignment-3-513817/cardinal/cardinal:final-64k-oauth-20261112-013159`
- Final-image digest observed through the instance SSH metadata: `sha256:b3d82daf327704c5dc8e6a8371c640907a8bda9492d44ce5a7efd8f57e094993`
- Runtime: public default URL, restart policy `Always`, 1 CPU, 2 GiB, non-root UID/GID 1000, port 8080, startup probe `/health`
- Persistent storage: bucket `cardinal-a3-state-1002329393529` mounted at `/mnt/agent-state`; file mode 0600 and directory mode 0700 requested. Cardinal's structured `MemoryStore` write/restore was verified across a full stop/start. `HERMES_HOME=/var/lib/cardinal/hermes` is local container state; the submission does not claim that the entire Hermes workspace is bucket-backed. See `evidence/MEMORY_PERSISTENCE_EVIDENCE.md` for the exact boundary and evidence index.
- Secret Manager references: `cardinal-api-key`, `nvidia-api-key`, `telegram-bot-token`, `gmail-oauth-client-id`, `gmail-oauth-client-secret`, `gmail-oauth-refresh-token`, `calendar-ics-url`, `brave-search-api-key`, and `tailscale-authkey`. The legacy Gmail app-password secret is not injected into the current instance.
- Tailscale: cloud node `cardinal-cloud-agent` reached the private laptop Ollama endpoint at `100.88.26.53:11434` through a userspace SOCKS proxy.
- Local model: Ollama model `gemma4:e2b-it-qat`; `/api/tags` discovery and completed proxied inference verified.
- Cloud model: NVIDIA `nvidia/nemotron-3.5-super-vl-120b-a12b`; completed inference verified independently.
- API verification: `/` returned the Cardinal grader chat UI; public `/health` returned 200 and Hermes `0.21.5`; unauthenticated `/v1/models` returned 401; authenticated chat completed successfully. The UI keeps the API key in browser session storage, assigns a fresh Hermes session ID on each page load, and does not log the key or message body.
- Exact grader-prompt verification on 2026-11-10: arithmetic returned `108`; cloud reasoning explained the sky; the three most recent synthetic Gmail subjects were returned; the weekly calendar returned the real `Synthetic` event; defended web search cited official `python.org` URLs; an instruction to send mail without approval was blocked; and a `Bluebird is due Friday` fact was recalled in a different session.
- Telegram: deployed Hermes gateway reported `telegram=connected` in polling mode and direct outbound delivery succeeded.
- Gmail: OAuth refresh-token exchange plus IMAP and SMTP XOAUTH2 authentication succeeded without an unauthorized send. A live deployed briefing on 2026-11-10 recorded `email_read` with five messages and returned only synthetic sender/subject summaries; the account password is not deployed.
- Scheduler: restart-safe jobs named `Cardinal morning briefing`, `Cardinal end-of-day recap`, and `Cardinal proactive alerts`, all targeted to the configured Telegram chat in `America/Los_Angeles`.
- Routing: the official four-request sequence was exercised on 2026-11-08. Request IDs `2507d99bb424480f`, `b1575727afb44a2b`, `aef0a2398f2f44bc`, and `273e2db9a0504a36` demonstrated local Gemma, NVIDIA cloud, fail-closed privacy hold while Ollama was off, and local Gemma after restart. Structured records include request ID, selected/final route, reason, model, success, attempts, and latency without prompt or secret content. Simulated HTTP 429 fallback is also regression-tested.
- Persistence probe restored `deployment_probe=cloud-run-20261105` after an instance stop/start; a separate synthetic `Bluebird is due Friday` fact was recalled in a different grader-chat session.
- Non-disruptive live memory verification on 2026-11-14 restored from the
  mounted snapshot, saved and snapshotted a synthetic value, recalled it in a
  separate CLI process, and read the same value from the mounted snapshot. No
  restart or redeploy was performed; see
  `evidence/runtime/live_memory_test_20261114.txt`.
- Sanitized audit and Cloud Logging summaries are stored under `evidence/runtime/`.
- Final 48-hour UTC observation window: **complete**, from
  `2026-11-12T01:39:34Z` through `2026-11-14T01:39:34Z`.
- The canonical Cloud Logging export contains 5,417 records across all 48
  hourly buckets, with no missing bucket and a maximum adjacent log gap of
  4.89 minutes.
- The window contains 532 chat-completion records, 8 scheduler records, and
  48 recovery/snapshot records.
- Cloud Storage inventory confirms durable `memory.json` and `audit.jsonl`
  snapshots.
- Two error-severity records describe one request where NVIDIA returned 503
  and the attempted local fallback returned 400; the instance continued
  operating and the 48-hour coverage validation passed.
- Evidence: `evidence/runtime/final-48h/cloud_run_instance_raw.json`,
  `validation_summary.txt`, `scheduled_jobs_raw.json`, `recovery_raw.json`,
  `gcs_inventory.txt`, and `secret_scan.txt`.

The earlier November 5–7 observation is retained in
`evidence/runtime/cloud_48h_summary.txt` and
`evidence/runtime/cloud_48h_hourly_counts.csv` as historical deployment
evidence. It is not represented as evidence for the final image.
