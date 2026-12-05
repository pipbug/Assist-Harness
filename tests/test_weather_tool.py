"""The get_weather tool against a fake weather entity."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util

from custom_components.openassist.tools.base import ToolInstance
from custom_components.openassist.tools.weather import TOOL

ENTITY = "weather.forecast_home"


def _instance(prefix: str = "") -> ToolInstance:
    return ToolInstance(
        instance_id="weather",
        type_id="weather",
        prefix=prefix,
        config={"entity_id": ENTITY},
        entry_id="system",
        shared=True,
    )


async def _setup(hass, hourly, daily, calls=None):
    hass.states.async_set(
        ENTITY, "cloudy", {"temperature": 7.4, "temperature_unit": "°C"}
    )

    async def get_forecasts(call):
        if calls is not None:
            calls.append(call.data["type"])
        kind = call.data["type"]
        if kind == "daily" and daily is None:
            raise ValueError("daily not supported")
        return {ENTITY: {"forecast": hourly if kind == "hourly" else daily}}

    hass.services.async_register(
        "weather", "get_forecasts", get_forecasts, supports_response=SupportsResponse.ONLY
    )
    instance = _instance()
    await TOOL.async_setup(hass, instance)
    return instance


def _hourly(start, items):
    return [
        {
            "datetime": (start + timedelta(hours=i)).isoformat(),
            "condition": c,
            "precipitation_probability": p,
            "temperature": t,
        }
        for i, (c, p, t) in enumerate(items)
    ]


async def test_definition_has_day_enum(hass):
    instance = _instance()
    await TOOL.async_setup(hass, instance)
    (definition,) = TOOL.definitions(hass, instance)
    assert definition["name"] == "get_weather"
    assert definition["inputSchema"]["properties"]["day"]["enum"] == ["today", "tomorrow", "week"]


async def test_tomorrow_reads_hourly_and_survives_missing_daily(hass):
    # Same pattern every day, so the result does not depend on the hour the test runs
    midnight = dt_util.now().replace(hour=0, minute=0, second=0, microsecond=0)
    items = []
    for i in range(72):
        hour = i % 24
        if hour < 6:
            items.append(("cloudy", 0, 4))
        elif hour < 12:
            items.append(("rainy", 70, 6))
        else:
            items.append(("cloudy", 0, 9))
    hourly = _hourly(midnight, items)
    calls: list[str] = []
    instance = await _setup(hass, hourly, None, calls)

    result = await TOOL.async_call(hass, instance, "get_weather", {"day": "tomorrow"})
    text = result["content"][0]["text"]

    assert calls == ["hourly", "daily"]
    assert text.startswith("Tomorrow, ")
    assert ": rain likely, then cloudy from noon." in text.splitlines()[0]
    assert "Tomorrow's temperatures: 4 to 9 degrees." in text


async def test_unavailable_entity(hass):
    hass.states.async_set(ENTITY, "unavailable", {})
    instance = _instance()
    await TOOL.async_setup(hass, instance)
    result = await TOOL.async_call(hass, instance, "get_weather", {})
    assert result["content"][0]["text"] == "No forecast is available."


async def test_daily_stamped_midnight_utc_keeps_its_utc_date(hass):
    # 2026-11-30T00:00Z is the evening of the 29th in Vancouver, but means the 30th
    from custom_components.openassist.tools.weather import _daily_date

    assert str(_daily_date("2026-11-30T00:00:00+00:00")) == "2026-11-30"
