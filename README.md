# Cardinal — Privacy-Aware Hybrid AI Assistant

Cardinal is a proactive personal assistant built on **Hermes Agent v0.21.5** (Git tag `v2026.9.24`) with an auditable Python sidecar for task-aware hybrid routing. Hermes supplies its gateway, Telegram integration, Agent Skills-compatible skill loading, and cron surface. Cardinal supplies the graded behaviors that must be explicit and testable: NVIDIA NIM/Gemma 4 routing, calendar intelligence, email approval, briefings, recaps, alerts, memory, security evidence, and Cloud Storage snapshots.

Originally developed for CSCI 599 Assignment 3.

The repository contains no credentials or real personal data. Use only a dedicated temporary email account, a dedicated temporary Google Calendar, and synthetic content.

## Live demo

- **Deployed application:** [Open Cardinal](https://cardinal-a3-1002329393529.us-west1.run.app/)
- **Video walkthrough:** [Watch the Assignment 3 demo](https://drive.google.com/file/d/1nfxcB4kQjWCWaeoNQFJZSlq-73RYy2_p/view?usp=sharing)
- **Health endpoint:** [Check deployment status](https://cardinal-a3-1002329393529.us-west1.run.app/health)

The application is online and reports Hermes Agent `0.21.5`. Chat access requires the private grader API key. Test-account credentials and the grader key must be shared only through a private grading channel—never through GitHub, the README, screenshots, or the demo video. The NVIDIA, Telegram, OAuth, Brave, calendar, and Tailscale secrets must not be shared with graders.

## Implemented requirements

- Cloud primary: NVIDIA NIM via its OpenAI-compatible API.
- Local model: `gemma4:e2b-it-qat` through Ollama; the cloud container uses the Tailscale SOCKS5 proxy explicitly.
- Task-aware routing: privacy-sensitive and simple tasks go local; reasoning-heavy/long-context tasks go cloud; eligible cloud failures fall back locally. Every decision records selected route, final route, reason, attempts, model, result, and latency.
- Local-unavailable policy: non-private local tasks may fall back to the cloud. Privacy-sensitive tasks fail closed: they are held, return a clear retry message, and are never forwarded to a cloud model.
- Reversible failure injection: `FORCE_CLOUD_RATE_LIMIT=true` simulates HTTP 429 without consuming quota.
- Four skills: calendar, email, defended web search, and weather.
- All six Section 2.4 features: morning briefing, end-of-day recap, email integration, proactive alerts, calendar intelligence, and persistent personal knowledge.
- Telegram interface, Hermes cron configuration, append-only operational evidence, and restart-safe snapshots.
- Security: non-root container, narrow runtime state, explicit trust boundaries, injection detection, Telegram allowlist, API bearer authentication, Secret Manager-ready environment, and mandatory one-time email approval plus recipient allowlist.

## Architecture

```text
Telegram -> Hermes gateway/cron -> Cardinal OpenAI-compatible sidecar
                                    |-> NVIDIA NIM (cloud)
                                    |-> SOCKS5 -> Tailscale -> Ollama/Gemma 4
                                    |-> temp IMAP/SMTP + temp Calendar ICS
                                    |-> Open-Meteo + Brave Search/RSS
                                    `-> local active state -> atomic Cloud Storage snapshots
```

Cloud Storage FUSE is not used for SQLite or actively locked state. Cardinal writes locally through a single process writer and atomically copies consistent snapshots to `/mnt/agent-state`. Cardinal's `MemoryStore` is the canonical durable layer for structured personal knowledge: it restores `/mnt/agent-state/snapshots/memory.json` when local instance state is absent. `HERMES_HOME=/var/lib/cardinal/hermes` remains local container state, so this submission does not claim that every Hermes workspace file is bucket-backed. The stop/start, cross-session, and 48-hour snapshot evidence is indexed in [evidence/MEMORY_PERSISTENCE_EVIDENCE.md](evidence/MEMORY_PERSISTENCE_EVIDENCE.md).

## Local setup

Requirements: Python 3.11-3.13, Docker, Ollama, Tailscale, and Google Cloud CLI with beta components for deployment.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
ollama pull gemma4:e2b-it-qat
pytest -q
ruff check src tests
```

Fill `.env` with assignment-only credentials. Cardinal requests a local context of 65,536 tokens by default through `OLLAMA_NUM_CTX=65536`. Keep it at 65,536 or higher, restart Ollama after changing its server configuration, and confirm `ollama ps` shows the intended model. On the laptop, keep Ollama on loopback and use Tailscale Serve:

```bash
tailscale serve --bg --tcp=11434 tcp://127.0.0.1:11434
tailscale serve status
curl --noproxy '*' --fail http://127.0.0.1:11434/api/tags
```

Do not use Funnel. Restrict the tailnet grant so only the tagged cloud identity reaches the laptop on TCP 11434. Confirm the laptop Wi-Fi address cannot reach Ollama.

For standalone development without Hermes:

```bash
RUN_HERMES_GATEWAY=false CARDINAL_TELEGRAM_ENABLED=true uvicorn cardinal.app:app --app-dir src --port 8080
```

For Hermes, the container entrypoint installs [hermes/config.yaml.example](hermes/config.yaml.example) and all four skills into `HERMES_HOME`, then starts the Cardinal sidecar and `hermes gateway run`. When `CONFIGURE_HERMES_CRON=true`, [scripts/configure_hermes.sh](scripts/configure_hermes.sh) idempotently restores the three Hermes jobs after the gateway has loaded its messaging plugins. The custom endpoint is `http://127.0.0.1:8090/v1`; its API key is `ASSISTANT_API_KEY`.

The public Cloud Run port serves `scripts/web_ui.py`, a same-origin grader chat and reverse proxy.
Hermes listens only on `127.0.0.1:8081`; the browser submits `API_SERVER_KEY` as a bearer token.
The proxy does not store or log that key. Approval-gated email sending is not exposed as a web-chat
tool: the installed email skill can read and draft, while actual sending remains restricted to the
application-enforced, recipient-bound approval path used from an approval-capable interface.

## Test integrations

1. Create a separate test mailbox. Cardinal uses Google OAuth 2.0/XOAUTH2 for Gmail IMAP and SMTP. Create a Desktop OAuth client, enable the Gmail API, then authorize the synthetic account locally:

   ```bash
   .venv/bin/python scripts/authorize_gmail_oauth.py \
     /absolute/path/to/client_secret.json
   ```

   The helper writes `.gmail-oauth-token.json` with mode 0600. Copy its client ID, client secret, and refresh token into the three corresponding Secret Manager entries; never commit either JSON file. `EMAIL_PASSWORD` remains only a legacy fallback for non-Google test providers.
2. Create a separate Google Calendar with only synthetic events and put its secret ICS URL in Secret Manager.
3. Create a Telegram bot, press Start, and set only the numeric owner ID in `TELEGRAM_ALLOWED_USER_IDS`.
4. Add allowed test recipients. `EmailSkill.create_draft` produces a short-lived token; `send_approved` is the sole SMTP path and consumes the token once. Scheduled jobs never send.
5. Add `BRAVE_SEARCH_API_KEY`, or leave web search disabled; RSS headlines and Open-Meteo weather require no key.

## Container and deployment

The image runs as UID/GID 1000 with `umask 077`. It pins the Hermes Git tag, copies Tailscale binaries from the official image, starts userspace networking on `127.0.0.1:1055`, and directs only Ollama's HTTP client through that proxy. NIM traffic stays direct.

Create Artifact Registry, a private Cloud Storage bucket, Secret Manager entries, and a least-privilege runtime service account first. Do not place secrets on the command line or in the image. Then:

```bash
export PROJECT_ID=...
export REGION=us-west1
export INSTANCE_NAME=cardinal-a3
export IMAGE_URL=us-west1-docker.pkg.dev/$PROJECT_ID/cardinal/cardinal:v1
export BUCKET_NAME=...
export SERVICE_ACCOUNT=cardinal-runtime@$PROJECT_ID.iam.gserviceaccount.com
./scripts/deploy.sh
```

The script uses `gcloud beta run instances deploy` (not `gcloud run deploy`), rejects currently excluded regions, attaches a 2 GiB instance, and mounts the bucket with UID 1000 and modes 0600/0700. Configure secrets through the current Cloud Run Instances Secret Manager surface after checking `gcloud beta run instances deploy --help` for the installed CLI version.

## Advanced integration — public Hermes skill

The original `cardinal-safe-email-guard` skill is published as a public Hermes tap at [Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills](https://github.com/Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills), pinned for grading at commit `a2c53a5331e7d1ec11561a9025d73bfe7d027ed8`.

```bash
hermes skills tap add Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills
hermes skills install Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills/cardinal-safe-email-guard
```

A clean-profile install, Hermes security scan, and real synthetic invocation are recorded in [evidence/ADVANCED_INTEGRATION.md](evidence/ADVANCED_INTEGRATION.md). The repository itself is a valid tap; a direct link to `SKILL.md` is not used as a substitute for publication.

## Verification

Current clean-environment verification: **24 tests pass**, Ruff reports no findings, and Python compilation succeeds. Historical deployment evidence in `PROCESS_LOG.md` records the exact results observed for earlier deployed images.

Reproduce the endpoint checks with:

```bash
curl https://INSTANCE_URL/
curl https://INSTANCE_URL/health
curl -H "Authorization: Bearer $ASSISTANT_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Extract a one-line summary"}]}' \
  https://INSTANCE_URL/v1/chat/completions
```

Run one private task (local), one reasoning task (cloud), and one simulated 429 fallback. Check the responding model and `state/audit.jsonl`. Run morning, recap, and alert jobs; confirm Telegram delivery. For memory, use `cardinal remember project="Project Cardinal"`, `cardinal snapshot`, and `cardinal recall project`. The submitted evidence already records both cross-session recall and a full stop/start restore; do not restart or redeploy the grading instance merely to repeat that proof.

Every model request also emits sanitized structured JSON to stdout for Cloud Logging. It contains a
request ID, route, reason, model, success flag, and latency, but never prompt text. During the Zoom
video, run `scripts/routing_log.sh` within 30 minutes of the four required requests.

The official final-image evidence window ran from
2026-11-12T01:39:34Z through 2026-11-14T01:39:34Z. The canonical Cloud Logging
export contains 5,417 records across all 48 hourly buckets, with no missing
bucket and a maximum adjacent log gap of 4.89 minutes. It includes 532 chat
executions, 8 scheduler records, and 48 recovery/snapshot records. The raw
export and validation artifacts are stored under
`evidence/runtime/final-48h/`.

The earlier November 5–7 observation is retained as historical deployment
evidence and is not represented as evidence for the final image. To regenerate
the local audit summary:

```bash
./scripts/collect_evidence.sh
cat evidence/runtime/summary.txt
```

The local summary and the Cloud Logging exports serve different purposes. The
final-image validation is documented in
`evidence/runtime/final-48h/validation_summary.txt`; the earlier
`evidence/runtime/cloud_48h_summary.txt` is historical. Never fabricate missing
evidence.

## Submission checklist

- [Complete] Final-image 48-hour evidence: see
  `evidence/runtime/final-48h/validation_summary.txt` and
  `evidence/DEPLOYMENT_EVIDENCE.md`.
- [Complete] Measured model comparison: see `reports/PERFORMANCE_COMPARISON.md`.
- [Complete] Threat model, controls, and three injection tests: see `SECURITY_AUDIT.md`.
- [Complete] Detailed development and AI-attribution narrative: see `PROCESS_LOG.md`.
- [Complete] Gmail OAuth/XOAUTH2: refresh-token exchange and live Cloud Run IMAP read verified on 2026-11-10.
- [Complete] Durable structured memory: stop/start restore, cross-session recall,
  Cloud Storage objects, final-window snapshot events, and the non-disruptive
  2026-11-14 live verification are indexed in
  `evidence/MEMORY_PERSISTENCE_EVIDENCE.md`.
- Record the single updated Zoom demonstration using `ZOOM_VIDEO_SCRIPT.md`; it replaces the old 5-7 minute demo and must be no longer than 12 minutes.
- [Complete] Public Hermes tap, pinned commit, fresh-install transcript, safety-scan result, and actual invocation: see [evidence/ADVANCED_INTEGRATION.md](evidence/ADVANCED_INTEGRATION.md).
- Supply grader credentials privately in Brightspace, never in the ZIP or video.

## Attribution

The project uses public interfaces documented by [Hermes Agent](https://hermes-agent.nousresearch.com/docs), [Tailscale's Cloud Run guide](https://tailscale.com/docs/install/cloud/cloudrun), [Cloud Run Instances](https://docs.cloud.google.com/run/docs/instances/create-and-manage-instances), [NVIDIA NIM](https://build.nvidia.com), [Ollama](https://ollama.com), and [Open-Meteo](https://open-meteo.com). No external project source code was copied into the custom modules.
