from __future__ import annotations

import asyncio
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from .audit import AuditLog
from .config import Settings
from .integrations import CalendarSkill, EmailSkill, WeatherSkill, WebSearchSkill
from .memory import MemoryStore
from .router import TaskRouter


class CardinalAssistant:
    def __init__(
        self,
        settings: Settings,
        audit: AuditLog,
        memory: MemoryStore,
        router: TaskRouter,
        calendar: CalendarSkill,
        email: EmailSkill,
        weather: WeatherSkill,
        web: WebSearchSkill,
    ):
        self.settings, self.audit, self.memory, self.router = settings, audit, memory, router
        self.calendar, self.email, self.weather, self.web = calendar, email, weather, web
        self.tz = ZoneInfo(settings.ASSISTANT_TIMEZONE)
        self.telegram: Application | None = None

    def allowed(self, update: Update) -> bool:
        user_id = update.effective_user.id if update.effective_user else None
        allowed = user_id in self.settings.TELEGRAM_ALLOWED_USER_IDS
        if not allowed:
            self.audit.write("telegram_access_denied", user_id=user_id)
        return allowed

    async def morning_briefing(self) -> str:
        now = datetime.now(self.tz)
        start = datetime.combine(now.date(), time(0), self.tz)
        end = start + timedelta(days=1)
        events, weather, emails, headlines = await asyncio.gather(
            self.calendar.events(start, end),
            self.weather.forecast(),
            asyncio.to_thread(self.email.unread, 5),
            self.web.headlines(),
            return_exceptions=True,
        )
        event_list = events if isinstance(events, list) else []
        gaps = self.calendar.gaps(
            event_list,
            datetime.combine(now.date(), time(8), self.tz),
            datetime.combine(now.date(), time(18), self.tz),
        )
        conflicts = self.calendar.conflicts(event_list)
        lines = [
            f"Good morning - {now:%A, %B %d}",
            f"Weather: {weather if isinstance(weather, str) else 'unavailable'}",
        ]
        lines.append(
            "Schedule: "
            + ("; ".join(f"{e.start:%-I:%M %p} {e.title}" for e in event_list) or "No events")
        )
        lines.append(
            "Open focus blocks: "
            + ("; ".join(f"{a:%-I:%M}-{b:%-I:%M}" for a, b in gaps[:3]) or "None")
        )
        if conflicts:
            lines.append(
                "Conflict: " + "; ".join(f"{a.title} overlaps {b.title}" for a, b in conflicts)
            )
        email_list = emails if isinstance(emails, list) else []
        if isinstance(emails, Exception):
            self.audit.write("email_read_failed", error_type=type(emails).__name__)
            lines.append("Unread email: unavailable")
        else:
            lines.append(
                "Unread email: "
                + ("; ".join(f"{m['from']}: {m['subject']}" for m in email_list[:3]) or "None")
            )
        news_list = headlines if isinstance(headlines, list) else []
        lines.append("Tech headlines: " + ("; ".join(news_list) or "unavailable"))
        result = "\n".join(lines)
        self.memory.activity("morning_briefing", "delivered")
        self.audit.write(
            "morning_briefing_completed", event_count=len(event_list), email_count=len(email_list)
        )
        return result

    async def end_of_day(self) -> str:
        tomorrow = datetime.now(self.tz) + timedelta(days=1)
        start = datetime.combine(tomorrow.date(), time(0), self.tz)
        events = await self.calendar.events(start, start + timedelta(days=1))
        recent = [
            item
            for item in self.memory.data["activity"]
            if item.get("kind") not in {"morning_briefing", "end_of_day"}
        ][-12:]
        routing = [item for item in recent if item.get("kind") == "routing"]
        local_count = sum(item["detail"].startswith("local ") for item in routing)
        cloud_count = sum(item["detail"].startswith("cloud ") for item in routing)
        held_count = sum(item["detail"].startswith("held ") for item in routing)
        routing_summary = (
            f"{len(routing)} requests ({local_count} local, {cloud_count} cloud, "
            f"{held_count} held)"
            if routing
            else "No routing requests recorded"
        )
        other_actions = [item["detail"] for item in recent if item.get("kind") != "routing"]
        result = "\n".join(
            [
                "End-of-day recap",
                "Routing activity: " + routing_summary,
                "Other activity: " + ("; ".join(other_actions) or "None"),
                "Needs review: check any pending email drafts; scheduled jobs never send email.",
                "Tomorrow: "
                + ("; ".join(f"{e.start:%-I:%M %p} {e.title}" for e in events) or "No events"),
            ]
        )
        self.memory.activity("end_of_day", "recap delivered")
        self.audit.write("end_of_day_completed", tomorrow_event_count=len(events))
        return result

    async def proactive_alerts(self) -> list[str]:
        now = datetime.now(self.tz)
        events = await self.calendar.events(now, now + timedelta(minutes=40))
        alerts = [
            f"Meeting in {max(0, int((e.start - now).total_seconds() / 60))} minutes: {e.title}. Pull context?"
            for e in events
            if now <= e.start <= now + timedelta(minutes=30)
        ]
        for alert in alerts:
            self.audit.write("proactive_alert_generated", alert_type="meeting")
        return alerts

    async def deliver(self, text: str) -> None:
        if not self.telegram:
            self.audit.write("delivery_skipped", reason="telegram_not_configured")
            return
        for user_id in self.settings.TELEGRAM_ALLOWED_USER_IDS:
            await self.telegram.bot.send_message(chat_id=user_id, text=text[:4096])
            self.audit.write("telegram_delivered", user_id=user_id)

    def scheduler(self) -> AsyncIOScheduler:
        scheduler = AsyncIOScheduler(timezone=self.tz)
        scheduler.add_job(
            self._deliver_morning,
            "cron",
            hour=7,
            minute=30,
            id="morning-briefing",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            self._deliver_eod,
            "cron",
            hour=18,
            minute=0,
            id="end-of-day",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            self._deliver_alerts,
            "cron",
            minute="*/10",
            id="proactive-alerts",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            self.memory.snapshot,
            "cron",
            minute=5,
            id="durable-snapshot",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            self._heartbeat,
            "interval",
            minutes=5,
            id="heartbeat",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        return scheduler

    async def _deliver_morning(self) -> None:
        await self.deliver(await self.morning_briefing())

    async def _deliver_eod(self) -> None:
        await self.deliver(await self.end_of_day())

    async def _deliver_alerts(self) -> None:
        for alert in await self.proactive_alerts():
            await self.deliver(alert)

    def _heartbeat(self) -> None:
        self.audit.write("heartbeat", status="ok")

    async def configure_telegram(self) -> Application | None:
        if not self.settings.CARDINAL_TELEGRAM_ENABLED or not self.settings.TELEGRAM_BOT_TOKEN:
            return None
        app = Application.builder().token(self.settings.TELEGRAM_BOT_TOKEN).build()
        app.add_handler(CommandHandler("briefing", self._briefing_command))
        app.add_handler(CommandHandler("recap", self._recap_command))
        app.add_handler(CommandHandler("remember", self._remember_command))
        app.add_handler(CommandHandler("recall", self._recall_command))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._chat))
        self.telegram = app
        return app

    async def _briefing_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if self.allowed(update):
            await update.message.reply_text((await self.morning_briefing())[:4096])

    async def _recap_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if self.allowed(update):
            await update.message.reply_text((await self.end_of_day())[:4096])

    async def _remember_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self.allowed(update):
            return
        raw = " ".join(context.args)
        if "=" not in raw:
            await update.message.reply_text("Usage: /remember key=value")
            return
        key, value = raw.split("=", 1)
        self.memory.remember(key, value)
        await update.message.reply_text("Saved synthetic preference.")

    async def _recall_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if self.allowed(update):
            await update.message.reply_text(
                self.memory.recall(" ".join(context.args)) or "Not found"
            )

    async def _chat(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self.allowed(update):
            return
        result = await self.router.complete(
            {"messages": [{"role": "user", "content": update.message.text}]}
        )
        await update.message.reply_text(result["choices"][0]["message"]["content"][:4096])
