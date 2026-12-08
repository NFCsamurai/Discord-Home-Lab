import json
import os
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import holidays
import recurring_ical_events
import requests
from icalendar import Calendar

DISCORD_API = "https://discord.com/api/v10"
STATE_FILE = Path(__file__).with_name("welcome_state.json")
WEATHER_API = "https://api.open-meteo.com/v1/forecast"
MAX_MESSAGE_LENGTH = 1900

WEATHER_CODES = {
    0: "Clear",
    1: "Mostly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Freezing fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Rain showers",
    82: "Heavy rain showers",
    85: "Snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Heavy thunderstorm with hail",
}


@dataclass(frozen=True)
class Config:
    bot_token: str
    user_id: str
    daily_channel_id: str
    greetings_channel_id: str
    timezone: ZoneInfo
    weather_location: str
    latitude: float
    longitude: float
    temperature_unit: str
    holiday_country: str
    calendar_ical_url: str


@dataclass(frozen=True)
class CalendarEvent:
    title: str
    starts_at: date | datetime


def _required_setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing required setting: {name}")
    return value


def _channel_id(name: str) -> str:
    value = _required_setting(name)
    if not value.isdigit():
        raise ValueError(f"{name} must be a numeric Discord channel ID.")
    return value


def _user_id() -> str:
    value = _required_setting("DISCORD_USER_ID")
    if not value.isdigit():
        raise ValueError("DISCORD_USER_ID must be a numeric Discord user ID.")
    return value


def load_config() -> Config:
    timezone_name = _required_setting("TIMEZONE")
    try:
        local_timezone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"TIMEZONE is not a valid IANA timezone: {timezone_name}") from exc

    try:
        latitude = float(_required_setting("WEATHER_LATITUDE"))
        longitude = float(_required_setting("WEATHER_LONGITUDE"))
    except ValueError as exc:
        raise ValueError("Weather coordinates must be valid numbers.") from exc
    if not -90 <= latitude <= 90:
        raise ValueError("WEATHER_LATITUDE must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("WEATHER_LONGITUDE must be between -180 and 180.")

    temperature_unit = os.environ.get("TEMPERATURE_UNIT", "fahrenheit").strip().lower()
    if temperature_unit not in {"fahrenheit", "celsius"}:
        raise ValueError("TEMPERATURE_UNIT must be fahrenheit or celsius.")

    daily_channel_id = _channel_id("DAILY_CHANNEL_ID")
    greetings_channel_id = _channel_id("GREETINGS_CHANNEL_ID")

    return Config(
        bot_token=_required_setting("DISCORD_BOT_TOKEN"),
        user_id=_user_id(),
        daily_channel_id=daily_channel_id,
        greetings_channel_id=greetings_channel_id,
        timezone=local_timezone,
        weather_location=_required_setting("WEATHER_LOCATION"),
        latitude=latitude,
        longitude=longitude,
        temperature_unit=temperature_unit,
        holiday_country=os.environ.get("HOLIDAY_COUNTRY", "US").strip().upper(),
        calendar_ical_url=_required_setting("GOOGLE_CALENDAR_ICAL_URL"),
    )


def fetch_weather(config: Config) -> str:
    params = {
        "latitude": config.latitude,
        "longitude": config.longitude,
        "current": "temperature_2m,apparent_temperature,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min",
        "temperature_unit": config.temperature_unit,
        "timezone": str(config.timezone),
        "forecast_days": 1,
    }
    try:
        response = requests.get(WEATHER_API, params=params, timeout=20)
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach the weather service.") from exc
    if not response.ok:
        raise RuntimeError(f"Weather service returned HTTP {response.status_code}.")

    data = response.json()
    try:
        current = data["current"]
        daily = data["daily"]
        temperature = current["temperature_2m"]
        feels_like = current["apparent_temperature"]
        weather_code = int(current["weather_code"])
        high = daily["temperature_2m_max"][0]
        low = daily["temperature_2m_min"][0]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Weather service returned an incomplete forecast.") from exc

    unit = "°F" if config.temperature_unit == "fahrenheit" else "°C"
    condition = WEATHER_CODES.get(weather_code, f"Unknown conditions (code {weather_code})")
    return (
        f"**Weather in {config.weather_location}:** {condition}, "
        f"{temperature:g}{unit} (feels like {feels_like:g}{unit}); "
        f"high {high:g}{unit}, low {low:g}{unit}."
    )


def fetch_calendar_events(
    calendar_ical_url: str, today: date
) -> list[CalendarEvent]:
    try:
        response = requests.get(calendar_ical_url, timeout=20)
    except requests.RequestException:
        raise RuntimeError(
            "Could not reach Google Calendar; check its secret iCal URL."
        ) from None
    if not response.ok:
        raise RuntimeError(
            f"Google Calendar returned HTTP {response.status_code}; check its secret iCal URL."
        )

    try:
        calendar = Calendar.from_ical(response.content)
        occurrences = recurring_ical_events.of(calendar).at(today)
        events = []
        for component in occurrences:
            if str(component.get("STATUS", "")).upper() == "CANCELLED":
                continue
            starts_at = component.decoded("DTSTART")
            if not isinstance(starts_at, (date, datetime)):
                raise ValueError("Calendar event has an unsupported start date.")
            title = str(component.get("SUMMARY", "Untitled event")).strip()
            events.append(CalendarEvent(title=title or "Untitled event", starts_at=starts_at))
    except (ValueError, TypeError, KeyError) as exc:
        raise RuntimeError("Could not parse the Google Calendar feed.") from exc

    return events


def _event_sort_key(event: CalendarEvent, local_timezone: ZoneInfo) -> datetime:
    start = event.starts_at
    if isinstance(start, datetime):
        if start.tzinfo is None:
            start = start.replace(tzinfo=local_timezone)
        return start.astimezone(local_timezone)
    return datetime.combine(start, time.min, tzinfo=local_timezone)


def _format_event(event: CalendarEvent, local_timezone: ZoneInfo) -> str:
    start = event.starts_at
    if isinstance(start, datetime):
        if start.tzinfo is None:
            start = start.replace(tzinfo=local_timezone)
        local_start = start.astimezone(local_timezone)
        event_time = local_start.strftime("%I:%M %p").lstrip("0")
        return f"• {event_time} — {event.title}"
    return f"• All day — {event.title}"


def build_daily_message(
    today: date,
    weather: str,
    events: list[CalendarEvent],
    local_timezone: ZoneInfo,
    user_id: str,
    holiday_name: str | None = None,
) -> str:
    date_line = today.strftime("%A, %B %d, %Y").replace(" 0", " ")
    lines = [
        f"🌅 **Good morning, <@{user_id}>!**",
        f"**{date_line}**",
        "",
        weather,
        "",
        "**Today's plans:**",
    ]
    if holiday_name:
        lines.insert(1, f"🎉 Today's holiday: **{holiday_name}**.")
    if events:
        ordered_events = sorted(events, key=lambda event: _event_sort_key(event, local_timezone))
        lines.extend(_format_event(event, local_timezone) for event in ordered_events[:15])
        if len(ordered_events) > 15:
            lines.append(f"• And {len(ordered_events) - 15} more event(s).")
    else:
        lines.append("• Nothing on the calendar today.")
    return _limit_message("\n".join(lines))


def build_greeting_message(
    holiday_name: str | None, has_birthday: bool, user_id: str
) -> str | None:
    greetings = []
    if has_birthday:
        greetings.append(
            f"🎂 Happy birthday to everyone celebrating today, <@{user_id}>!"
        )
    if holiday_name:
        normalized = holiday_name.lower()
        if "christmas" in normalized:
            greetings.append(f"🎄 Merry Christmas, <@{user_id}>!")
        elif "thanksgiving" in normalized:
            greetings.append(f"🦃 Happy Thanksgiving, <@{user_id}>!")
        elif "new year's" in normalized or "new year" in normalized:
            greetings.append(f"🎉 Happy New Year, <@{user_id}>!")
        else:
            greetings.append(f"🎉 Happy {holiday_name}, <@{user_id}>!")
    if not greetings:
        return None
    return _limit_message("\n".join(greetings))


def _limit_message(message: str) -> str:
    if len(message) <= MAX_MESSAGE_LENGTH:
        return message
    return message[: MAX_MESSAGE_LENGTH - 24].rstrip() + "\n… (message shortened)"


def _load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"Could not read bot state file: {STATE_FILE.name}") from exc
    if not isinstance(state, dict):
        raise RuntimeError("Bot state file must contain a JSON object.")
    return state


def _save_state(state: dict) -> None:
    temporary_file = STATE_FILE.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary_file.replace(STATE_FILE)


def _discord_request(
    method: str,
    path: str,
    bot_token: str,
    *,
    allow_not_found: bool = False,
    **kwargs,
) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bot {bot_token}"
    headers["Content-Type"] = "application/json"
    try:
        response = requests.request(
            method,
            f"{DISCORD_API}{path}",
            headers=headers,
            timeout=20,
            **kwargs,
        )
    except requests.RequestException:
        raise RuntimeError("Discord API request failed.") from None
    if not response.ok and not (allow_not_found and response.status_code == 404):
        raise RuntimeError(f"Discord API returned HTTP {response.status_code}.")
    return response


def _delete_previous_message(
    key: str, state: dict, bot_token: str
) -> None:
    previous = state.get(key)
    if previous is None:
        return
    if not isinstance(previous, dict):
        raise RuntimeError(f"Invalid {key} message entry in bot state.")
    channel_id = previous.get("channel_id")
    message_id = previous.get("message_id")
    if not isinstance(channel_id, str) or not isinstance(message_id, str):
        raise RuntimeError(f"Invalid {key} message IDs in bot state.")

    _discord_request(
        "DELETE",
        f"/channels/{channel_id}/messages/{message_id}",
        bot_token,
        allow_not_found=True,
    )
    state.pop(key)
    _save_state(state)


def _send_message(
    channel_id: str, content: str, bot_token: str, user_id: str
) -> dict:
    response = _discord_request(
        "POST",
        f"/channels/{channel_id}/messages",
        bot_token,
        json={
            "content": content,
            "allowed_mentions": {"parse": [], "users": [user_id]},
        },
    )
    try:
        message = response.json()
        if not isinstance(message, dict) or not message.get("id"):
            raise ValueError("Discord response did not include a message ID.")
    except (ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("Discord did not return a valid message ID.") from exc
    return message


def _replace_message(
    key: str,
    channel_id: str,
    content: str | None,
    state: dict,
    bot_token: str,
    user_id: str,
) -> None:
    _delete_previous_message(key, state, bot_token)
    if content is None:
        return
    message = _send_message(channel_id, content, bot_token, user_id)
    state[key] = {"channel_id": channel_id, "message_id": str(message["id"])}
    _save_state(state)


def main() -> None:
    config = load_config()
    now = datetime.now(config.timezone)
    today = now.date()

    weather = fetch_weather(config)
    events = fetch_calendar_events(config.calendar_ical_url, today)

    try:
        holiday_name = holidays.country_holidays(
            config.holiday_country, years=[today.year]
        ).get(today)
    except (KeyError, NotImplementedError) as exc:
        raise ValueError(
            f"HOLIDAY_COUNTRY is not supported: {config.holiday_country}"
        ) from exc
    daily_message = build_daily_message(
        today, weather, events, config.timezone, config.user_id, holiday_name
    )
    has_birthday = any("birthday" in event.title.lower() for event in events)
    greeting_message = build_greeting_message(
        holiday_name, has_birthday, config.user_id
    )

    state = _load_state()
    _replace_message(
        "daily",
        config.daily_channel_id,
        daily_message,
        state,
        config.bot_token,
        config.user_id,
    )
    _replace_message(
        "greetings",
        config.greetings_channel_id,
        greeting_message,
        state,
        config.bot_token,
        config.user_id,
    )


if __name__ == "__main__":
    main()
