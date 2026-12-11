from datetime import datetime
from zoneinfo import ZoneInfo

from cardinal.integrations import CalendarEvent, CalendarSkill


def test_conflicts_and_gaps():
    tz = ZoneInfo("America/Los_Angeles")
    events = [
        CalendarEvent(
            "A", datetime(2026, 11, 4, 9, 0, tzinfo=tz), datetime(2026, 11, 4, 10, 30, tzinfo=tz)
        ),
        CalendarEvent(
            "B", datetime(2026, 11, 4, 10, 0, tzinfo=tz), datetime(2026, 11, 4, 11, 0, tzinfo=tz)
        ),
        CalendarEvent(
            "C", datetime(2026, 11, 4, 13, 0, tzinfo=tz), datetime(2026, 11, 4, 14, 0, tzinfo=tz)
        ),
    ]
    assert [(a.title, b.title) for a, b in CalendarSkill.conflicts(events)] == [("A", "B")]
    gaps = CalendarSkill.gaps(
        events, datetime(2026, 11, 4, 8, tzinfo=tz), datetime(2026, 11, 4, 18, tzinfo=tz)
    )
    assert [(a.hour, b.hour) for a, b in gaps] == [(8, 9), (11, 13), (14, 18)]
