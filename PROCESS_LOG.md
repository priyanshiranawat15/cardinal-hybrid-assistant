# Process Log

## AI tools used

- **OpenAI Codex desktop agent (GPT-5 family; exact hosted revision was not displayed):** requirements extraction, architecture, source-code scaffolding, tests, documentation, deployment debugging, evidence collection, and preparation of the public Hermes skill tap.
- No other LLM generated material included in the submitted Assignment 3 source or reports. Ordinary tools used during verification included `pytest`, Ruff, Docker/Cloud Build, `gcloud`, Ollama, Tailscale, `curl`, and Google Cloud Logging; these are not LLMs.

## Development narrative

I started with an empty Assignment 3 directory and asked Codex, “I want you to complete the entire project.” I supplied the assignment, setup, and deployment PDFs and required Codex to distinguish binding requirements from optional recommendations. Codex mapped the rubric to a Hermes-based architecture: a small OpenAI-compatible Cardinal sidecar performs task-aware routing, safety enforcement, memory snapshots, and integrations, while Hermes supplies the gateway, Telegram connection, skills, and cron surface. I selected NVIDIA Nemotron as the cloud model and Gemma 4 E2B through Ollama and Tailscale as the private local route.

The first implementation added four skills, synthetic personalization, Gmail/Calendar/weather/search adapters, audit logging, and tests. My prompts “what all is left to do?” and “do all the necessary steps and do the deployment” drove the live-integration and deployment phases. Provider testing exposed a privacy-classifier false positive, so the matching terms were narrowed and regression-tested. Container testing also showed that Hermes had to be installed from its pinned editable source with messaging extras. During deployment, two startup attempts failed because the pinned Hermes release did not accept the current documentation’s timezone flag and because simultaneous cron bootstrapping delayed Telegram plugin loading. I removed the incompatible flag and delayed idempotent schedule restoration until the gateway was ready.

I then verified both model paths, Telegram polling, three scheduled jobs, Secret Manager injection, and Cloud Storage restoration after a full stop/start. My prompt “complete the advanced integration” produced the original public-tap skill `cardinal-safe-email-guard`. A clean Hermes install initially blocked literal attack examples, so I replaced them with semantic categories, published commit `a2c53a5`, and repeated the fresh install and invocation successfully. I kept elapsed-time and video requirements explicit instead of representing them as completed before evidence existed.

## Chronological implementation record

### 2026-11-04 - requirements, credentials, and local architecture

- Parsed the assignment, setup, and deployment documents into a requirement checklist. I chose Hermes, NVIDIA Nemotron, local Gemma 4 E2B, Telegram, Gmail/Google Calendar test accounts, Brave Search, Open-Meteo, Tailscale, Cloud Run Instances, Cloud Storage, Secret Manager, and Artifact Registry.
- Created only synthetic assignment data. I configured a dedicated Telegram bot and a dedicated Gmail/Calendar account, exposed the calendar through a secret ICS URL, and kept every credential out of source control and `.env.example`. Gmail initially used an app password, then moved to OAuth/XOAUTH2 as documented in the November 10 entry below.
- Installed and verified `gemma4:e2b-it-qat`, Tailscale Serve to loopback Ollama, and the four required skills. I added SOUL/USER/MEMORY files and the private-task routing policy.
- Built unit tests for API authentication, routing, memory, calendar reasoning, prompt-injection detection, and email approval. Early test failures revealed that broad words such as “private local model” could accidentally mark architecture questions as private; I narrowed the classifier and added a regression test.

### 2026-11-05 - cloud resources, production deployment, and advanced integration

- Created project `cardinal-assignment-3-513817`, enabled the required APIs, created the `cardinal` Artifact Registry repository, private bucket `cardinal-a3-state-1002329393529`, and least-privilege runtime service account.
- Added seven Secret Manager secrets plus the independently generated grader/API key. The Cloud Run Instance receives only secret references; no secret value is present in the image, repository, deployment evidence, or video script.
- Repaired two container defects found by real startup tests: Hermes needed its pinned editable source and `messaging` extra, and the v0.21.5 gateway needed configuration compatible with that release. I delayed cron restoration until Telegram plugins were loaded.
- Deployed `cardinal-a3` in `us-west1`, verified the public URL, bearer enforcement, non-root identity, GCS FUSE mount modes, Telegram polling, both model providers, three schedules, and persistence after a full stop/start.
- Published the original `cardinal-safe-email-guard` tap publicly. The first safety scan rejected literal attack text inside its documentation. I replaced literal strings with semantic attack categories, published version 1.0.1 at commit `a2c53a5331e7d1ec11561a9025d73bfe7d027ed8`, then repeated installation and invocation from a fresh Hermes home. The second scan returned `SAFE` and the skill produced a draft without sending or disclosing secrets.
- Began the formal 48-hour observation window at 2026-11-05T20:20:45Z only after health, routing, schedules, and persistence were working.

### 2026-11-06 to 2026-11-07 - continuous-operation observation

- Left the instance, laptop Ollama endpoint, Tailscale path, Telegram gateway, and recurring schedules running. Cloud logs show ongoing health/model activity and GCS FUSE maintenance throughout the interval.
- Closed the exact 48-hour window at 2026-11-07T20:20:45Z. A bounded Cloud Logging query returned 3,309 instance records in every one of the 49 UTC hour buckets touched by the inclusive interval. A second query found 586 chat executions; the maximum adjacent gap was 11.84 minutes. These measurements are preserved in `evidence/runtime/cloud_48h_summary.txt`.

### 2026-11-08 - updated grader workflow and final hardening

- Read the updated grader-access/local-Gemma documents. They replaced the old 5-7 minute video with one Zoom recording of at most 12 minutes and required the four requests to pass through the deployed cloud agent. I replaced the recording plan accordingly.
- Added a same-origin root web UI for graders. It proxies to Hermes on loopback, keeps the bearer key only in `sessionStorage`, creates a fresh in-memory Hermes session ID on page load, and logs neither keys nor prompts. `/health` remains public while model endpoints require the bearer key.
- Fixed routing to inspect only the latest user-authored message, because Hermes prepends a large system prompt that otherwise misclassified short requests as long context. Added bounded local transport retries for first-contact Tailscale/DERP discovery.
- Ran the official sequence live: arithmetic to local Gemma; step-by-step sky explanation to NVIDIA; confidential request held while Ollama was stopped; confidential request back to local Gemma after Ollama restarted. Cloud logs recorded request IDs, reason, model, outcome, and latency without prompt text.
- Added explicit `selected=local` and `final=held` fields to fail-closed route results and added a regression assertion. The suite then reported 21 passing tests. Google Cloud Build produced digest `sha256:d76c13d3e458f17a6e192e6d917a156a34194cc1c9c749c37bb46d206ab6cb91`; the existing instance was updated without changing its URL or secret configuration. Post-deploy checks returned 200 from both `/` and `/health`.

### 2026-11-10 - Gmail OAuth migration and final live verification

- Recovered the dedicated synthetic Gmail account and created a Google Desktop OAuth client in project `cardinal-assignment-3-513817`. The authorization helper used PKCE and a loopback callback to obtain offline access without displaying the refresh token. The local client JSON and generated token JSON are ignored and excluded from the submission.
- Replaced the deployed Gmail app-password reference with separate Secret Manager values for the OAuth client ID, client secret, and refresh token. Cardinal now refreshes short-lived access tokens and authenticates to Gmail IMAP/SMTP with XOAUTH2; password authentication remains only a legacy fallback for other test providers.
- Added regression coverage for the XOAUTH2 IMAP exchange and confirmed both Gmail IMAP and SMTP XOAUTH2 authentication without sending a message. Rebuilt the image in Cloud Build and updated the existing Cloud Run Instance without changing its URL.
- Verified the deployed runtime using process 1's actual secret environment: the briefing read one synthetic calendar event and five unread Gmail messages, recorded `email_read` with `message_count=5`, and returned synthetic sender/subject summaries. No token, password, message body, or client secret was printed.
- The final audited image copied the synthetic SOUL/USER profile into the live Hermes home, preserved a stable browser session identifier, recorded model-route activity for recaps, and added a job-name run-now helper so stale cron IDs cannot break the video procedure. The final automated suite reported 25 passing tests with one third-party Starlette deprecation warning; Ruff and shell syntax checks passed. The final 64K/OAuth deployment used tag `final-64k-oauth-20261112-013159`; the live instance reported immutable digest `sha256:b3d82daf327704c5dc8e6a8371c640907a8bda9492d44ce5a7efd8f57e094993`, and the same public Instance URL passed the official email, calendar, memory, approval, local-route, and cloud-route prompts.

## AI-generated code attribution

- `src/cardinal/router.py` - initial task classifier, NVIDIA/Ollama provider adapters, simulated-429 path, and structured route evidence drafted by Codex; refined after live provider tests and a false-positive classification.
- `src/cardinal/security.py` - prompt-injection scanning and recipient-bound, expiring, one-time approval gate drafted by Codex; verified with replay, wrong-token, wrong-recipient, and three injection tests.
- `src/cardinal/assistant.py` - briefing, recap, proactive-alert, heartbeat, memory, and Telegram scaffolding drafted by Codex; deployment uses Hermes as the production Telegram gateway.
- `src/cardinal/integrations.py` - dedicated-calendar ICS, OAuth/XOAUTH2 read-only Gmail IMAP, approval-gated SMTP, Open-Meteo, and defended Brave Search adapters drafted by Codex and exercised with synthetic accounts.
- `src/cardinal/memory.py` - serialized local state, append-only journal, atomic snapshot, and Cloud Storage restoration drafted by Codex and verified across an Instance stop/start.
- `src/cardinal/app.py`, `src/cardinal/config.py`, and `src/cardinal/cli.py` - API surface, validated runtime settings, health/admin endpoints, and verification CLI drafted by Codex.
- `tests/` - unit/API regression suite drafted by Codex from the rubric and expanded when deployment defects were found.
- `Dockerfile`, `scripts/entrypoint.sh`, `scripts/deploy.sh`, and `scripts/configure_hermes.sh` - deployment scaffolding drafted by Codex, then corrected through real Cloud Build and Cloud Run Instances startup tests.
- `skills/`, `personalization/`, `SECURITY_AUDIT.md`, `reports/`, `DEMO_SCRIPT.md`, and evidence worksheets - initial drafts produced by Codex and checked against the assignment requirements.
- `advanced-integration/cardinal-hermes-skills/` - original `cardinal-safe-email-guard` tap content drafted by Codex at my request and reviewed for synthetic-data-only behavior; public tap [Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills](https://github.com/Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills), pinned at commit `a2c53a5331e7d1ec11561a9025d73bfe7d027ed8`.

No third-party application code was copied verbatim. Deployment patterns were adapted from the official [Cloud Run Instances](https://docs.cloud.google.com/run/docs/instances/create-and-manage-instances), [Cloud Storage volume mount](https://docs.cloud.google.com/run/docs/instances/cloud-storage-volume-mounts), [Tailscale on Cloud Run](https://tailscale.com/docs/install/cloud/cloudrun), [NVIDIA OpenAI-compatible API](https://docs.api.nvidia.com/nim/reference/nvidia-nim-for-developers), and [Hermes Agent](https://github.com/NousResearch/hermes-agent) documentation; the matching code comments use the assignment's required `Adapted from <URL> — <rationale>` format. Hermes itself is an attributed upstream dependency pinned to tag `v2026.9.24`; it is not represented as student-authored code.

## Verification narrative

I did more than run generated code once. Ruff completed with no findings, Python compilation and shell syntax checks succeeded, and `pytest -q` reported 25 passing tests. Tests cover authentication, Gmail XOAUTH2, task classification, user-message isolation from the Hermes system prompt, cloud-to-local simulated-429 fallback, fail-closed private routing and explicit held evidence, calendar conflicts and gaps, durable memory restoration, approval-token binding and replay denial, and three distinct prompt-injection attempts. I also performed secret-pattern and repository-content reviews before deployment. For the advanced integration, I added the public tap to an empty Hermes profile, installed its pinned commit, required a `SAFE` scan verdict, and invoked the installed skill against a synthetic attack; the sanitized transcript is in `evidence/ADVANCED_INTEGRATION.md`.

The production container was built by Google Cloud Build and deployed with the `gcloud beta run instances` command family, not as an ordinary Cloud Run service. I verified the non-root UID/GID startup report, restricted mount modes, Secret Manager references, root grader UI, public `/health`, unauthenticated 401 behavior, and authenticated model access. Independent live calls confirmed NVIDIA Nemotron and private Gemma through the Tailscale userspace SOCKS route, including responding model identities and routing reasons. A harmless memory value survived a full Instance stop/start through the Cloud Storage snapshot. Hermes reported both `api_server` and `telegram` connected, and its restart-safe configuration recreated the morning briefing, end-of-day recap, and ten-minute proactive-alert jobs with Telegram delivery targets. The 48-hour result is based on complete intermediate Cloud Logging coverage rather than inferred from only the start and end timestamps.

## What I learned

AI was effective at producing a broad first implementation, but current provider behavior and version differences still required live testing: the deployed Hermes release differed from newer documentation, competing startup processes caused a failure that static review did not predict, and the real Hermes system prompt changed routing input size. I learned to distinguish configuration from evidence: both models, schedules, persistence, approval controls, root grader access, and the full elapsed observation window had to execute successfully before I could claim them. The remaining human responsibilities are recording the Zoom video and privately submitting credentials; neither can be honestly replaced by generated text.
