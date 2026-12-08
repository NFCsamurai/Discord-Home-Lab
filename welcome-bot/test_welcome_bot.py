import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import holidays

from welcome_bot import (
    CalendarEvent,
    _replace_message,
    build_daily_message,
    build_greeting_message,
    fetch_calendar_events,
)


class WelcomeBotTests(unittest.TestCase):
    def test_daily_message_includes_date_weather_and_plans(self):
        local_timezone = ZoneInfo("America/New_York")
        event = CalendarEvent(
            title="Team meeting",
            starts_at=date(2026, 12, 7),
        )

        message = build_daily_message(
            date(2026, 12, 7),
            "Weather in Boston: Clear.",
            [event],
            local_timezone,
        )

        self.assertIn("Welcome, Z!", message)
        self.assertIn("Monday, December 7, 2026", message)
        self.assertIn("Weather in Boston", message)
        self.assertIn("Team meeting", message)

    def test_empty_day_has_clear_calendar_message(self):
        message = build_daily_message(
            date(2026, 12, 7),
            "Weather in Boston: Clear.",
            [],
            ZoneInfo("America/New_York"),
        )

        self.assertIn("Nothing on the calendar today.", message)

    def test_birthday_and_christmas_greetings_are_combined(self):
        message = build_greeting_message("Christmas Day", has_birthday=True)

        self.assertIn("Happy birthday", message)
        self.assertIn("Merry Christmas", message)

    def test_no_occasion_produces_no_greeting(self):
        self.assertIsNone(build_greeting_message(None, has_birthday=False))

    def test_us_christmas_is_detected(self):
        us_holidays = holidays.country_holidays("US", years=[2026])

        self.assertEqual(us_holidays.get(date(2026, 12, 25)), "Christmas Day")

    @patch("welcome_bot._send_message", return_value={"id": "new-message"})
    @patch("welcome_bot._discord_request")
    def test_replacing_daily_message_deletes_the_previous_one(
        self, discord_request, send_message
    ):
        with TemporaryDirectory() as directory:
            state_path = Path(directory) / "welcome_state.json"
            state = {
                "daily": {
                    "channel_id": "123",
                    "message_id": "old-message",
                }
            }
            with patch("welcome_bot.STATE_FILE", state_path):
                _replace_message("daily", "123", "Today's update", state, "token")

            self.assertEqual(
                discord_request.call_args.args,
                (
                    "DELETE",
                    "/channels/123/messages/old-message",
                    "token",
                ),
            )
            send_message.assert_called_once_with("123", "Today's update", "token")
            self.assertEqual(
                state["daily"],
                {"channel_id": "123", "message_id": "new-message"},
            )
            self.assertEqual(
                json.loads(state_path.read_text(encoding="utf-8")),
                state,
            )

    @patch("welcome_bot.requests.get")
    def test_calendar_expands_yearly_birthday_events(self, get):
        calendar_data = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:birthday
DTSTART;VALUE=DATE:20200115
DTEND;VALUE=DATE:20200116
RRULE:FREQ=YEARLY
SUMMARY:Alex Birthday
END:VEVENT
END:VCALENDAR
"""
        response = Mock(ok=True, content=calendar_data)
        get.return_value = response

        events = fetch_calendar_events(
            "https://calendar.example/private.ics",
            date(2026, 1, 15),
        )

        self.assertEqual([event.title for event in events], ["Alex Birthday"])
        get.assert_called_once_with(
            "https://calendar.example/private.ics",
            timeout=20,
        )


if __name__ == "__main__":
    unittest.main()
