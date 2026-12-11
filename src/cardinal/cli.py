from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from .app import assistant


def main() -> None:
    parser = argparse.ArgumentParser(description="Cardinal assistant verification CLI")
    parser.add_argument(
        "command",
        choices=[
            "briefing",
            "recap",
            "alerts",
            "snapshot",
            "calendar",
            "email",
            "weather",
            "web",
            "remember",
            "recall",
        ],
    )
    parser.add_argument("arguments", nargs="*")
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.command == "briefing":
        print(asyncio.run(assistant.morning_briefing()))
    elif args.command == "recap":
        print(asyncio.run(assistant.end_of_day()))
    elif args.command == "alerts":
        print(json.dumps(asyncio.run(assistant.proactive_alerts()), indent=2))
    elif args.command == "snapshot":
        print(assistant.memory.snapshot())
    elif args.command == "calendar":
        tz = ZoneInfo(assistant.settings.ASSISTANT_TIMEZONE)
        now = datetime.now(tz)
        start = datetime.combine(now.date(), time(0), tz)
        end = start + timedelta(days=max(1, min(args.days, 14)))
        events = asyncio.run(assistant.calendar.events(start, end))
        conflicts = assistant.calendar.conflicts(events)
        print(
            json.dumps(
                {
                    "events": [
                        {
                            "title": event.title,
                            "start": event.start.isoformat(),
                            "end": event.end.isoformat(),
                        }
                        for event in events
                    ],
                    "conflicts": [
                        {"first": first.title, "second": second.title}
                        for first, second in conflicts
                    ],
                },
                indent=2,
            )
        )
    elif args.command == "email":
        print(json.dumps(assistant.email.unread(max(1, min(args.limit, 10))), indent=2))
    elif args.command == "weather":
        print(asyncio.run(assistant.weather.forecast()))
    elif args.command == "web":
        if not args.arguments:
            parser.error("web requires a search query")
        print(
            json.dumps(
                asyncio.run(assistant.web.search(" ".join(args.arguments), args.limit)),
                indent=2,
            )
        )
    elif args.command == "remember":
        raw = " ".join(args.arguments)
        if "=" not in raw:
            parser.error("remember requires key=value")
        key, value = raw.split("=", 1)
        assistant.memory.remember(key.strip(), value.strip())
        print("saved")
    elif args.command == "recall":
        if not args.arguments:
            parser.error("recall requires a key")
        print(assistant.memory.recall(" ".join(args.arguments)) or "not found")


if __name__ == "__main__":
    main()
