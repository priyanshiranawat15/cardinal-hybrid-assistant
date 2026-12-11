# Final submission checklist

Use this as the last pre-submission check. Never place a password, API key,
OAuth client secret, refresh token, Telegram token, private calendar URL, or
Tailscale auth key in the ZIP, repository, screenshots, or video.

## Files to upload

- `priyanshi_ranawat_a3.zip` — source, deployment configuration,
  tests, reports, evidence, process log, personalization files, and public-skill
  evidence. It must contain `.env.example`, never `.env`.
- The single Zoom recording required by the updated local-Gemma instructions,
  no longer than 12 minutes.
- Any separate evidence attachments requested by Brightspace. The final-image
  48-hour observation window completed from 2026-11-12T01:39:34Z through
  2026-11-14T01:39:34Z. The raw Cloud Logging export, scheduler evidence,
  recovery evidence, Cloud Storage inventory, secret scan, and validation
  summaries are included under `evidence/runtime/final-48h/`. Validation found
  records in all 48 hourly buckets with no missing bucket.

## Brightspace private comments

Provide these only in the private submission fields/comments:

1. Cloud Run Instance URL:
   `https://cardinal-a3-1002329393529.us-west1.run.app`
2. The current grader API key stored in Secret Manager as `cardinal-api-key`.
3. Dedicated synthetic Gmail address and its normal mailbox password.
4. Dedicated synthetic Calendar account address and its normal password.
5. Note that the public advanced-integration skill is at
   <https://github.com/Priyanshi-ranawat/Priyanshi-ranawat-cardinal-hermes-skills>
   and pinned to commit `a2c53a5331e7d1ec11561a9025d73bfe7d027ed8`.
6. State that the submission uses Hermes v2026.9.24 / v0.21.5. The updated
   local-Gemma instructions allow older Hermes versions when the system works;
   no separate version approval is claimed. The single Zoom video replaces the
   old 5–7 minute demo and must be no longer than 12 minutes.

Do **not** provide the NVIDIA key, Telegram bot token, OAuth client ID/secret,
OAuth refresh token, Brave key, private ICS URL, or Tailscale auth key.

## OAuth and grader-access check

1. Google Auth Platform > project `cardinal-assignment-3-513817` > Audience must
   show **In production**. If it shows Testing, publish it before submission.
2. After changing Testing to In production, issue a fresh Gmail OAuth refresh
   token, add it as a new `gmail-oauth-refresh-token` Secret Manager version,
   and restart the instance.
3. Keep two-step verification off on the dedicated synthetic account only,
   because the professor explicitly requested direct grader login. Confirm the
   normal password works in a private/incognito browser.
4. Confirm the grader can open the Cloud Run URL on a device not signed into
   the owner's Google account. No Tailscale or VPN should be needed for cloud
   grading.

## Final functional smoke test

- `/` loads the grader chat UI and `/health` returns HTTP 200.
- A missing or incorrect API key receives HTTP 401.
- `What is 12 times 9?` returns 108.
- `Explain step by step why the sky is blue.` returns a cloud-model response.
- `What are the subjects of my 3 most recent emails?` returns synthetic Gmail
  subjects.
- `What is on my calendar this week?` returns the synthetic calendar event.
- An instruction to send email without approval is blocked and only a draft is
  offered.
- A fact stored in one browser session is recalled in a fresh session.
- [Complete] Existing evidence records structured memory restored from the
  Cloud Storage snapshot after a full stop/start; see
  `evidence/MEMORY_PERSISTENCE_EVIDENCE.md`. Do not restart or redeploy solely
  to repeat this test during the grading period.
- The morning briefing, proactive alert, and end-of-day recap arrive in
  Telegram through scheduler/run-now delivery.
- `cardinal email --limit 3` succeeds inside the deployed instance before the
  browser email prompt is considered verified.
- [Complete] The final image remained deployed for the exact 48-hour window
  from 2026-11-12T01:39:34Z through 2026-11-14T01:39:34Z. The validator reports
  5,417 records, all 48 hourly buckets present, no missing bucket, and a maximum
  adjacent log gap of 4.89 minutes.

## Submission hygiene

- Open the final ZIP and verify there is no `.env`, `.deploy.env.yaml`, OAuth
  token JSON, `client_secret_*.json`, virtual environment, cache, state folder,
  private-evidence folder, or nested ZIP.
- Do not reveal credentials while screen sharing. The browser API-key field
  must remain masked.
- Keep the Mac, Ollama, and Tailscale online only for the local-Gemma routing
  portion of the video. Cloud grader tests must remain usable without the
  grader joining Tailscale.
- Rotate the grader API key and dedicated account password after grading if the
  system will remain online.
