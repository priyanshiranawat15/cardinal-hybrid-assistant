# Durable Synthetic Memory

This file seeds non-sensitive preferences. Runtime updates are serialized through `MemoryStore`, journaled locally, and copied as atomic snapshots to the Cloud Storage mount. Active databases or locked files are never placed directly on Cloud Storage FUSE.
