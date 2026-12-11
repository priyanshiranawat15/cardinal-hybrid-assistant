from __future__ import annotations

import base64
import imaplib
import smtplib
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from typing import Any
from zoneinfo import ZoneInfo

import feedparser
import httpx
from icalendar import Calendar

from .audit import AuditLog
from .config import Settings
from .security import ApprovalGate, quote_untrusted, scan_untrusted, valid_email


@dataclass
class CalendarEvent:
    title: str
    start: datetime
    end: datetime
    description: str = ""


class CalendarSkill:
    def __init__(self, settings: Settings, audit: AuditLog):
        self.settings = settings
        self.audit = audit

    async def events(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        if not self.settings.CALENDAR_ICS_URL:
            return []
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(self.settings.CALENDAR_ICS_URL)
            response.raise_for_status()
        calendar = Calendar.from_ical(response.content)
        result: list[CalendarEvent] = []
        tz = ZoneInfo(self.settings.ASSISTANT_TIMEZONE)
        for component in calendar.walk("VEVENT"):
            raw_start = component.decoded("DTSTART")
            raw_end = component.decoded("DTEND", raw_start)
            event_start = _as_datetime(raw_start, tz)
            event_end = _as_datetime(raw_end, tz)
            if event_start < end and event_end > start:
                title = str(component.get("SUMMARY", "Untitled"))
                description = str(component.get("DESCRIPTION", ""))
                if scan_untrusted(title + " " + description):
                    description = "[content withheld: suspected prompt injection]"
                result.append(CalendarEvent(title, event_start, event_end, description))
        result.sort(key=lambda event: event.start)
        self.audit.write("calendar_read", event_count=len(result))
        return result

    @staticmethod
    def conflicts(events: list[CalendarEvent]) -> list[tuple[CalendarEvent, CalendarEvent]]:
        ordered = sorted(events, key=lambda event: event.start)
        return [
            (ordered[index], ordered[index + 1])
            for index in range(len(ordered) - 1)
            if ordered[index + 1].start < ordered[index].end
        ]

    @staticmethod
    def gaps(
        events: list[CalendarEvent],
        day_start: datetime,
        day_end: datetime,
        minimum_minutes: int = 30,
    ) -> list[tuple[datetime, datetime]]:
        gaps: list[tuple[datetime, datetime]] = []
        cursor = day_start
        for event in sorted(events, key=lambda item: item.start):
            if (
                event.start > cursor
                and (event.start - cursor).total_seconds() >= minimum_minutes * 60
            ):
                gaps.append((cursor, event.start))
            cursor = max(cursor, event.end)
        if day_end > cursor and (day_end - cursor).total_seconds() >= minimum_minutes * 60:
            gaps.append((cursor, day_end))
        return gaps


class EmailSkill:
    def __init__(self, settings: Settings, audit: AuditLog, approvals: ApprovalGate):
        self.settings, self.audit, self.approvals = settings, audit, approvals

    def unread(self, limit: int = 5) -> list[dict[str, str]]:
        if not self.settings.IMAP_HOST:
            return []
        with imaplib.IMAP4_SSL(self.settings.IMAP_HOST, self.settings.IMAP_PORT) as mailbox:
            self._authenticate_imap(mailbox)
            mailbox.select("INBOX", readonly=True)
            status, ids = mailbox.search(None, "UNSEEN")
            if status != "OK":
                raise RuntimeError("IMAP search failed")
            results: list[dict[str, str]] = []
            for message_id in ids[0].split()[-limit:]:
                status, data = mailbox.fetch(message_id, "(RFC822)")
                if status != "OK" or not data or not isinstance(data[0], tuple):
                    continue
                message = BytesParser(policy=policy.default).parsebytes(data[0][1])
                body = message.get_body(preferencelist=("plain",))
                text = body.get_content() if body else ""
                results.append(
                    {
                        "from": str(message.get("From", ""))[:200],
                        "subject": str(message.get("Subject", "(no subject)"))[:200],
                        "content": quote_untrusted(text, "email", 1200),
                    }
                )
        self.audit.write("email_read", message_count=len(results))
        return results

    def _oauth_configured(self) -> bool:
        values = (
            self.settings.GMAIL_OAUTH_CLIENT_ID,
            self.settings.GMAIL_OAUTH_CLIENT_SECRET,
            self.settings.GMAIL_OAUTH_REFRESH_TOKEN,
        )
        if any(values) and not all(values):
            raise RuntimeError("Gmail OAuth configuration is incomplete")
        return all(values)

    def _access_token(self) -> str:
        if not self._oauth_configured():
            raise RuntimeError("Gmail OAuth is not configured")
        response = httpx.post(
            self.settings.GMAIL_OAUTH_TOKEN_URI,
            data={
                "client_id": self.settings.GMAIL_OAUTH_CLIENT_ID,
                "client_secret": self.settings.GMAIL_OAUTH_CLIENT_SECRET,
                "refresh_token": self.settings.GMAIL_OAUTH_REFRESH_TOKEN,
                "grant_type": "refresh_token",
            },
            timeout=15,
        )
        response.raise_for_status()
        token = response.json().get("access_token")
        if not isinstance(token, str) or not token:
            raise RuntimeError("Google OAuth token response did not include an access token")
        return token

    def _xoauth2_bytes(self) -> bytes:
        token = self._access_token()
        return f"user={self.settings.EMAIL_USERNAME}\x01auth=Bearer {token}\x01\x01".encode()

    def _authenticate_imap(self, mailbox: imaplib.IMAP4_SSL) -> None:
        if self._oauth_configured():
            auth = self._xoauth2_bytes()
            mailbox.authenticate("XOAUTH2", lambda _: auth)
            return
        if not self.settings.EMAIL_PASSWORD:
            raise RuntimeError("Email authentication is not configured")
        mailbox.login(self.settings.EMAIL_USERNAME, self.settings.EMAIL_PASSWORD)

    def _authenticate_smtp(self, smtp: smtplib.SMTP_SSL) -> None:
        if self._oauth_configured():
            encoded = base64.b64encode(self._xoauth2_bytes()).decode("ascii")
            smtp.ehlo()
            code, response = smtp.docmd("AUTH", "XOAUTH2 " + encoded)
            if code != 235:
                raise smtplib.SMTPAuthenticationError(code, response)
            return
        if not self.settings.EMAIL_PASSWORD:
            raise RuntimeError("Email authentication is not configured")
        smtp.login(self.settings.EMAIL_USERNAME, self.settings.EMAIL_PASSWORD)

    def create_draft(self, recipient: str, subject: str, body: str) -> dict[str, str]:
        recipient = valid_email(recipient)
        approval_id, token = self.approvals.issue(recipient)
        self.audit.write("email_draft_created", recipient=recipient, approval_id=approval_id)
        return {
            "approval_id": approval_id,
            "approval_token": token,
            "recipient": recipient,
            "subject": subject,
            "body": body,
        }

    def send_approved(self, draft: dict[str, str], approval_token: str) -> None:
        recipient = valid_email(draft["recipient"])
        self.approvals.consume(draft["approval_id"], approval_token, recipient)
        message = EmailMessage()
        message["From"] = self.settings.EMAIL_USERNAME
        message["To"] = recipient
        message["Subject"] = draft["subject"][:200]
        message.set_content(draft["body"])
        with smtplib.SMTP_SSL(self.settings.SMTP_HOST, self.settings.SMTP_PORT) as smtp:
            self._authenticate_smtp(smtp)
            smtp.send_message(message)
        self.audit.write(
            "email_sent_with_human_approval", recipient=recipient, approval_id=draft["approval_id"]
        )


class WeatherSkill:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def forecast(self) -> str:
        params = {
            "latitude": self.settings.ASSISTANT_LATITUDE,
            "longitude": self.settings.ASSISTANT_LONGITUDE,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
            "temperature_unit": "fahrenheit",
            "timezone": self.settings.ASSISTANT_TIMEZONE,
            "forecast_days": 1,
        }
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
            response.raise_for_status()
        daily = response.json()["daily"]
        return f"{daily['temperature_2m_min'][0]:.0f}-{daily['temperature_2m_max'][0]:.0f}F, rain chance {daily['precipitation_probability_max'][0]}%"


class WebSearchSkill:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def search(self, query: str, count: int = 5) -> list[dict[str, str]]:
        if not self.settings.BRAVE_SEARCH_API_KEY:
            raise RuntimeError("BRAVE_SEARCH_API_KEY is not configured")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                headers={"X-Subscription-Token": self.settings.BRAVE_SEARCH_API_KEY},
                params={"q": query[:300], "count": min(count, 10)},
            )
            response.raise_for_status()
        return [
            {
                "title": item["title"],
                "url": item["url"],
                "description": quote_untrusted(item.get("description", ""), "web"),
            }
            for item in response.json().get("web", {}).get("results", [])
        ]

    async def headlines(
        self, url: str = "https://feeds.bbci.co.uk/news/technology/rss.xml", count: int = 3
    ) -> list[str]:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url)
            response.raise_for_status()
        feed = feedparser.loads(response.content)
        return [str(entry.title)[:200] for entry in feed.entries[:count]]


def _as_datetime(value: Any, tz: ZoneInfo) -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=value.tzinfo or tz).astimezone(tz)
    return datetime.combine(value, datetime.min.time(), tzinfo=tz)
