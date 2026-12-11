# Local Verification - 2026-11-05

Executed with the locked project dependencies under Python 3.12.2 before handoff:

```text
ruff check src tests
All checks passed!

pytest -q
21 passed, 1 third-party Starlette deprecation warning

python -m compileall -q src tests
completed successfully

sh -n scripts/*.sh
completed successfully

uvicorn smoke test
GET /healthz -> 200 {"status":"ok","assistant":"Cardinal"}
unauthenticated POST /v1/chat/completions -> 401
graceful startup/shutdown completed successfully
```

The pinned Hermes tag `v2026.9.24` was inspected against its source. Its example configuration loads successfully with the custom Cardinal endpoint, 262,144-token advertised hybrid context, local terminal backend, and Telegram enabled; Hermes reported no configuration-structure issues.

The local container image built successfully after correcting two build/runtime defects found by the smoke test: Hermes must be installed with `uv sync --frozen --extra messaging` rather than as a wheel, and its editable pinned source must remain at `/build/hermes-agent`. Final local image evidence:

```text
image: sha256:d4462f326ffea061ef60ae38a8ba6a21c1a9a89f41f3fc6e029ed5d4f233fd7b
size: 303223858 bytes
configured user: 1000:1000
runtime identity: uid=1000(cardinal) gid=1000(cardinal)
Hermes Agent v0.21.5 (2026.9.24), Python 3.12.16
GET /healthz -> 200
GET /v1/models with bearer -> cardinal-hybrid
Hermes terminal backend -> local
Cardinal CLI -> available
four installed SKILL.md files -> present
```

The production-mode image was also started with `RUN_HERMES_GATEWAY=true`. The Hermes API server connected to the Cardinal sidecar on port 8090, `/health` returned `status=ok`, and authenticated `/health/detailed` reported configuration, model, state database, disk, and API server checks as healthy. Telegram alone was degraded because its real token and allowlist were intentionally excluded from this local smoke container.

Live local checks passed for Nemotron, Gemma through the private Tailscale endpoint, Gmail IMAP read-only access, Google Calendar ICS with a conflict, Brave Search, Open-Meteo, persistent memory restore, briefing, recap, proactive alert, scheduler registration, mocked-429 fallback, and non-root container isolation. No email was sent.

Cloud deployment was subsequently completed at `https://cardinal-a3-1002329393529.us-west1.run.app`. The final root path serves the grader chat UI and `/health` reports Hermes `0.21.5`. Cloud inference, private Gemma, fail-closed private handling while Ollama was unavailable, and recovery after Ollama restart were exercised in one live sequence. Durable memory also survived a full Instance stop/start.

The required 48-hour observation window completed at 2026-11-07T20:20:45Z. The sanitized Cloud Logging query found 3,309 instance records in all 49 touched UTC hour buckets and 586 chat executions with a maximum adjacent gap of 11.84 minutes. On 2026-11-10 the final audited image was rebuilt and redeployed at immutable digest `sha256:e321c65cd21a53cbd015d806c62a57ecad84492f2509568a15fc722e8ff5d6ac`; root and health checks both returned 200 after deployment, and the exact live email, calendar, memory, search, approval, local-route, and cloud-route checks passed.
