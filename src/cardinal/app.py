from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException

from .assistant import CardinalAssistant
from .audit import AuditLog
from .config import Settings, get_settings
from .integrations import CalendarSkill, EmailSkill, WeatherSkill, WebSearchSkill
from .memory import MemoryStore
from .router import TaskRouter
from .security import ApprovalGate


def build_components(settings: Settings) -> tuple[CardinalAssistant, AuditLog, TaskRouter]:
    audit = AuditLog(settings.STATE_DIR / "audit.jsonl")
    approvals = ApprovalGate(settings.EMAIL_ALLOWED_RECIPIENTS)
    memory = MemoryStore(settings.STATE_DIR, settings.PERSIST_MOUNT, audit)
    router = TaskRouter(settings, audit, memory)
    assistant = CardinalAssistant(
        settings,
        audit,
        memory,
        router,
        CalendarSkill(settings, audit),
        EmailSkill(settings, audit, approvals),
        WeatherSkill(settings),
        WebSearchSkill(settings),
    )
    return assistant, audit, router


settings = get_settings()
assistant, audit, router = build_components(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    audit.write("startup", runtime_user="nonroot", version="1.0.0")
    scheduler = assistant.scheduler()
    scheduler.start()
    telegram = await assistant.configure_telegram()
    if telegram:
        await telegram.initialize()
        await telegram.start()
        await telegram.updater.start_polling(drop_pending_updates=False)
    yield
    assistant.memory.snapshot()
    scheduler.shutdown(wait=False)
    if telegram:
        await telegram.updater.stop()
        await telegram.stop()
        await telegram.shutdown()
    audit.write("shutdown")


app = FastAPI(title="Cardinal Assistant", version="1.0.0", lifespan=lifespan)


def require_api_key(authorization: str = Header(default="")) -> None:
    if authorization != f"Bearer {settings.ASSISTANT_API_KEY}":
        raise HTTPException(401, "invalid bearer token")


@app.get("/healthz")
async def health() -> dict[str, str]:
    return {"status": "ok", "assistant": settings.ASSISTANT_PUBLIC_NAME}


@app.get("/v1/models", dependencies=[Depends(require_api_key)])
async def models() -> dict[str, list[dict[str, str]]]:
    """OpenAI-compatible model discovery used by the Hermes custom provider."""
    return {
        "data": [
            {
                "id": "cardinal-hybrid",
                "object": "model",
                "owned_by": "cardinal",
            }
        ]
    }


@app.post("/v1/chat/completions", dependencies=[Depends(require_api_key)])
async def completions(payload: dict[str, Any]) -> dict[str, Any]:
    return await router.complete(payload)


@app.post("/admin/run/{job}", dependencies=[Depends(require_api_key)])
async def run_job(job: str) -> dict[str, Any]:
    if job == "morning":
        return {"output": await assistant.morning_briefing()}
    if job == "recap":
        return {"output": await assistant.end_of_day()}
    if job == "alerts":
        return {"output": await assistant.proactive_alerts()}
    if job == "snapshot":
        return {"output": str(assistant.memory.snapshot())}
    raise HTTPException(404, "unknown job")
