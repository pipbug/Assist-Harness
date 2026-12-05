"""Unit tests for repeated tool call detection.

The helpers are loaded from the file so these tests do not need Home Assistant.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_MODULE = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "openassist"
    / "tool_repeat.py"
)
_SPEC = importlib.util.spec_from_file_location("tool_repeat", _MODULE)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MOD)

call_signature = _MOD.call_signature


def test_same_call_same_signature():
    a = call_signature("get_weather_forecast", {})
    b = call_signature("get_weather_forecast", {})
    assert a == b


def test_argument_order_ignored():
    a = call_signature("discover_entities", {"domain": "light", "name_contains": "lamp"})
    b = call_signature("discover_entities", {"name_contains": "lamp", "domain": "light"})
    assert a == b


def test_case_and_whitespace_ignored():
    a = call_signature("search", {"query": "Victoria weather tomorrow"})
    b = call_signature("search", {"query": "  victoria WEATHER tomorrow "})
    assert a == b


def test_nested_arguments_normalized():
    a = call_signature("perform_action", {"target": {"entity_id": ["Light.Desk"]}})
    b = call_signature("perform_action", {"target": {"entity_id": ["light.desk"]}})
    assert a == b


def test_different_arguments_differ():
    a = call_signature("perform_action", {"domain": "light", "action": "turn_on"})
    b = call_signature("perform_action", {"domain": "light", "action": "turn_off"})
    assert a != b


def test_different_tools_differ():
    assert call_signature("search", {"query": "x"}) != call_signature("read_url", {"query": "x"})


def test_none_arguments_match_empty():
    assert call_signature("get_index", None) == call_signature("get_index", {})


def test_non_json_values_do_not_raise():
    call_signature("run_script", {"variables": {"when": object()}})


def test_replies_are_speakable():
    # The give-up reply is spoken by TTS, so it must not mention settings or limits
    assert "Advanced Settings" not in _MOD.MAX_ITERATIONS_REPLY
    assert _MOD.MAX_ITERATIONS_REPLY.endswith(".")
