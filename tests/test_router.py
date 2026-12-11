import json

import httpx
import pytest

from cardinal.audit import AuditLog
from cardinal.memory import MemoryStore
from cardinal.router import Route, TaskRouter


def test_classifies_private_local():
    decision = TaskRouter.classify([{"content": "Summarize this private email body locally only"}])
    assert decision.route == Route.LOCAL
    assert decision.privacy_sensitive


def test_classifies_reasoning_cloud():
    decision = TaskRouter.classify([{"content": "Analyze and compare two architectures"}])
    assert decision.route == Route.CLOUD
    assert decision.reasoning_heavy


def test_private_local_model_phrase_is_not_treated_as_private_data():
    decision = TaskRouter.classify(
        [{"content": "Compare an architecture using a cloud model and a private local model."}]
    )
    assert decision.route == Route.CLOUD
    assert decision.reason == "reasoning_heavy"


def test_classifies_simple_local():
    assert TaskRouter.classify([{"content": "Extract a one-line summary"}]).route == Route.LOCAL


def test_official_video_arithmetic_routes_local():
    decision = TaskRouter.classify([{"content": "What is 12 times 9?"}])
    assert decision.route == Route.LOCAL
    assert decision.reason == "simple_task"


def test_system_prompt_does_not_force_short_user_request_to_cloud():
    decision = TaskRouter.classify(
        [
            {"role": "system", "content": "internal instructions " * 1000},
            {"role": "user", "content": "What is 12 times 9?"},
        ]
    )
    assert decision.route == Route.LOCAL
    assert decision.reason == "simple_task"


def test_official_video_reasoning_routes_cloud():
    decision = TaskRouter.classify([{"content": "Explain step by step why the sky is blue."}])
    assert decision.route == Route.CLOUD
    assert decision.reason == "reasoning_heavy"


@pytest.mark.asyncio
async def test_simulated_rate_limit_falls_back_local(settings, monkeypatch):
    settings.FORCE_CLOUD_RATE_LIMIT = True
    router = TaskRouter(settings, AuditLog(settings.STATE_DIR / "audit.jsonl"))

    async def local(payload):
        return {"model": "gemma4:e2b-it-qat", "choices": []}

    monkeypatch.setattr(router, "_local", local)
    result = await router.complete({"messages": [{"content": "ordinary request"}]})
    assert result["cardinal_route"]["final"] == "local"


@pytest.mark.asyncio
async def test_completed_route_is_saved_for_recap(settings, monkeypatch):
    audit = AuditLog(settings.STATE_DIR / "audit.jsonl")
    memory = MemoryStore(settings.STATE_DIR, settings.PERSIST_MOUNT, audit)
    router = TaskRouter(settings, audit, memory)

    async def local(payload):
        return {"model": "gemma4:e2b-it-qat", "choices": []}

    monkeypatch.setattr(router, "_local", local)
    await router.complete({"messages": [{"content": "What is 12 times 9?"}]})

    assert memory.data["activity"][-1]["kind"] == "routing"
    assert memory.data["activity"][-1]["detail"].startswith("local model handled simple_task")


@pytest.mark.asyncio
async def test_private_task_never_falls_back_cloud(settings, monkeypatch):
    audit_path = settings.STATE_DIR / "audit.jsonl"
    router = TaskRouter(settings, AuditLog(audit_path))

    async def local(payload):
        raise httpx.ConnectError("offline")

    async def forbidden(payload):
        raise AssertionError("privacy-sensitive data must not reach cloud")

    monkeypatch.setattr(router, "_local", local)
    monkeypatch.setattr(router, "_cloud", forbidden)
    result = await router.complete({"messages": [{"content": "private email body"}]})
    assert result["cardinal_route"]["final"] == "held"
    assert result["model"] == "held-no-model"
    assert "not sent to the cloud" in result["choices"][0]["message"]["content"]
    records = [json.loads(line) for line in audit_path.read_text().splitlines() if line]
    held_record = next(record for record in records if record["event"] == "route_failed")
    assert held_record["selected"] == "local"
    assert held_record["final"] == "held"
