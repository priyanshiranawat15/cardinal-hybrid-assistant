# Memory Persistence Evidence

Verified through 2026-11-14 UTC. This document describes the persistence that
is actually implemented and does not claim that the entire Hermes workspace is
stored in Cloud Storage.

## Persistence boundary

Cardinal's `MemoryStore` is the assistant's canonical durable store for
structured personal knowledge and activity history. It writes active state to
`/var/lib/cardinal/memory.json` and atomically snapshots that file to
`/mnt/agent-state/snapshots/memory.json`. The latter path is a private Cloud
Storage bucket mounted into the Cloud Run Instance. At startup, when no local
copy exists, `MemoryStore.restore()` loads the Cloud Storage snapshot before
serving requests.

Hermes provides the gateway, skills, conversations, and scheduling surface.
Its `HERMES_HOME` is `/var/lib/cardinal/hermes`, which is local container state.
The submission therefore makes the narrower, verifiable claim that Cardinal's
structured personal knowledge persists across sessions and instance restarts;
it does not claim that every Hermes workspace file is mirrored to the bucket.

## Evidence already captured without a new deployment

1. A harmless persistence probe, `deployment_probe=cloud-run-20261105`, was
   written and snapshotted before a full Cloud Run Instance stop/start. It was
   restored afterward. This check is also recorded in
   `evidence/DEPLOYMENT_EVIDENCE.md` and `evidence/LOCAL_VERIFICATION.md`.
2. The final-image durable audit begins with a `memory_restored` event whose
   source is `/mnt/agent-state/snapshots/memory.json` at
   `2026-11-12T01:35:31.951666+00:00`. See
   `evidence/runtime/final-48h/durable_audit_raw.jsonl`.
3. The final 48-hour validator counted 48 recovery/snapshot records. The audit
   shows hourly `state_snapshot_completed` events targeting the mounted Cloud
   Storage path. See `evidence/runtime/final-48h/validation_summary.txt` and
   `recovery_raw.json`.
4. The final Cloud Storage inventory contains both
   `snapshots/memory.json` and `snapshots/audit.jsonl`, most recently updated
   during the completed observation window. See
   `evidence/runtime/final-48h/gcs_inventory.txt`.
5. A synthetic fact, `Bluebird is due Friday`, was stored and recalled from a
   different grader-chat session on 2026-11-10. This establishes cross-session
   recall independently of the earlier stop/start probe.
6. `tests/test_memory.py` constructs a fresh `MemoryStore` after snapshotting
   and verifies that the stored preference is restored. The final test suite
   reports 25 passing tests.
7. A non-disruptive live verification on 2026-11-14 ran `remember`, `snapshot`,
   and `recall` as separate CLI processes. The first process restored from
   `/mnt/agent-state/snapshots/memory.json`; the snapshot completed at
   `2026-11-14T22:31:58.630983+00:00`; a separate process recalled `Orchid
   milestone is Tuesday`; and a direct read of the mounted snapshot returned
   the same synthetic value. No restart or redeploy was performed. The
   sanitized transcript is `evidence/runtime/live_memory_test_20261114.txt`.

## Reproduction commands

These commands were exercised against the deployed persistence layer from an
authorized container shell; they do not require a redeploy:

```bash
cardinal remember grading_memory="Orchid milestone is Tuesday"
cardinal snapshot
cardinal recall grading_memory
```

The durable object can then be inspected without exposing credentials:

```bash
gcloud storage cat \
  gs://cardinal-a3-state-1002329393529/snapshots/memory.json \
  | jq '.preferences.grading_memory'
```

For grading, use synthetic values only. Credentials, tokens, private calendar
URLs, and real personal information must never be stored as memory evidence.
