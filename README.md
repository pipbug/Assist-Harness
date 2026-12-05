# OpenAssist for Home Assistant

OpenAssist is a Home Assistant conversation agent. It runs an MCP server on Home Assistant so the model discovers and controls entities with tools instead of receiving the whole entity list on every turn. It works with LM Studio, llama.cpp, Ollama, vLLM, OpenAI (and OpenAI-compatible services), Google Gemini, Anthropic Claude, and OpenRouter, and it can hand a turn to an OpenClaw or Hermes Agent gateway.

OpenAssist began as a fork of [mike-nott/mcp-assist](https://github.com/mike-nott/mcp-assist) (MIT).

Optional tools are modules. Add one by dropping a file into `custom_components/openassist/tools/`. The options flow picks it up with no edit to the loader, `const.py`, or `config_flow.py`.

## Features

- MCP tools for entity discovery, state, history, scripts, and automations, so a large home does not dump thousands of entities into the prompt
- Smart Entity Index: a pre-generated system structure index (~400-800 tokens) for context-aware queries
- Several profiles, each with its own model, system prompt, and choice of tools
- Optional tools you can add and remove while Home Assistant is running: Brave, DuckDuckGo, SearXNG, Read URL, Home Weather, memory, and external MCP servers
- More than one instance of the same tool when that is useful (two SearXNG servers, several external MCP servers), with a name prefix so their tools do not collide
- Per profile, choose which enabled tools that profile's agent sees. Built-in Home Assistant tools stay on
- Thinking control, multilingual prompts, and voice-oriented response cleanup
- Guards for small models: repeated tool calls are skipped, malformed entity IDs get a hint instead of an error, and the iteration cap ends with a short spoken reply

## Smart Entity Index

The Smart Entity Index is a lightweight (~400-800 tokens) snapshot of your Home Assistant system structure. The default system prompt includes it through the `{index}` placeholder, so the model can choose sensible queries without receiving a full entity dump. The index includes areas, domains, device classes, people, calendars, zones, automations, and scripts. For entities without a standardized `device_class` (for example from custom integrations), LLM gap-filling infers semantic categories from naming patterns. That keeps queries faster and more accurate, and uses about 95% fewer tokens than sending every entity.

**Enable Smart Entity Index** is a shared setting, on by default. It turns gap-filling on for every profile, because they all use the same MCP server.

## Requirements

- Home Assistant 2024.1 or newer
- One of:
  - Local: LM Studio, llama.cpp, Ollama, or vLLM
  - Cloud: OpenAI (or a compatible endpoint), Gemini, Claude, or OpenRouter
  - Agent gateway: OpenClaw or Hermes Agent
- Python 3.11+

## Installation

### HACS

Add `https://github.com/pipbug/OpenAssist` as a custom repository (category: Integration), install **OpenAssist**, and restart Home Assistant.

### Manual

Copy `custom_components/openassist` into your Home Assistant `custom_components` directory and restart.

The default MCP port is **8091**, so OpenAssist can run next to an existing MCP Assist install on 8090.

### Coming from Assist Harness

OpenAssist was previously named Assist Harness. The integration domain changed from `assist_harness` to `openassist`, and there is no migration: Home Assistant treats OpenAssist as a new integration. Remove the Assist Harness integration and its `custom_components/assist_harness` folder (both bind port 8091), install OpenAssist, and re-create your profiles and tools. OpenClaw profiles need to pair again.

## Configuration

1. **Settings → Devices & services → Add integration → OpenAssist**
2. If config entries for the old `mcp_assist` domain exist and OpenAssist has none yet, the first step offers to import them. Import copies the system entry and every profile (prompts, model, keys, memory settings). It does not modify or delete the MCP Assist entries.
3. Create a profile: name, server type, URL or API key, model, system prompt, and advanced settings.
4. Shared server settings (port, allowed IPs, entity index) apply to every profile. Changing the port needs a restart. Tools do not.

### System prompt

Each profile has one **System Prompt** field that holds both the persona and the tool instructions. The default is a short persona line followed by the tool instructions: reply style, tool-use rules, the device workflow, memory, search, weather, follow-ups, worked examples, then the index and per-turn context. It is written for small local models: short imperative rules, fixed fallback replies, and examples in the same format the model sees at runtime. Rules for optional tools (memory, search, weather) tell the model to skip them when the tool is not enabled. On a non-English Home Assistant, the persona line is replaced by an instruction to answer in that language.

These placeholders can appear anywhere in the prompt:

| Placeholder | Replaced with |
| --- | --- |
| `{index}` | The Smart Entity Index as compact JSON |
| `{response_mode}` | Follow-up and ending instructions for the profile's **Response Mode** |
| `{current_area}` | The area of the satellite that heard the request |
| `{time}` | The current time, in words |
| `{date}` | The current date, in words |

`{current_area}`, `{time}`, and `{date}` change every turn, so their values go in a short bracketed line at the start of the user message, and the placeholder in the system prompt points the model there. The system prompt stays identical between turns, which lets the server reuse its prompt cache. Remove a placeholder to leave that value out.

For OpenClaw profiles, the System Prompt is sent as extra context with each request; the gateway keeps its own model and prompt. Hermes profiles do not show the field.

### Tools

On the OpenAssist integration page, the system entry lists each tool as its own item. Each tool type has an **Add** button (Add Brave Search, Add SearXNG, Add external MCP server, and so on). Open an item to reconfigure it, or delete it from the same place. Adding, changing, or deleting a tool updates the MCP `tools/list` immediately. Home Assistant does not restart.

A tool that can be added more than once (two SearXNG servers, several external MCP servers) asks for a name and an optional tool-name prefix so the tools do not collide (`home` becomes `home_`).

Open a profile and choose **Tools**. The form has one section per tool, titled with that tool's display name (and its prefix when you have two of the same kind, such as two SearXNG servers). The first switch, **Enabled for this profile**, hides the tool from that profile only. A tool you add later stays on until you switch it off. The fields under the switch are that tool's settings. They are stored on the system entry and shared by every profile; a secret left blank keeps the value already stored. Below the tool sections, the same form has the shared MCP server fields (port, allowed IPs, Smart Entity Index, and max entities). Those apply to every profile. The port takes effect after a restart; the others apply immediately. One submit saves the switches and any settings that changed. Built-in Home Assistant tools such as `discover_entities` and `perform_action` are not in that list; they stay on.

### Built-in tool types

| Id | What it adds | Config |
| --- | --- | --- |
| `brave` | `search` via the Brave Search API | API key |
| `duckduckgo` | `search` via DuckDuckGo | none |
| `searxng` | `search` via your SearXNG server | URL. JSON output must be enabled (`search.formats` includes `json`) |
| `read_url` | `read_url` fetches a page and returns text. It is its own tool, not tied to search | none |
| `weather` | `get_weather` returns a short, spoken-ready forecast from one weather entity | Weather entity ID (default `weather.forecast_home`) |
| `memory` | `recall_memory` and `save_memory`, plus a background save of each finished turn | enable, URL, API key, user id |
| `external_mcp` | Proxies another MCP server's tools | URL, transport (`streamable_http` or `sse`), optional bearer token, optional extra headers, and the instance prefix |

An external server that is down is skipped: its tools are left off `tools/list` and the rest of the server keeps working. The next `tools/list` tries to reconnect.

Home Weather reads one weather entity with `weather.get_forecasts` (hourly and daily) and returns a few lines already in words, so the model has nothing to convert or work out. `get_weather` takes `day`: `today` (the current conditions and the rest of today; from 6 PM until 5 AM, tonight and tomorrow morning), `tomorrow`, or `week` (the next five days). Before 5 AM, `tomorrow` means the coming daytime, which is today's date, and the result names the weekday so the day is never in doubt. Past hours are dropped. Condition codes become plain words (`partlycloudy` is partly cloudy). The chance of precipitation becomes possible (20 to 49 percent), likely (50 to 79), or expected (80 and up), and below 20 percent it is left out. Providers that give only an amount, such as Met.no, get light, plain, or heavy rain from the millimetres instead (per hour: 0.1, 1, and 4 mm; per day: 1, 5, and 15 mm); inches are converted. Consecutive wet hours form one stretch named by its peak, so amounts that hover around a threshold do not split it. Rain or snow is decided from the temperature. Times are in words ("two in the afternoon"). Temperature ranges come from the hourly forecast, or from the daily entry when the hourly data does not cover that day; nothing is estimated. An entity that offers only one forecast type still works. Add one instance per location, each with its own prefix.

Memory talks to the self-hosted memory service (default `http://127.0.0.1:8890`; `X-API-Key`, `POST /search`, `POST /memories`). `save_memory` stores the fact as written (the service merges near-duplicates); the background turn save sends the turn's messages for fact extraction, and is skipped when `save_memory` already ran in that turn. An outage logs a warning and does not break the reply.

### Upgrading an OpenAssist entry

OpenAssist **0.21.3** stores tools as config subentries (config entry version 3). On startup, version 1 and version 2 entries are migrated in place:

- `search_provider: brave`, `duckduckgo`, or `searxng` becomes that search tool plus `read_url`. An old `enable_custom_tools: true` with no provider becomes Brave plus `read_url`. `none` adds neither.
- The Brave API key and SearXNG URL move onto those tools.
- Per-profile `mem0_enabled`, `mem0_url`, `mem0_api_key`, and `mem0_user_id` (from the Mem0 era) become one `memory` subentry on the system entry with `memory_*` keys and the same values, including a disabled switch. The retired Mem0 address `http://127.0.0.1:8888` becomes `http://127.0.0.1:8890`.
- Version 3.3 replaces an existing `mem0_memory` subentry with a `memory` one the same way, and keeps it disabled for profiles that had disabled it.
- Version 2 tool lists (the `tools` option) are moved into those same subentries.
- Profiles that still have a separate **Technical Instructions** field are merged on startup: System Prompt, a blank line, then Technical Instructions, saved as the new System Prompt. The old field is removed. Empty sections are dropped, and the old `brave_search` tool name becomes `search` in the merged text. The model receives the same text as before.

After migration, search names stay `search` and `read_url`, and memory names stay `recall_memory` and `save_memory`.

## Writing a tool

Create `custom_components/openassist/tools/<id>.py`. The registry imports every module in that folder that defines `TOOL` (names starting with `_` are ignored).

```python
from __future__ import annotations

import voluptuous as vol

from .base import Tool, apply_prefix, strip_prefix

class HelloTool(Tool):
    id = "hello"
    name = "Hello"
    description = "A tiny example tool."
    shared = True              # False stores config on each profile
    allow_multiple = True      # False allows one instance per owner
    secrets = frozenset({"token"})  # rendered as password fields
    config_schema = vol.Schema({
        vol.Optional("token", default=""): str,
        vol.Optional("greeting", default="Hello"): str,
    })

    async def async_setup(self, hass, instance) -> None:
        instance.runtime = {
            "token": instance.config.get("token") or "",
            "greeting": instance.config.get("greeting") or "Hello",
        }

    async def async_teardown(self, hass, instance) -> None:
        instance.runtime = None

    def definitions(self, hass, instance):
        return apply_prefix(instance, [{
            "name": "hello",
            "description": "Say hello.",
            "inputSchema": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        }])

    async def async_call(self, hass, instance, tool_name, arguments):
        name = strip_prefix(instance, tool_name)
        if name != "hello":
            raise ValueError(name)
        who = arguments.get("name") or "there"
        greeting = instance.runtime["greeting"]
        return {"content": [{"type": "text", "text": f"{greeting}, {who}."}]}

TOOL = HelloTool()
```

`async_setup` runs when the instance is added or its config changes. `async_teardown` runs on remove and on shutdown. If a tool's definitions come from the network, implement `async_definitions` instead of `definitions`. Return an empty list when the remote side is down; the registry calls it again on the next `tools/list`.

Restart Home Assistant once after you add the file so the module is imported. After that, add and remove instances from the Tools menu without another restart.

## Tool loop guards

Small local models sometimes loop on a tool or pass the wrong kind of value. The agent handles three cases:

- A tool call that repeats an earlier call in the same turn (same tool, same arguments, ignoring argument order and letter case) is not run. The model gets a note telling it to answer from the earlier result or say it could not find the answer. A deliberate repeat, such as toggling the same light twice in one request, is skipped too.
- `get_entity_details` and `perform_action` reject anything that is not an entity ID (a bare domain such as `weather`, or a name) with a hint to call `discover_entities` first, instead of raising inside Home Assistant.
- When a turn reaches **Max Tool Iterations**, the spoken reply is "Sorry, I couldn't work that out." The detail goes to the log. Voice setups rarely need more than 5 or 6.

## Exposing entities

The control tools only act on entities exposed to Assist.

1. **Settings → Voice assistants → Expose**
2. Expose the entities this profile should control

## Memory service

`memory-service/` holds the self-hosted service behind the `memory` tool: a FastAPI app with Postgres and
pgvector that stores memories, extracts facts from finished turns, merges near-duplicates, and has a
phone-friendly web UI for editing memories, categories and tags. It runs outside Home Assistant (Docker); see
[memory-service/README.md](memory-service/README.md). Point the Memory tool's URL and API key at it.

## Development

```bash
python -m compileall custom_components/openassist tests
python -m pytest
```

Tests use `pytest-homeassistant-custom-component`.

## License

MIT. Copyright (c) 2025 Mike Nott. Copyright (c) 2026 Kira. See [LICENSE](LICENSE).
