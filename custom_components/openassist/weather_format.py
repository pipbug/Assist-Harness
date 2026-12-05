"""Spoken-ready weather summaries for the get_weather tool.

Small models misread raw forecast lists: they describe hours that have passed,
say condition codes aloud, and invent highs and lows. This module does that
work in code. It turns forecast entries into short lines a voice assistant can
read back almost word for word: plain condition words, the chance of
precipitation already in words, times in words, and temperature ranges taken
only from the data.

Kept free of Home Assistant imports so it can be unit-tested alone. The tool
passes in entries whose ``dt`` (hourly) or ``date`` (daily) is already local.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable

DAYS = ("today", "tomorrow", "week")

# The night layout (tonight, then tomorrow morning) runs from EVENING_HOUR
# until NIGHT_END_HOUR. Before NIGHT_END_HOUR, "tomorrow" means the coming
# daytime, which is today's date: at one in the morning nobody asking about
# tomorrow means the day after.
EVENING_HOUR = 18
NIGHT_END_HOUR = 5

# Most segments in one period; more reads as a list of hours
MAX_SEGMENTS = 3

# A lone wet hour below this amount (mm), with dry hours on both sides, is
# treated as dry: a 0.2 mm blip should not make "rain from eleven" out of a
# day whose rain starts at three. Hours with a chance of precipitation are
# never dropped this way.
ISOLATED_WET_MAX_MM = 0.5

CONDITION_WORDS = {
    "clear-night": "clear",
    "cloudy": "cloudy",
    "exceptional": "unusual weather",
    "fog": "foggy",
    "lightning": "thunderstorms",
    "partlycloudy": "partly cloudy",
    "sunny": "sunny",
    "windy": "windy",
    "windy-variant": "windy and cloudy",
}

# Conditions that are themselves precipitation, and how to say them
PRECIP_CONDITIONS = {
    "hail": "hail",
    "lightning-rainy": "thunderstorms",
    "pouring": "heavy rain",
    "rainy": "rain",
    "snowy": "snow",
    "snowy-rainy": "sleet",
}

_HOUR_WORDS = (
    "twelve", "one", "two", "three", "four", "five",
    "six", "seven", "eight", "nine", "ten", "eleven",
)


def hour_words(hour: int) -> str:
    """Spoken clock hour: "midnight", "noon", "two in the afternoon"."""
    if hour == 0:
        return "midnight"
    if hour == 12:
        return "noon"
    word = _HOUR_WORDS[hour % 12]
    if hour < 12:
        return f"{word} in the morning"
    if hour < EVENING_HOUR:
        return f"{word} in the afternoon"
    return f"{word} in the evening"


def chance_word(probability: Any) -> str | None:
    """Chance of precipitation in words; None below 20 percent."""
    try:
        value = float(probability)
    except (TypeError, ValueError):
        return None
    if value < 20:
        return None
    if value < 50:
        return "possible"
    if value < 80:
        return "likely"
    return "expected"


# Precipitation amount in mm when a provider gives no probability (Met.no):
# (upper bound, words). Hourly and daily totals need different scales.
HOURLY_AMOUNT_WORDS = ((0.1, None), (1.0, "light {kind}"), (4.0, "{kind}"), (float("inf"), "heavy {kind}"))
DAILY_AMOUNT_WORDS = ((1.0, None), (5.0, "light {kind}"), (15.0, "{kind}"), (float("inf"), "heavy {kind}"))


def _amount_mm(entry: dict[str, Any], precip_unit: str | None) -> float | None:
    try:
        amount = float(entry["precipitation"])
    except (KeyError, TypeError, ValueError):
        return None
    if precip_unit and str(precip_unit).strip().lower() in ("in", "inch", "inches"):
        amount *= 25.4
    return amount


def amount_words(amount_mm: float | None, kind: str, daily: bool) -> str | None:
    """Precipitation amount in words, or None when it is too small to mention."""
    if amount_mm is None:
        return None
    for bound, words in DAILY_AMOUNT_WORDS if daily else HOURLY_AMOUNT_WORDS:
        if amount_mm < bound:
            return words.format(kind=kind) if words else None
    return None


def _is_fahrenheit(unit: str | None) -> bool:
    return bool(unit) and "F" in str(unit).upper()


def _precip_kind(condition: str | None, temperature: Any, unit: str | None) -> str:
    """Rain or snow when the condition itself does not say."""
    if condition in PRECIP_CONDITIONS:
        return PRECIP_CONDITIONS[condition]
    try:
        temp = float(temperature)
    except (TypeError, ValueError):
        return "rain"
    threshold = 34.0 if _is_fahrenheit(unit) else 1.0
    return "rain" if temp > threshold else "snow"


def condition_words(condition: str | None) -> str:
    """Plain words for a Home Assistant condition code."""
    if not condition:
        return "no conditions given"
    if condition in PRECIP_CONDITIONS:
        return PRECIP_CONDITIONS[condition]
    return CONDITION_WORDS.get(condition, condition.replace("-", " "))


def entry_phrase(
    entry: dict[str, Any],
    unit: str | None,
    precip_unit: str | None = None,
    daily: bool = False,
) -> str:
    """One forecast entry as words: "partly cloudy", "rain likely", "light rain".

    The chance of precipitation is used when the provider gives one. Otherwise
    the amount is, so a "cloudy" day with 6 mm of rain still says rain. When
    precipitation is in play the sky words are dropped: it is what matters, and
    it keeps neighbouring hours from flickering between "cloudy, rain likely"
    and "partly cloudy, rain likely".
    """
    condition = entry.get("condition")
    kind = _precip_kind(condition, entry.get("temperature"), unit)
    chance = chance_word(entry.get("precipitation_probability"))
    if chance:
        return f"{kind} {chance}"
    if entry.get("precipitation_probability") is None:
        amount = amount_words(_amount_mm(entry, precip_unit), kind, daily)
        if amount:
            return amount
    if condition in PRECIP_CONDITIONS:
        return kind
    return condition_words(condition)


def _is_precip_phrase(phrase: str) -> bool:
    return any(kind in phrase for kind in set(PRECIP_CONDITIONS.values()) | {"snow", "rain"})


def _hour_key(entry: dict[str, Any], unit: str | None, precip_unit: str | None) -> tuple[str, str]:
    """("wet", kind) for a precipitation hour, ("dry", sky words) otherwise.

    Wet hours are grouped by kind only, not intensity: amounts that hover
    around a threshold would otherwise split one stretch of rain into many.
    """
    phrase = entry_phrase(entry, unit, precip_unit)
    if _is_precip_phrase(phrase):
        return ("wet", _precip_kind(entry.get("condition"), entry.get("temperature"), unit))
    return ("dry", phrase)


def _wet_phrase(entries: list[dict[str, Any]], kind: str, precip_unit: str | None) -> str:
    """A stretch of precipitation named by its peak chance or peak amount."""
    chances = []
    for entry in entries:
        try:
            chances.append(float(entry["precipitation_probability"]))
        except (KeyError, TypeError, ValueError):
            continue
    if chances:
        word = chance_word(max(chances))
        return f"{kind} {word}" if word else kind
    amounts = [a for a in (_amount_mm(e, precip_unit) for e in entries) if a is not None]
    if amounts:
        return amount_words(max(amounts), kind, daily=False) or kind
    return kind


def _segments(
    entries: list[dict[str, Any]], unit: str | None, precip_unit: str | None = None
) -> list[list[Any]]:
    """Consecutive hours with the same key: [key, start_hour, entries]."""
    segments: list[list[Any]] = []
    for entry in entries:
        key = _hour_key(entry, unit, precip_unit)
        if segments and segments[-1][0] == key:
            segments[-1][2].append(entry)
        else:
            segments.append([key, entry["dt"].hour, [entry]])
    return segments


def _merge(segments: list[list[Any]]) -> list[list[Any]]:
    """Fold short dry segments into their neighbour until few enough remain.

    A dry hour between two wet ones is noise; a wet hour is never hidden.
    """
    segments = [[s[0], s[1], list(s[2])] for s in segments]
    while len(segments) > MAX_SEGMENTS:
        dry = [i for i, s in enumerate(segments) if i > 0 and s[0][0] == "dry"]
        pool = dry or list(range(1, len(segments)))
        index = min(pool, key=lambda i: len(segments[i][2]))
        previous = segments[index - 1]
        # A dry gap folded into a wet stretch stays wet; otherwise keep the earlier key
        segments[index - 1] = [previous[0], previous[1], previous[2] + segments[index][2]]
        del segments[index]
        merged: list[list[Any]] = []
        for segment in segments:
            if merged and merged[-1][0] == segment[0]:
                merged[-1][2].extend(segment[2])
            else:
                merged.append(segment)
        segments = merged
    return segments


def _segment_phrase(segment: list[Any], precip_unit: str | None) -> str:
    (category, value), _start, entries = segment
    if category == "wet":
        wet = [e for e in entries if _amount_mm(e, precip_unit) or e.get("precipitation_probability") is not None]
        return _wet_phrase(wet or entries, value, precip_unit)
    return value


def describe_hours(
    entries: list[dict[str, Any]], unit: str | None, precip_unit: str | None = None
) -> str | None:
    """How a run of hourly entries changes, in one clause."""
    if not entries:
        return None
    segments = _merge(_segments(entries, unit, precip_unit))
    parts = [_segment_phrase(segments[0], precip_unit)]
    for segment in segments[1:]:
        parts.append(f"{_segment_phrase(segment, precip_unit)} from {hour_words(segment[1])}")
    return ", then ".join(parts)


def drop_isolated_blips(
    hourly: list[dict[str, Any]], unit: str | None, precip_unit: str | None = None
) -> list[dict[str, Any]]:
    """Copy of the hourly list with lone small wet hours made dry.

    Runs on the whole forecast before it is cut into periods, so an hour at
    the edge of a period is judged by its real neighbours.
    """
    keys = [_hour_key(entry, unit, precip_unit) for entry in hourly]
    result = list(hourly)
    for i, entry in enumerate(hourly):
        if keys[i][0] != "wet" or not 0 < i < len(hourly) - 1:
            continue
        if keys[i - 1][0] != "dry" or keys[i + 1][0] != "dry":
            continue
        if entry.get("precipitation_probability") is not None:
            continue
        amount = _amount_mm(entry, precip_unit)
        if amount is not None and amount < ISOLATED_WET_MAX_MM:
            previous = hourly[i - 1]
            result[i] = {**entry, "condition": previous.get("condition"), "precipitation": 0}
    return result


def _temps(entries: Iterable[dict[str, Any]], key: str = "temperature") -> list[float]:
    values = []
    for entry in entries:
        try:
            values.append(float(entry[key]))
        except (KeyError, TypeError, ValueError):
            continue
    return values


def _range(values: list[float]) -> str | None:
    if not values:
        return None
    low, high = round(min(values)), round(max(values))
    if low == high:
        return f"around {high} degrees"
    return f"{low} to {high} degrees"


def _sentence(label: str, text: str | None) -> str | None:
    return f"{label}: {text}." if text else None


def _hours_between(hourly, start: datetime, end: datetime):
    return [e for e in hourly if start <= e["dt"] < end]


def _daily_for(daily, day: date):
    for entry in daily:
        if entry.get("date") == day:
            return entry
    return None


def _day_temps(day_entry, hours) -> str | None:
    """Temperature range for a day: hourly data first, then the daily entry."""
    text = _range(_temps(hours))
    if text:
        return text
    if day_entry is None:
        return None
    high = _temps([day_entry])
    low = _temps([day_entry], "templow")
    if high and low:
        return _range(high + low)
    if high:
        return f"high {round(high[0])} degrees"
    return None


def _now_line(current: dict[str, Any]) -> str | None:
    words = condition_words(current.get("condition")) if current.get("condition") else None
    temps = _temps([current])
    if temps and words:
        return f"Now: {round(temps[0])} degrees, {words}."
    if temps:
        return f"Now: {round(temps[0])} degrees."
    if words:
        return f"Now: {words}."
    return None


def build_report(
    day: str,
    now: datetime,
    current: dict[str, Any],
    hourly: list[dict[str, Any]],
    daily: list[dict[str, Any]],
    unit: str | None = None,
    precip_unit: str | None = None,
) -> str:
    """Short lines describing ``day``: "today", "tomorrow", or "week".

    ``now`` and every hourly ``dt`` are local, timezone-aware datetimes. Each
    daily entry carries a local ``date``. Hours before ``now`` are dropped, so
    the model cannot describe the past.
    """
    day = day if day in DAYS else "today"
    upcoming = sorted((e for e in hourly if e.get("dt") and e["dt"] > now), key=lambda e: e["dt"])
    upcoming = drop_isolated_blips(upcoming, unit, precip_unit)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    night = now.hour >= EVENING_HOUR or now.hour < NIGHT_END_HOUR
    # Midnight that starts the coming day; today's when it is past midnight
    tomorrow_start = midnight if now.hour < NIGHT_END_HOUR else midnight + timedelta(days=1)
    tomorrow_end = tomorrow_start + timedelta(days=1)
    tomorrow = tomorrow_start.date()
    lines: list[str | None] = []

    if day == "today":
        lines.append(_now_line(current))
        # A figure that only repeats the current temperature invites padding
        # such as "with the temperature staying at 7 degrees"; leave it out
        now_temp = _temps([current])
        now_rounded = round(now_temp[0]) if now_temp else None
        if not night:
            rest = _hours_between(upcoming, now, midnight + timedelta(days=1))
            lines.append(_sentence("Rest of today", describe_hours(rest, unit, precip_unit)))
            rest_temps = _temps(rest)
            changes = not rest_temps or now_rounded is None or {round(min(rest_temps)), round(max(rest_temps))} != {now_rounded}
            if changes:
                lines.append(_sentence("Temperatures for the rest of today", _range(rest_temps)))
        else:
            tonight = _hours_between(upcoming, now, tomorrow_start + timedelta(hours=6))
            morning = _hours_between(upcoming, tomorrow_start + timedelta(hours=6), tomorrow_start + timedelta(hours=12))
            lines.append(_sentence("Tonight", describe_hours(tonight, unit, precip_unit)))
            tonight_temps = _temps(tonight)
            if tonight_temps and (now_rounded is None or round(min(tonight_temps)) < now_rounded):
                lines.append(_sentence("Tonight's low", _low(tonight)))
            lines.append(_sentence("Tomorrow morning", describe_hours(morning, unit, precip_unit)))

    elif day == "tomorrow":
        all_day = _hours_between(upcoming, tomorrow_start, tomorrow_end)
        waking = [e for e in all_day if e["dt"].hour >= 6]
        entry = _daily_for(daily, tomorrow)
        described = describe_hours(waking, unit, precip_unit)
        if described is None and entry is not None:
            described = entry_phrase(entry, unit, precip_unit, daily=True)
        # The weekday lets the model and the listener check which day this is
        lines.append(_sentence(f"Tomorrow, {tomorrow.strftime('%A')}", described))
        lines.append(_sentence("Tomorrow's temperatures", _day_temps(entry, all_day)))

    else:
        days = sorted((e for e in daily if e.get("date") and e["date"] >= tomorrow), key=lambda e: e["date"])[:5]
        parts = []
        for entry in days:
            hours = [e for e in upcoming if e["dt"].date() == entry["date"]]
            text = f"{entry['date'].strftime('%A')} {entry_phrase(entry, unit, precip_unit, daily=True)}"
            temps = _day_temps(entry, hours)
            parts.append(f"{text}, {temps}" if temps else text)
        lines.append(_sentence("Next days", "; ".join(parts) if parts else None))

    text = "\n".join(line for line in lines if line)
    return text or "No forecast is available."


def _low(entries) -> str | None:
    values = _temps(entries)
    return f"{round(min(values))} degrees" if values else None
