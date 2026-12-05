"""Unit tests for the get_weather wording.

The module is loaded from the file so these tests do not need Home Assistant.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MODULE = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "openassist"
    / "weather_format.py"
)
_SPEC = importlib.util.spec_from_file_location("weather_format", _MODULE)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MOD)

TZ = timezone(timedelta(hours=-7))
NOW_DAY = datetime(2026, 11, 28, 9, 30, tzinfo=TZ)
NOW_EVENING = datetime(2026, 11, 28, 23, 2, tzinfo=TZ)


def _hours(start, conditions):
    """Hourly entries from (condition, chance, temp) tuples."""
    return [
        {
            "dt": start + timedelta(hours=i),
            "condition": c,
            "precipitation_probability": p,
            "temperature": t,
        }
        for i, (c, p, t) in enumerate(conditions)
    ]


def test_hour_words():
    assert _MOD.hour_words(0) == "midnight"
    assert _MOD.hour_words(12) == "noon"
    assert _MOD.hour_words(2) == "two in the morning"
    assert _MOD.hour_words(14) == "two in the afternoon"
    assert _MOD.hour_words(19) == "seven in the evening"


def test_chance_words():
    assert _MOD.chance_word(10) is None
    assert _MOD.chance_word(20) == "possible"
    assert _MOD.chance_word(60) == "likely"
    assert _MOD.chance_word(85) == "expected"
    assert _MOD.chance_word(None) is None


def test_condition_codes_never_leak():
    for code in ("partlycloudy", "lightning-rainy", "clear-night", "snowy-rainy", "windy-variant"):
        assert code not in _MOD.condition_words(code)


def test_snow_below_threshold_rain_above():
    cold = {"condition": "cloudy", "precipitation_probability": 60, "temperature": 0}
    warm = {"condition": "cloudy", "precipitation_probability": 60, "temperature": 5}
    assert _MOD.entry_phrase(cold, "°C") == "snow likely"
    assert _MOD.entry_phrase(warm, "°C") == "rain likely"
    assert _MOD.entry_phrase({**cold, "temperature": 33}, "°F") == "snow likely"


def test_today_daytime_drops_past_hours_and_uses_real_range():
    start = NOW_DAY.replace(hour=6, minute=0)
    hourly = _hours(
        start,
        [("sunny", 0, 2)] * 4  # 6 to 9 AM, already past
        + [("cloudy", 10, 7)] * 4  # 10 AM to 1 PM
        + [("rainy", 60, 9)] * 5  # 2 PM to 6 PM
        + [("cloudy", 30, 6)] * 6,  # 7 PM to midnight
    )
    report = _MOD.build_report("today", NOW_DAY, {"condition": "cloudy", "temperature": 6.6}, hourly, [], "°C")
    assert report.splitlines()[0] == "Now: 7 degrees, cloudy."
    assert "sunny" not in report
    assert "rain likely from two in the afternoon" in report
    assert "6 to 9 degrees" in report  # past 2 degrees excluded
    assert "high" not in report.lower()


def test_evening_layout_is_tonight_then_tomorrow_morning():
    start = NOW_EVENING.replace(minute=0) + timedelta(hours=1)  # midnight
    hourly = _hours(start, [("cloudy", 10, 6)] * 6 + [("rainy", 55, 5)] * 6)
    report = _MOD.build_report("today", NOW_EVENING, {"condition": "cloudy", "temperature": 7}, hourly, [], "°C")
    assert "Tonight: cloudy." in report
    assert "Tonight's low: 6 degrees." in report
    assert "Tomorrow morning: rain likely." in report
    assert "afternoon" not in report


def test_tomorrow_from_hourly():
    start = datetime(2026, 11, 29, 0, 0, tzinfo=TZ)
    hourly = _hours(start, [("cloudy", 0, 4)] * 6 + [("rainy", 65, 6)] * 6 + [("cloudy", 30, 9)] * 12)
    report = _MOD.build_report("tomorrow", NOW_EVENING, {}, hourly, [], "°C")
    # One wet stretch, named by its peak chance
    assert report.startswith("Tomorrow, Sunday: rain likely.")
    assert "Tomorrow's temperatures: 4 to 9 degrees." in report


def test_tomorrow_falls_back_to_daily():
    daily = [{"date": datetime(2026, 11, 29).date(), "condition": "rainy", "precipitation_probability": 70, "temperature": 9, "templow": 4}]
    report = _MOD.build_report("tomorrow", NOW_EVENING, {}, [], daily, "°C")
    assert report == "Tomorrow, Sunday: rain likely.\nTomorrow's temperatures: 4 to 9 degrees."


def test_daily_without_low_says_high_only():
    daily = [{"date": datetime(2026, 11, 29).date(), "condition": "cloudy", "temperature": 8.4}]
    report = _MOD.build_report("tomorrow", NOW_EVENING, {}, [], daily, "°C")
    assert "high 8 degrees" in report


def test_week_skips_today_and_names_days():
    base = datetime(2026, 11, 28).date()
    daily = [
        {"date": base + timedelta(days=i), "condition": c, "precipitation_probability": p, "temperature": t, "templow": t - 5}
        for i, (c, p, t) in enumerate([("sunny", 0, 10), ("rainy", 70, 9), ("cloudy", 10, 8)])
    ]
    report = _MOD.build_report("week", NOW_DAY, {}, [], daily, "°C")
    assert report == "Next days: Sunday rain likely, 4 to 9 degrees; Monday cloudy, 3 to 8 degrees."


def test_flicker_is_merged_but_rain_is_kept():
    start = NOW_DAY.replace(minute=0) + timedelta(hours=1)
    pattern = [("cloudy", 0, 7), ("partlycloudy", 0, 7), ("cloudy", 0, 7), ("partlycloudy", 0, 7), ("rainy", 60, 7), ("cloudy", 0, 7)]
    report = _MOD.build_report("today", NOW_DAY, {}, _hours(start, pattern), [], "°C")
    rest = [line for line in report.splitlines() if line.startswith("Rest of today")][0]
    assert "rain likely" in rest
    assert rest.count(", then ") <= _MOD.MAX_SEGMENTS - 1


def test_nothing_available():
    assert _MOD.build_report("today", NOW_DAY, {}, [], [], "°C") == "No forecast is available."


def test_unknown_day_means_today():
    report = _MOD.build_report("next tuesday", NOW_DAY, {"condition": "sunny", "temperature": 3}, [], [], "°C")
    assert report == "Now: 3 degrees, sunny."


NOW_NIGHT = datetime(2026, 11, 29, 0, 55, tzinfo=TZ)  # Sunday, just after midnight


def test_after_midnight_tomorrow_means_the_coming_daytime():
    start = datetime(2026, 11, 29, 1, 0, tzinfo=TZ)
    hourly = _hours(start, [("cloudy", 0, 4)] * 5 + [("rainy", 65, 6)] * 6 + [("cloudy", 0, 9)] * 37)
    report = _MOD.build_report("tomorrow", NOW_NIGHT, {}, hourly, [], "°C")
    assert report.startswith("Tomorrow, Sunday: rain likely, then cloudy from noon.")


def test_after_midnight_today_uses_the_night_layout():
    start = datetime(2026, 11, 29, 1, 0, tzinfo=TZ)
    hourly = _hours(start, [("cloudy", 10, 5)] * 5 + [("rainy", 60, 6)] * 6)
    report = _MOD.build_report("today", NOW_NIGHT, {"condition": "cloudy", "temperature": 5}, hourly, [], "°C")
    assert "Tonight: cloudy." in report
    assert "Tomorrow morning: rain likely." in report
    assert "Rest of today" not in report


def test_after_midnight_week_starts_with_the_coming_day():
    base = datetime(2026, 11, 29).date()
    daily = [
        {"date": base + timedelta(days=i), "condition": "cloudy", "temperature": 8, "templow": 3}
        for i in range(3)
    ]
    report = _MOD.build_report("week", NOW_NIGHT, {}, [], daily, "°C")
    assert report.startswith("Next days: Sunday cloudy")


# Met.no daily entries as returned by weather.home on 2026-11-29: no
# precipitation_probability, only the amount in mm
METNO_DAILY = [
    ("2026-11-29", "cloudy", 7.9, 6.5, 6.1),
    ("2026-11-30", "cloudy", 9.3, 6, 0.3),
    ("2026-12-01", "partlycloudy", 9.8, 5.7, 3),
    ("2026-12-02", "rainy", 7.6, 6.8, 3.5),
    ("2026-12-03", "cloudy", 8, 7.1, 4.2),
    ("2026-12-04", "rainy", 7.8, 6.9, 8.3),
]


def _metno_daily():
    return [
        {
            "date": datetime.fromisoformat(d).date(),
            "condition": c,
            "temperature": t,
            "templow": low,
            "precipitation": mm,
        }
        for d, c, t, low, mm in METNO_DAILY
    ]


def test_amount_words_scales():
    assert _MOD.amount_words(0.05, "rain", daily=False) is None
    assert _MOD.amount_words(0.5, "rain", daily=False) == "light rain"
    assert _MOD.amount_words(2, "rain", daily=False) == "rain"
    assert _MOD.amount_words(6, "rain", daily=False) == "heavy rain"
    assert _MOD.amount_words(0.3, "rain", daily=True) is None
    assert _MOD.amount_words(3, "rain", daily=True) == "light rain"
    assert _MOD.amount_words(6.1, "rain", daily=True) == "rain"
    assert _MOD.amount_words(20, "snow", daily=True) == "heavy snow"


def test_metno_tomorrow_after_midnight_says_rain_from_the_amount():
    report = _MOD.build_report("tomorrow", NOW_NIGHT, {}, [], _metno_daily(), "°C", "mm")
    assert report == "Tomorrow, Sunday: rain.\nTomorrow's temperatures: 6 to 8 degrees."


def test_metno_week():
    report = _MOD.build_report("week", NOW_NIGHT, {}, [], _metno_daily(), "°C", "mm")
    assert report == (
        "Next days: Sunday rain, 6 to 8 degrees; Monday cloudy, 6 to 9 degrees; "
        "Tuesday light rain, 6 to 10 degrees; Wednesday light rain, 7 to 8 degrees; "
        "Thursday light rain, 7 to 8 degrees."
    )


def test_hourly_amounts_without_probability():
    start = NOW_DAY.replace(minute=0) + timedelta(hours=1)
    hourly = [
        {"dt": start + timedelta(hours=i), "condition": "cloudy", "temperature": 7, "precipitation": mm}
        for i, mm in enumerate([0, 0, 0.4, 0.6, 1.5, 0])
    ]
    report = _MOD.build_report("today", NOW_DAY, {}, hourly, [], "°C", "mm")
    # Amounts that cross a threshold stay one stretch, named by the peak
    assert "Rest of today: cloudy, then rain from noon, then cloudy from three in the afternoon." in report


def test_inches_are_converted():
    entry = {"condition": "cloudy", "temperature": 50, "precipitation": 0.1}  # 2.5 mm
    assert _MOD.entry_phrase(entry, "°F", "in", daily=True) == "light rain"


# Met.no hourly amounts for Sunday 2026-11-29 in Victoria (local hours 6 to 23):
# a 0.2 mm blip at 11, dry until 3 PM, then 0.1 to 1.6 mm through the evening
METNO_SUNDAY_HOURLY = [0, 0, 0, 0, 0, 0.2, 0, 0, 0, 0.1, 0.4, 1, 0.9, 0.9, 1.6, 0.3, 0.2, 0.5]


def test_metno_hourly_sunday_reads_as_one_rain_stretch():
    start = datetime(2026, 11, 29, 6, 0, tzinfo=TZ)
    hourly = [
        {
            "dt": start + timedelta(hours=i),
            "condition": "rainy" if mm else "cloudy",
            "temperature": 7.5,
            "precipitation": mm,
        }
        for i, mm in enumerate(METNO_SUNDAY_HOURLY)
    ]
    report = _MOD.build_report("tomorrow", NOW_NIGHT, {}, hourly, [], "°C", "mm")
    # The 0.2 mm blip at 11 is dropped; the rain starts at three
    assert report.splitlines()[0] == "Tomorrow, Sunday: cloudy, then rain from three in the afternoon."


def _amount_hours(amounts, chance=None):
    start = NOW_DAY.replace(minute=0) + timedelta(hours=1)
    return [
        {
            "dt": start + timedelta(hours=i),
            "condition": "rainy" if mm else "cloudy",
            "temperature": 7,
            "precipitation": mm,
            **({"precipitation_probability": chance[i]} if chance else {}),
        }
        for i, mm in enumerate(amounts)
    ]


def _rest(report):
    return [line for line in report.splitlines() if line.startswith("Rest of today")][0]


def test_isolated_blip_at_or_above_threshold_is_kept():
    report = _MOD.build_report("today", NOW_DAY, {}, _amount_hours([0, 0, 0.5, 0, 0]), [], "°C", "mm")
    assert "rain" in _rest(report)


def test_two_small_wet_hours_are_not_isolated():
    report = _MOD.build_report("today", NOW_DAY, {}, _amount_hours([0, 0, 0.2, 0.2, 0, 0]), [], "°C", "mm")
    assert "rain" in _rest(report)


def test_blip_at_the_edge_is_kept():
    # No dry hour after it, so it may be the start of rain
    report = _MOD.build_report("today", NOW_DAY, {}, _amount_hours([0, 0, 0, 0.2]), [], "°C", "mm")
    assert "rain" in _rest(report)


def test_isolated_blip_is_dropped():
    report = _MOD.build_report("today", NOW_DAY, {}, _amount_hours([0, 0, 0.2, 0, 0]), [], "°C", "mm")
    assert _rest(report) == "Rest of today: cloudy."


def test_isolated_hour_with_a_chance_is_kept():
    report = _MOD.build_report(
        "today", NOW_DAY, {}, _amount_hours([0, 0, 0.2, 0, 0], chance=[0, 0, 60, 0, 0]), [], "°C", "mm"
    )
    assert "rain likely" in _rest(report)


def test_blip_at_a_period_edge_is_judged_by_real_neighbours():
    # 11 AM is the last hour of "Tomorrow morning"; noon after it is dry
    start = datetime(2026, 11, 29, 1, 0, tzinfo=TZ)
    amounts = [0] * 10 + [0.2] + [0] * 6
    hourly = [
        {"dt": start + timedelta(hours=i), "condition": "rainy" if mm else "cloudy", "temperature": 7, "precipitation": mm}
        for i, mm in enumerate(amounts)
    ]
    report = _MOD.build_report("today", NOW_NIGHT, {"condition": "cloudy", "temperature": 7}, hourly, [], "°C", "mm")
    assert "Tomorrow morning: cloudy." in report


def test_tonights_low_left_out_when_it_matches_now():
    start = NOW_NIGHT.replace(minute=0) + timedelta(hours=1)
    hourly = _hours(start, [("cloudy", 0, 7.2)] * 11)
    report = _MOD.build_report("today", NOW_NIGHT, {"condition": "cloudy", "temperature": 7.3}, hourly, [], "°C")
    assert report == "Now: 7 degrees, cloudy.\nTonight: cloudy.\nTomorrow morning: cloudy."


def test_flat_rest_of_day_range_left_out():
    start = NOW_DAY.replace(minute=0) + timedelta(hours=1)
    hourly = _hours(start, [("cloudy", 0, 7.4)] * 5)
    report = _MOD.build_report("today", NOW_DAY, {"condition": "cloudy", "temperature": 7}, hourly, [], "°C")
    assert "Temperatures" not in report
