"""Home weather tool: a short, spoken-ready forecast from one weather entity.

The model gets plain lines ("Rest of today: cloudy, then rain likely from two
in the afternoon.") instead of the raw forecast list, so it has nothing to
convert, round, or invent. See weather_format.py for the wording.
"""

from __future__ import annotations

import logging
from datetime import timezone
from typing import Any

import voluptuous as vol
from homeassistant.util import dt as dt_util

from ..weather_format import DAYS, build_report
from .base import Tool, ToolInstance, apply_prefix, strip_prefix

_LOGGER = logging.getLogger(__name__)

DEFAULT_ENTITY_ID = "weather.forecast_home"
TOOL_NAME = "get_weather"


def _text(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}]}


def _daily_date(raw: Any):
    """Local date of a daily entry.

    Some providers stamp a day at 00:00 UTC, which is the previous evening in
    the Americas; that stamp means the UTC date, not the local one.
    """
    parsed = dt_util.parse_datetime(str(raw)) if raw else None
    if parsed is None:
        return None
    if parsed.tzinfo is not None:
        utc = parsed.astimezone(timezone.utc)
        if (utc.hour, utc.minute, utc.second) == (0, 0, 0):
            return utc.date()
    return dt_util.as_local(parsed).date()


async def _forecast(hass, entity_id: str, kind: str) -> list[dict[str, Any]]:
    """One forecast type; an entity that lacks it contributes nothing."""
    try:
        response = await hass.services.async_call(
            "weather",
            "get_forecasts",
            {"entity_id": entity_id, "type": kind},
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # unsupported type, provider down
        _LOGGER.debug("No %s forecast from %s: %s", kind, entity_id, err)
        return []
    data = (response or {}).get(entity_id) or {}
    return list(data.get("forecast") or [])


class _Registered(Tool):

    id = "weather"
    name = "Home Weather"
    description = "A short, spoken-ready forecast for home from one weather entity."
    shared = True
    allow_multiple = True
    secrets = frozenset()
    config_schema = vol.Schema({vol.Required("entity_id", default=DEFAULT_ENTITY_ID): str})

    async def async_setup(self, hass, instance: ToolInstance) -> None:
        entity_id = str(instance.config.get("entity_id") or DEFAULT_ENTITY_ID).strip()
        instance.runtime = {"entity_id": entity_id}

    async def async_teardown(self, hass, instance: ToolInstance) -> None:
        instance.runtime = None

    def definitions(self, hass, instance: ToolInstance):
        return apply_prefix(
            instance,
            [
                {
                    "name": TOOL_NAME,
                    "description": (
                        "Weather at home. Use for every weather question about home. "
                        "day is today (now and the rest of today, or tonight in the evening), "
                        "tomorrow, or week (the next five days). "
                        "The result is already in words; answer from it."
                    ),
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "day": {
                                "type": "string",
                                "enum": list(DAYS),
                                "description": "today, tomorrow, or week. Default today.",
                            }
                        },
                        "required": [],
                        "additionalProperties": False,
                    },
                }
            ],
        )

    async def async_call(self, hass, instance, tool_name, arguments):
        if strip_prefix(instance, tool_name) != TOOL_NAME:
            raise ValueError(tool_name)

        day = str((arguments or {}).get("day") or "today").strip().lower()
        if day not in DAYS:
            day = "today"

        entity_id = (instance.runtime or {}).get("entity_id") or DEFAULT_ENTITY_ID
        state = hass.states.get(entity_id)
        if state is None or state.state in ("unavailable", "unknown"):
            return _text("No forecast is available.")

        hourly_raw = await _forecast(hass, entity_id, "hourly")
        daily_raw = await _forecast(hass, entity_id, "daily")

        hourly = []
        for entry in hourly_raw:
            parsed = dt_util.parse_datetime(str(entry.get("datetime") or ""))
            if parsed is not None:
                hourly.append({**entry, "dt": dt_util.as_local(parsed)})
        daily = []
        for entry in daily_raw:
            local_date = _daily_date(entry.get("datetime"))
            if local_date is not None:
                daily.append({**entry, "date": local_date})

        current = {
            "condition": state.state,
            "temperature": state.attributes.get("temperature"),
        }
        text = build_report(
            day,
            dt_util.now(),
            current,
            hourly,
            daily,
            unit=state.attributes.get("temperature_unit"),
            precip_unit=state.attributes.get("precipitation_unit"),
        )
        return _text(text)


TOOL = _Registered()
