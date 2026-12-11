from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from cardinal.assistant import CardinalAssistant
from cardinal.audit import AuditLog
from cardinal.integrations import CalendarEvent
from cardinal.memory import MemoryStore


class UpcomingCalendar:
    def __init__(self, timezone: str):
        self.timezone = timezone

    async def events(self, start, end):
        now = datetime.now(ZoneInfo(self.timezone))
        return [
            CalendarEvent(
                "Synthetic rubric meeting",
                now + timedelta(minutes=20),
                now + timedelta(minutes=50),
            )
        ]


class EmptyCalendar:
    async def events(self, start, end):
        return []


@pytest.mark.asyncio
async def test_proactive_alert_fires_for_upcoming_meeting(settings):
    audit = AuditLog(settings.STATE_DIR / "audit.jsonl")
    assistant = CardinalAssistant(
        settings,
        audit,
        memory=None,
        router=None,
        calendar=UpcomingCalendar(settings.ASSISTANT_TIMEZONE),
        email=None,
        weather=None,
        web=None,
    )

    alerts = await assistant.proactive_alerts()

    assert len(alerts) == 1
    assert "Synthetic rubric meeting" in alerts[0]
    assert "20 minutes" in alerts[0]


@pytest.mark.asyncio
async def test_end_of_day_summarizes_actual_routing_activity(settings):
    audit = AuditLog(settings.STATE_DIR / "audit.jsonl")
    memory = MemoryStore(settings.STATE_DIR, settings.PERSIST_MOUNT, audit)
    memory.activity("routing", "local model handled simple_task request abc")
    memory.activity("routing", "cloud model handled reasoning_heavy request def")
    memory.activity("routing", "held privacy-sensitive request ghi; local model unavailable")
    memory.activity("morning_briefing", "delivered")
    assistant = CardinalAssistant(
        settings,
        audit,
        memory=memory,
        router=None,
        calendar=EmptyCalendar(),
        email=None,
        weather=None,
        web=None,
    )

    recap = await assistant.end_of_day()

    assert "Routing activity: 3 requests (1 local, 1 cloud, 1 held)" in recap
    assert "Today: delivered" not in recap
