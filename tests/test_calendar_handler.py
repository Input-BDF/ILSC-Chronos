import datetime as dt
import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from zoneinfo import ZoneInfo

from chronos.calendar_handler import CalendarHandler
from chronos.config import Config


class CalendarTimezoneTest(unittest.TestCase):
    def read_calendar(self, contents):
        config = Mock(spec=Config)
        settings = {
            "app": {"timezone": "Europe/Berlin", "app_id": "Chronos"},
            "calendars": {"range_min": 0, "range_max": 365},
        }
        config.get.side_effect = lambda section, key: settings[section][key]
        calendar = CalendarHandler(config)
        calendar.cal_name = "Test"
        with TemporaryDirectory() as directory, chdir(directory):
            path = Path("test.ics").resolve()
            path.write_text(f"BEGIN:VCALENDAR\nVERSION:2.0\nX-WR-CALNAME:Test\n{contents}END:VCALENDAR\n", encoding="utf-8")
            calendar.cal_primary = path.as_uri()
            calendar.read_ics_from_url()
        return calendar

    def test_empty_calendar(self):
        calendar = self.read_calendar("")
        self.assertEqual(calendar.cal_timezone_info, ZoneInfo("Europe/Berlin"))
        self.assertEqual(calendar.events_data, {})

    def test_all_day_event_without_timezone(self):
        start = dt.date.today() + dt.timedelta(days=2)
        end = start + dt.timedelta(days=1)
        calendar = self.read_calendar(
            "BEGIN:VEVENT\nUID:test-event\nSUMMARY:Holiday\nDTSTAMP:20260101T000000Z\n"
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}\nDTEND;VALUE=DATE:{end:%Y%m%d}\nEND:VEVENT\n"
        )
        event, = calendar.events_data.values()
        self.assertEqual((event.dt_start, event.dt_end), (start, end))
        self.assertEqual(calendar.cal_timezone_info, ZoneInfo("Europe/Berlin"))

    def test_mixed_calendar_without_explicit_end_times(self):
        day = dt.date.today() + dt.timedelta(days=2)
        start = dt.datetime.combine(day, dt.time(10), tzinfo=dt.UTC)
        calendar = self.read_calendar(
            "BEGIN:VEVENT\nUID:meeting\nDTSTAMP:20260101T000000Z\nSUMMARY:Meeting\n"
            f"DTSTART:{day:%Y%m%d}T100000Z\nDURATION:PT90M\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:reminder\nDTSTAMP:20260101T000000Z\nSUMMARY:Reminder\n"
            f"DTSTART:{day:%Y%m%d}T100000Z\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:holiday\nDTSTAMP:20260101T000000Z\nSUMMARY:Holiday\n"
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}\nEND:VEVENT\n"
        )
        self.assertEqual(
            {event.uid: event.dt_end for event in calendar.events_data.values()},
            {"meeting": start + dt.timedelta(minutes=90), "reminder": start, "holiday": day + dt.timedelta(days=1)},
        )

    def test_explicit_timezone(self):
        calendar = self.read_calendar("X-WR-TIMEZONE:America/New_York\n")
        self.assertEqual(calendar.cal_timezone_info, ZoneInfo("America/New_York"))
