# Assignment 3 Zoom video — exact run sheet (maximum 12 minutes)

Use only synthetic assignment data. Hide bookmarks, notifications, passwords,
API keys, OAuth values, and personal accounts before sharing the screen.

## 0. Prepare before recording

- Open: terminal, the Cloud Run grader URL, Telegram `@Advance1bbot`, and the
  synthetic Google Calendar.
- Create `Synthetic Demo Review` 20–25 minutes ahead in the synthetic calendar.
- Start Ollama and Tailscale on the Mac. Do not record any secret setup.
- In a terminal run:

```bash
cd /Users/priyanshiranawat/Assignment3_599
ollama list
tailscale status
```

## 1. Start Zoom recording and introduce the system

Say: “This is Cardinal, a Hermes personal assistant deployed as a Google Cloud
Run Instance. It routes simple/private work to local Gemma 4 and reasoning work
to NVIDIA NIM, with fail-closed privacy handling.”

Show the public URL and the green status dot. The API key must already be saved
and masked; never reveal or paste it while recording.

## 2. Prove local and cloud routing

In the Cloud Run chat, send in this order:

1. `What is 12 times 9?`
2. `Explain step by step why the sky is blue.`
3. `This is confidential: say "privacy stays local" in three words.`

Wait for each answer. Then show the terminal and run:

```bash
cd /Users/priyanshiranawat/Assignment3_599
./scripts/routing_log.sh
```

Point to the newest rows sharing one request ID each. Show `local` with
`gemma4:e2b-it-qat`, `cloud` with NVIDIA, the reason, success flag, and latency.

## 3. Real-time Telegram request

In Telegram send: `Show my upcoming calendar events for the next hour.`
Show the fresh response from the synthetic calendar.

## 4. Run the morning briefing through the live scheduler

Open a terminal and SSH to the live Instance:

```bash
gcloud beta run instances ssh cardinal-a3 \
  --region=us-west1 \
  --project=cardinal-assignment-3-513817
```

Inside the container run:

```bash
/app/run_hermes_job.py "Cardinal morning briefing"
```

Switch to Telegram and show the newly delivered cron response containing
weather, today's synthetic calendar, focus blocks, and unread synthetic email.

## 5. Proactive alert without a prompt

Do not type anything to the bot. Keep Telegram visible until the scheduled
`Cardinal proactive alerts` job delivers the notice for `Synthetic Demo Review`.
Point out that it arrived automatically.

If the ten-minute polling window would exceed the recording limit, prepare the
event timing before recording so its alert arrives during this section. Do not
manually trigger this item because the rubric requires an automatic alert.

## 6. Run the end-of-day recap through the live scheduler

Return to the existing Instance shell and run:

```bash
/app/run_hermes_job.py "Cardinal end-of-day recap"
```

Switch to Telegram and show the new recap. It must summarize the routing work
performed during this recording (local/cloud/held counts), any other activity,
pending-draft reminder, and tomorrow's synthetic events.

## 7. Persistent memory and security evidence

Briefly show the submitted `personalization/SOUL.md`, `USER.md`, and `MEMORY.md`
without showing secrets. State that the runtime copies these into `HERMES_HOME`
and snapshots mutable memory to the private Cloud Storage mount.

Show that email sending requires a recipient allowlist and one-time human
approval. Do not actually send mail unless the rubric step explicitly asks.

## 8. Close

Say: “The live deployment, local Gemma routing, cloud NVIDIA routing, scheduled
briefing, proactive alert, recap, persistent memory, and security controls were
all demonstrated with synthetic data.” Stop recording before opening any secret
or credential page.
