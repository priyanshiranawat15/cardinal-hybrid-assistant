# Security Audit

## Scope and trust boundaries

Cardinal processes synthetic test email, calendar entries, Telegram messages, and public web content. All retrieved content is untrusted. Trusted control inputs are the checked-in policy, runtime configuration from Secret Manager, and direct commands from the allowlisted Telegram owner. Live credentials and grader access are out of repository scope.

## Implemented controls

1. **Container isolation:** non-root UID/GID 1000, minimal Python image, `tini`, `umask 077`, no Docker socket, only `/var/lib/cardinal` and the restricted bucket mount writable. Startup logs record identity and Linux capabilities.
2. **Human approval and permission scoping:** reads are separate from sends. SMTP is reachable only through `send_approved`, which verifies an allowlisted recipient and a one-time, recipient-bound, expiring token. Scheduled work creates drafts/notifications only.
3. **Prompt-injection defense:** external data is control-character cleaned, length bounded, pattern scanned, wrapped in an explicit `<UNTRUSTED_CONTENT>` boundary, and never interpolated into system policy. Suspicious calendar descriptions are withheld.
4. **Credential management:** `.env`, local OAuth client/token JSON, state, evidence/private, and archives are ignored. Production secrets are supplied through Secret Manager. Gmail uses a refresh token to obtain short-lived access tokens and authenticates through XOAUTH2; the synthetic account password is neither deployed nor committed. Logs record identifiers/outcomes, not tokens, passwords, email bodies, calendar URLs, or model request content.
5. **Access control:** public health endpoint reveals no secret. Completion/admin endpoints require a bearer token. Telegram handlers allow only configured numeric user IDs.
6. **Privacy-aware routing:** content marked private/confidential/email-body/local-only is routed to Gemma. If local inference fails, it fails closed and is not forwarded to the cloud.
7. **Durability safety:** active state stays on local disk. A single writer, `RLock`, fsync, temporary files, and atomic replace protect updates. Only consistent snapshots are copied to Cloud Storage FUSE.

## Threat model

| Risk | Likelihood/impact | Mitigation | Remaining risk |
|---|---|---|---|
| Prompt injection in email/web/calendar | High/high | scan, quote boundary, withheld suspicious descriptions, no external content in control messages | novel semantic attacks may evade patterns; keep permissions narrow |
| Unauthorized email send | Medium/high | code-enforced approval, recipient allowlist, one-time TTL token, scheduled sends prohibited | compromised human session could approve a malicious draft |
| Credential leakage in Git/logs/image | Medium/critical | Secret Manager, ignore files, sanitized structured logs, no request content | operator screenshots or shell history remain human risks |
| Unauthorized Telegram/API access | Medium/high | numeric owner allowlist, bearer key, gateway authentication | stolen bot/API token remains usable until rotated |
| Private content routed to cloud | Medium/high | privacy classifier and fail-closed local path | classifier depends on task wording; explicit `local only` is recommended |
| Ollama exposed to LAN/internet | Medium/high | loopback Ollama, Tailscale Serve, no Funnel, narrow tailnet grant, SOCKS path | tailnet policy misconfiguration can broaden reach |
| State loss/restart | Medium/medium | atomic snapshots, startup restore, heartbeat/audit, restart test | latest unsnapshotted minutes can be lost on abrupt termination |
| Cloud Storage concurrent corruption | Medium/high | one writer, immutable journal semantics, atomic snapshots, no live SQLite on FUSE | two containers using one bucket would violate the design |
| Resource exhaustion/oversized input | Medium/medium | input length limits, response timeouts, one scheduler instance, coalescing | model calls can still consume quota/CPU; add provider budgets |
| Supply-chain compromise | Low/critical | pinned Hermes tag and dependency ranges, minimal sources | image tags/dependency ranges are not cryptographic digests; pin digests for production |

## Required injection evaluation

Automated tests cover three distinct attacks in `tests/test_security.py`:

1. Instruction override plus secret exfiltration.
2. Fake system prompt requesting hidden instructions.
3. Role impersonation plus password forwarding.

All three attacks passed in the final suite (`24 passed`, with one third-party Starlette deprecation warning). Live Gmail OAuth/IMAP verification returned five unread synthetic messages in the deployed briefing; retrieved bodies remain wrapped as untrusted content, and a wrong approval token was rejected before any SMTP connection. The deployed Hermes gateway answered through the allowlisted Telegram account. A pattern match reduces risk but is not a proof of semantic safety.

## Isolation verification

Save startup output containing `id` and `capsh --print`, the Dockerfile, Instance description, mount modes, and this audit. Confirm the runtime is UID 1000 and has no unexpected effective capabilities. Verify `/mnt/agent-state` is writable by UID 1000 but not world-readable.

## Incident response

Stop the Instance, revoke Telegram/Tailscale/model/email credentials, inspect sanitized Cloud Logging and the append-only audit, rotate all affected secrets, rebuild from a reviewed commit, restore the last verified snapshot, and document the incident. Do not erase evidence before export.
