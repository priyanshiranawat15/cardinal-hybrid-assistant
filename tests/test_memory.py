from cardinal.audit import AuditLog
from cardinal.memory import MemoryStore


def test_memory_survives_fresh_store_after_snapshot(settings):
    audit = AuditLog(settings.STATE_DIR / "audit.jsonl")
    first = MemoryStore(settings.STATE_DIR, settings.PERSIST_MOUNT, audit)
    first.remember("project", "Project Cardinal")
    first.snapshot()
    first.path.unlink()
    second = MemoryStore(settings.STATE_DIR, settings.PERSIST_MOUNT, audit)
    assert second.recall("project") == "Project Cardinal"
