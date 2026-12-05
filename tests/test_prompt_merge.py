"""Legacy Technical Instructions fold into the single System Prompt field."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.openassist import (
    _merge_technical_prompt,
    _migrate_brave_search_tool_name,
)
from custom_components.openassist.const import (
    CONF_SYSTEM_PROMPT,
    CONF_TECHNICAL_PROMPT,
    DEFAULT_PERSONA_PROMPT,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TOOL_INSTRUCTIONS,
    DOMAIN,
    default_system_prompt,
)


def _profile(hass, data: dict, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="openassist_ollama_kestrel",
        title="Ollama - Kestrel",
        data={"profile_name": "Kestrel", "server_type": "ollama", **data},
        options=options or {},
        version=3,
    )
    entry.add_to_hass(hass)
    return entry


async def test_options_override_data_and_legacy_key_is_removed(hass):
    entry = _profile(
        hass,
        {CONF_SYSTEM_PROMPT: "old persona", CONF_TECHNICAL_PROMPT: "old tools"},
        {CONF_SYSTEM_PROMPT: "persona", CONF_TECHNICAL_PROMPT: "tools {index}"},
    )
    _merge_technical_prompt(hass, entry)
    assert entry.options[CONF_SYSTEM_PROMPT] == "persona\n\ntools {index}"
    assert CONF_TECHNICAL_PROMPT not in entry.options
    assert CONF_TECHNICAL_PROMPT not in entry.data


async def test_merge_runs_once(hass):
    entry = _profile(hass, {CONF_SYSTEM_PROMPT: "p", CONF_TECHNICAL_PROMPT: "t"})
    _merge_technical_prompt(hass, entry)
    _merge_technical_prompt(hass, entry)
    assert entry.options[CONF_SYSTEM_PROMPT] == "p\n\nt"


async def test_empty_sections_are_skipped(hass):
    # OpenClaw/Hermes profiles stored an empty technical prompt
    entry = _profile(hass, {CONF_SYSTEM_PROMPT: "persona", CONF_TECHNICAL_PROMPT: ""})
    _merge_technical_prompt(hass, entry)
    assert entry.options[CONF_SYSTEM_PROMPT] == "persona"


async def test_missing_system_prompt_uses_old_persona_default(hass):
    entry = _profile(hass, {CONF_TECHNICAL_PROMPT: DEFAULT_TOOL_INSTRUCTIONS})
    _merge_technical_prompt(hass, entry)
    assert entry.options[CONF_SYSTEM_PROMPT] == DEFAULT_SYSTEM_PROMPT


async def test_brave_rename_applies_to_merged_prompt(hass):
    entry = _profile(
        hass, {CONF_SYSTEM_PROMPT: "p", CONF_TECHNICAL_PROMPT: "use brave_search"}
    )
    _merge_technical_prompt(hass, entry)
    _migrate_brave_search_tool_name(hass, entry)
    assert entry.options[CONF_SYSTEM_PROMPT] == "p\n\nuse search"


def test_default_prompt_is_persona_then_tools():
    assert DEFAULT_SYSTEM_PROMPT.startswith(DEFAULT_PERSONA_PROMPT + "\n\n")
    assert DEFAULT_SYSTEM_PROMPT.endswith(DEFAULT_TOOL_INSTRUCTIONS.strip())
    assert default_system_prompt("Antworte auf Deutsch.").startswith("Antworte auf Deutsch.\n\n")
    assert default_system_prompt("") == DEFAULT_SYSTEM_PROMPT
