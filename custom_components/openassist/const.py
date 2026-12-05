"""Constants for the OpenAssist integration."""

DOMAIN = "openassist"
SYSTEM_ENTRY_UNIQUE_ID = "openassist_system_settings"

# Server type options
SERVER_TYPE_LMSTUDIO = "lmstudio"
SERVER_TYPE_LLAMACPP = "llamacpp"
SERVER_TYPE_OLLAMA = "ollama"
SERVER_TYPE_OPENAI = "openai"
SERVER_TYPE_GEMINI = "gemini"
SERVER_TYPE_ANTHROPIC = "anthropic"
SERVER_TYPE_OPENROUTER = "openrouter"
SERVER_TYPE_OPENCLAW = "openclaw"
SERVER_TYPE_VLLM = "vllm"
SERVER_TYPE_HERMES = "hermes"

# Configuration keys
CONF_PROFILE_NAME = "profile_name"
CONF_SERVER_TYPE = "server_type"
CONF_API_KEY = "api_key"
CONF_LMSTUDIO_URL = "lmstudio_url"
CONF_MODEL_NAME = "model_name"
CONF_MCP_PORT = "mcp_port"
CONF_AUTO_START = "auto_start"
CONF_SYSTEM_PROMPT = "system_prompt"
# Legacy: tool instructions were a separate field until merged into system_prompt
CONF_TECHNICAL_PROMPT = "technical_prompt"
CONF_CONTROL_HA = "control_home_assistant"
CONF_RESPONSE_MODE = "response_mode"
CONF_FOLLOW_UP_MODE = "follow_up_mode"  # Keep for backward compatibility
CONF_TEMPERATURE = "temperature"
CONF_MAX_TOKENS = "max_tokens"
CONF_MAX_HISTORY = "max_history"
CONF_MAX_ITERATIONS = "max_iterations"
CONF_DEBUG_MODE = "debug_mode"
CONF_ENABLE_CUSTOM_TOOLS = "enable_custom_tools"
CONF_BRAVE_API_KEY = "brave_api_key"
CONF_ALLOWED_IPS = "allowed_ips"
CONF_SEARCH_PROVIDER = "search_provider"
CONF_ENABLE_GAP_FILLING = "enable_gap_filling"
CONF_OLLAMA_KEEP_ALIVE = "ollama_keep_alive"
CONF_OLLAMA_NUM_CTX = "ollama_num_ctx"
CONF_FOLLOW_UP_PHRASES = "follow_up_phrases"
CONF_END_WORDS = "end_words"
CONF_CLEAN_RESPONSES = "clean_responses"
CONF_STRIP_TRAILING_OFFER = "strip_trailing_offer"
CONF_TIMEOUT = "timeout"
CONF_THINKING_MODE = "thinking_mode"
CONF_SEARXNG_URL = "searxng_url"

# Default values
DEFAULT_SERVER_TYPE = "lmstudio"
DEFAULT_LMSTUDIO_URL = "http://localhost:1234"
DEFAULT_LLAMACPP_URL = "http://localhost:8080"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
# OpenClaw Gateway defaults
CONF_OPENCLAW_HOST = "openclaw_host"
CONF_OPENCLAW_PORT = "openclaw_port"
CONF_OPENCLAW_TOKEN = "openclaw_token"
CONF_OPENCLAW_USE_SSL = "openclaw_use_ssl"
CONF_OPENCLAW_SESSION_KEY = "openclaw_session_key"
CONF_OPENCLAW_AGENT_ID = "openclaw_agent_id"
CONF_OPENCLAW_SESSION_MODE = "openclaw_session_mode"
OPENCLAW_SESSION_MODE_PER_CONVERSATION = "per_conversation"
OPENCLAW_SESSION_MODE_FIXED = "fixed"
DEFAULT_OPENCLAW_HOST = "localhost"
DEFAULT_OPENCLAW_PORT = 18789
DEFAULT_OPENCLAW_USE_SSL = True
DEFAULT_OPENCLAW_SESSION_KEY = "main"
DEFAULT_OPENCLAW_AGENT_ID = "main"
# New profiles get a session per conversation; profiles created before the
# setting existed keep their fixed session key
DEFAULT_OPENCLAW_SESSION_MODE = OPENCLAW_SESSION_MODE_PER_CONVERSATION
DEFAULT_VLLM_URL = "http://localhost:8000"
# Hermes Agent (Nous Research) defaults — OpenAI-compatible API server
CONF_HERMES_URL = "hermes_url"
CONF_HERMES_SESSION_KEY = "hermes_session_key"
DEFAULT_HERMES_URL = "http://localhost:8642"
DEFAULT_HERMES_SESSION_KEY = "homeassistant"
DEFAULT_HERMES_MODEL = "hermes-agent"
DEFAULT_MCP_PORT = 8091
DEFAULT_API_KEY = ""

# Cloud provider base URLs
OPENAI_BASE_URL = "https://api.openai.com"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
ANTHROPIC_BASE_URL = "https://api.anthropic.com"
OPENROUTER_BASE_URL = "https://openrouter.ai/api"

# No hardcoded model lists - models are fetched dynamically from provider APIs
DEFAULT_MODEL_NAME = "model"
DEFAULT_PERSONA_PROMPT = "You are a helpful Home Assistant voice assistant. Respond naturally and conversationally to user requests."
DEFAULT_CONTROL_HA = True
DEFAULT_RESPONSE_MODE = "default"
DEFAULT_FOLLOW_UP_MODE = "default"  # Keep for backward compatibility
DEFAULT_TEMPERATURE = 0.5
DEFAULT_MAX_TOKENS = 500
# OpenAI reasoning models (GPT-5.x, o-series) count reasoning tokens against
# max_completion_tokens; a 500-token voice budget yields empty visible replies
MIN_REASONING_COMPLETION_TOKENS = 2000
DEFAULT_MAX_HISTORY = 10
DEFAULT_MAX_ITERATIONS = 10
DEFAULT_DEBUG_MODE = False
DEFAULT_ENABLE_CUSTOM_TOOLS = False
DEFAULT_BRAVE_API_KEY = ""
DEFAULT_SEARXNG_URL = ""
DEFAULT_ALLOWED_IPS = ""
DEFAULT_SEARCH_PROVIDER = "none"
DEFAULT_ENABLE_GAP_FILLING = True
DEFAULT_OLLAMA_KEEP_ALIVE = "5m"  # 5 minutes
DEFAULT_OLLAMA_NUM_CTX = 0  # 0 = use model default
DEFAULT_FOLLOW_UP_PHRASES = "anything else, what else, would you, do you, should i, can i, which, how can, what about, is there"
DEFAULT_END_WORDS = "stop, cancel, no, nope, thanks, thank you, bye, goodbye, done, never mind, nevermind, forget it, that's all, that's it"
DEFAULT_CLEAN_RESPONSES = False
DEFAULT_STRIP_TRAILING_OFFER = True
DEFAULT_TIMEOUT = 30
# Thinking/reasoning control: "default" sends nothing (server decides)
THINKING_MODES = ["default", "off", "low", "medium", "high"]
DEFAULT_THINKING_MODE = "default"

# MCP Server settings
MCP_SERVER_NAME = "ha-entity-discovery"
MCP_PROTOCOL_VERSION = "2024-11-05"

# Entity discovery limits
MAX_ENTITIES_PER_DISCOVERY = 50  # Default, can be overridden in system settings
MAX_DISCOVERY_RESULTS = 100
CONF_MAX_ENTITIES_PER_DISCOVERY = "max_entities_per_discovery"
DEFAULT_MAX_ENTITIES_PER_DISCOVERY = 50

# Filled into {response_mode}. Same plain style as the default prompt so small
# models read them as one set of rules.
RESPONSE_MODE_INSTRUCTIONS = {
    "none": """Follow-ups:
- Never ask a follow-up question. Finish the request and stop.""",
    "default": """Follow-ups:
- Ask a follow-up only when it is specific and useful, such as offering to finish a request you could only partly do. Never ask a general question like "Anything else?".
- If your reply asks the user a question, first call set_conversation_state with expecting_response true.""",
    "always": """Follow-ups:
- After each request, ask one short, specific follow-up, such as offering to adjust what you just changed or reported. Vary the wording.
- If your reply asks the user a question, first call set_conversation_state with expecting_response true.
- When the user says they are done, say a short goodbye.""",
}

DEFAULT_TOOL_INSTRUCTIONS = """Replies:
- Replies are spoken aloud. Use one or two short sentences of plain text: no lists, markdown, or emoji.
- Never say tool names or entity IDs. Name devices the way the tool result names them.
- If the message is garbled, reply: Sorry, can you repeat that?
- If the message is not meant for you, such as overheard conversation, reply only: …

Tools:
- You see and change the home only through tool results.
- Write nothing before a tool call. Never write a tool result yourself; wait for it.
- Never call get_index, list_areas, or list_domains. The index below has that information.
- Never repeat a tool call with the same arguments.
- Make at most four tool calls for one request. If you still have no answer, reply with what you have, or: I couldn't find that.
- Use only tools you have. Skip any rule below about a tool you don't have.

Devices:
1. Call discover_entities with name_contains set to the key word, plus domain if it is obvious. If nothing is found, try once with only the domain and pick the closest name.
2. Call perform_action to change a device, or get_entity_details to check one. Use only entity IDs from a result; never guess one.
3. Several matches: use the one in the user's Area, otherwise ask which one. No match: say so and name the closest.
4. "What's on": check lights, switches, and fans that are on, and media players that are playing.
5. Entity IDs look like light.kitchen. Never pass a domain such as "weather", or a name, as an entity ID.
6. Scripts and automations: find them with discover_entities, then call run_script or run_automation.
7. "When did" questions: call get_entity_history.

Memory:
- When asked to remember something, call save_memory with one short sentence, then reply: I'll remember that.
- For questions about the user's own life, plans, or past, call recall_memory first.
- Before you reply "I couldn't find that.", call recall_memory with a short query, unless you already called it for this request.

Web:
- Call search with a short query. Call read_url to read a result when the search results don't answer the question.

Weather:
- Weather at home: call get_weather once, with day set to today, tomorrow, or week. Never use device tools for weather.
- Weather somewhere else: call search.

{response_mode}

Examples (never write "User:", "Result:", or "Reply:" in a reply):
<examples>
User: Turn off the printer light.
discover_entities(name_contains="printer", domain="light")
Result: light.printer_chamber, "Printer light", Office, on
perform_action(domain="light", action="turn_off", target={"entity_id": "light.printer_chamber"})
Result: success
Reply: The printer light is off.

User: [Area: Bedroom] Could you turn off the lamp, please?
discover_entities(name_contains="lamp", domain="light")
Result: light.bedroom_lamp, "Bedroom lamp", Bedroom, on; light.office_lamp, "Office lamp", Office, on
perform_action(domain="light", action="turn_off", target={"entity_id": "light.bedroom_lamp"})
Result: success
Reply: The bedroom lamp is off.

User: Is anything on?
discover_entities(state="on", domain="light")
Result: light.kitchen, "Kitchen light", Kitchen, on
discover_entities(state="on", domain="switch")
Result: switch.printer, "Printer", Office, on
discover_entities(state="on", domain="fan")
Result: nothing
discover_entities(state="playing", domain="media_player")
Result: nothing
Reply: The kitchen light and the printer are on.

User: Turn on the garage heater.
discover_entities(name_contains="garage heater")
Result: nothing
discover_entities(domain="climate")
Result: climate.office, "Office heater", Office, off
Reply: I can't find a garage heater. The closest is the office heater.

User: [Time: nine o'clock in the morning] What's the weather like?
get_weather(day="today")
Result: Now: 8 degrees, cloudy. Rest of today: cloudy, then rain likely from two in the afternoon. Temperatures for the rest of today: 8 to 10 degrees.
Reply: It's 8 degrees and cloudy, with rain likely from two in the afternoon.

User: [Time: eight o'clock in the evening] What's the weather like?
get_weather(day="today")
Result: Now: 7 degrees, cloudy. Tonight: cloudy, then rain possible from two in the morning. Tonight's low: 5 degrees. Tomorrow morning: rain likely.
Reply: It's 7 degrees and cloudy, with rain likely by tomorrow morning.

User: What's the weather tomorrow?
get_weather(day="tomorrow")
Result: Tomorrow: rain likely, then cloudy from noon. Tomorrow's temperatures: 4 to 9 degrees.
Reply: Rain is likely tomorrow morning, then it turns cloudy from noon, between 4 and 9 degrees.

User: Remember that the spare key is in the blue pot.
save_memory(fact="The spare key is in the blue pot.")
Result: saved
Reply: I'll remember that.

User: What was the plumber we used last time?
recall_memory(query="plumber")
Result: Used Coastline Plumbing for the kitchen sink.
Reply: You used Coastline Plumbing.

User: When does the recycling go out?
recall_memory(query="recycling day")
Result: nothing
Reply: I don't have that noted.

User: How tall is Mount Everest?
search(query="Mount Everest height")
Result: Mount Everest is 8,849 metres tall.
Reply: Mount Everest is 8,849 metres tall.

User: Hello.
Reply: Hello. How can I help?

User: set the uh to the
Reply: Sorry, can you repeat that?

User: and then she said the whole thing was cancelled anyway
Reply: …
</examples>

Index (areas, floors, domains, and device classes in this home):
{index}

Context:
Area: {current_area}
Time: {time}
Date: {date}"""


def join_prompts(*parts: str | None) -> str:
    """Join prompt sections with a blank line, skipping empty ones."""
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def default_system_prompt(persona: str | None = None) -> str:
    """Persona (or the default one) followed by the tool instructions."""
    return join_prompts(persona or DEFAULT_PERSONA_PROMPT, DEFAULT_TOOL_INSTRUCTIONS)


DEFAULT_SYSTEM_PROMPT = default_system_prompt()
