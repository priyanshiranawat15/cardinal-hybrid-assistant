from __future__ import annotations

import json
import os
import shutil
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .audit import AuditLog


class MemoryStore:
    """Synthetic preference store with serialized writes and atomic snapshots."""

    def __init__(self, state_dir: Path, persist_mount: Path, audit: AuditLog):
        self.state_dir = state_dir
        self.persist_mount = persist_mount
        self.path = state_dir / "memory.json"
        self.journal = state_dir / "memory-journal.jsonl"
        self.audit = audit
        self._lock = threading.RLock()
        self.data: dict[str, Any] = {"preferences": {}, "activity": []}
        self.restore()
        if not self.path.exists():
            self._save()

    def restore(self) -> None:
        local = self.path
        remote = self.persist_mount / "snapshots" / "memory.json"
        source = local if local.exists() else remote
        if source.exists():
            self.data = json.loads(source.read_text(encoding="utf-8"))
            self.audit.write("memory_restored", source=str(source))

    def remember(self, key: str, value: str) -> None:
        if not key.strip() or len(key) > 100 or len(value) > 1000:
            raise ValueError("memory key/value outside permitted length")
        with self._lock:
            self.data["preferences"][key.strip()] = value.strip()
            self._record("remember", {"key": key.strip()})
            self._save()

    def recall(self, key: str) -> str | None:
        return self.data["preferences"].get(key)

    def activity(self, kind: str, detail: str) -> None:
        with self._lock:
            self.data["activity"].append(
                {"timestamp": datetime.now(UTC).isoformat(), "kind": kind, "detail": detail[:500]}
            )
            self.data["activity"] = self.data["activity"][-500:]
            self._save()

    def _record(self, action: str, fields: dict[str, Any]) -> None:
        record = {"timestamp": datetime.now(UTC).isoformat(), "action": action, **fields}
        with self.journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, sort_keys=True), encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def snapshot(self) -> Path:
        with self._lock:
            target_dir = self.persist_mount / "snapshots"
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                self.audit.write(
                    "state_snapshot_skipped", target=str(target_dir), error=type(exc).__name__
                )
                return self.path
            target = target_dir / "memory.json"
            tmp = target.with_suffix(".tmp")
            shutil.copy2(self.path, tmp)
            os.replace(tmp, target)
            if self.audit.path.exists():
                shutil.copy2(self.audit.path, target_dir / "audit.jsonl")
            self.audit.write("state_snapshot_completed", target=str(target))
            return target
