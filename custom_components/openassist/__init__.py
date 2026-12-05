"""The OpenAssist integration."""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.components import conversation
from homeassistant.exceptions import ConfigEntryNotReady

from .const import (
    DOMAIN,
    SYSTEM_ENTRY_UNIQUE_ID,
    CONF_MCP_PORT,
    DEFAULT_MCP_PORT,
    CONF_SYSTEM_PROMPT,
    CONF_TECHNICAL_PROMPT,
    DEFAULT_PERSONA_PROMPT,
    DEFAULT_TOOL_INSTRUCTIONS,
    join_prompts,
    CONF_PROFILE_NAME,
    CONF_ALLOWED_IPS,
    CONF_ENABLE_GAP_FILLING,
    CONF_SERVER_TYPE,
    CONF_TIMEOUT,
    DEFAULT_ALLOWED_IPS,
    DEFAULT_ENABLE_GAP_FILLING,
    DEFAULT_TIMEOUT,
    SERVER_TYPE_OPENCLAW,
    CONF_OPENCLAW_HOST,
    CONF_OPENCLAW_PORT,
    CONF_OPENCLAW_TOKEN,
    CONF_OPENCLAW_USE_SSL,
)
from .mcp_server import MCPServer
from .index_manager import IndexManager

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.CONVERSATION]


def _merge_technical_prompt(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """One-time migration: fold the old Technical Instructions field into System Prompt.

    Runs only while the legacy key is still stored, so it is idempotent.
    """
    data = dict(entry.data)
    options = dict(entry.options)
    if CONF_TECHNICAL_PROMPT not in data and CONF_TECHNICAL_PROMPT not in options:
        return

    # Same precedence the agent used: options, then data, then the old defaults
    system_prompt = options.get(
        CONF_SYSTEM_PROMPT, data.get(CONF_SYSTEM_PROMPT, DEFAULT_PERSONA_PROMPT)
    )
    technical_prompt = options.get(
        CONF_TECHNICAL_PROMPT, data.get(CONF_TECHNICAL_PROMPT, DEFAULT_TOOL_INSTRUCTIONS)
    )
    data.pop(CONF_TECHNICAL_PROMPT, None)
    options.pop(CONF_TECHNICAL_PROMPT, None)
    options[CONF_SYSTEM_PROMPT] = join_prompts(system_prompt, technical_prompt)
    hass.config_entries.async_update_entry(entry, data=data, options=options)

    _LOGGER.info(
        "Profile '%s': Merged Technical Instructions into System Prompt",
        entry.data.get(CONF_PROFILE_NAME, "Default"),
    )


def _migrate_brave_search_tool_name(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """One-time migration: Replace 'brave_search' with 'search' in the System Prompt."""
    options = entry.options
    system_prompt = options.get(CONF_SYSTEM_PROMPT, entry.data.get(CONF_SYSTEM_PROMPT, ""))

    if "brave_search" in system_prompt:
        updated_prompt = system_prompt.replace("brave_search", "search")
        new_options = {**options, CONF_SYSTEM_PROMPT: updated_prompt}
        hass.config_entries.async_update_entry(entry, options=new_options)

        _LOGGER.info(
            "Profile '%s': Migrated System Prompt from 'brave_search' to 'search'",
            entry.data.get(CONF_PROFILE_NAME, "Default")
        )


def get_system_entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Get the system config entry that stores shared MCP settings."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
            return entry
    return None


async def ensure_system_entry(hass: HomeAssistant) -> ConfigEntry:
    """Ensure system entry exists, create from first profile if not (self-healing)."""
    system_entry = get_system_entry(hass)

    if system_entry is None:
        _LOGGER.info("System entry not found, creating from first profile's settings (self-healing)")

        # Find first profile entry to copy shared settings from
        first_profile = None
        for entry in hass.config_entries.async_entries(DOMAIN):
            # Skip if this IS the system entry (shouldn't happen but be safe)
            if entry.unique_id != SYSTEM_ENTRY_UNIQUE_ID:
                first_profile = entry
                break

        pending_tools: list = []
        # Extract shared settings from first profile (with fallback to defaults)
        if first_profile:
            _LOGGER.info("Copying shared settings from profile: %s",
                        first_profile.data.get(CONF_PROFILE_NAME, "Unknown"))
            from .migration import migrate_mapping
            from .tool_flow import attach_subentries, subentries_for_tools
            from .tools.registry import CONF_TOOLS, async_ensure_tool_types

            await async_ensure_tool_types(hass)
            # Re-run the legacy conversion on a copy so a profile that still
            # holds search settings (no system entry yet) contributes its tools.
            _data, migrated_options = migrate_mapping(
                first_profile.data, first_profile.options, convert_search=True
            )
            pending_tools = list(migrated_options.get(CONF_TOOLS) or [])
            port = first_profile.options.get(
                CONF_MCP_PORT,
                first_profile.data.get(CONF_MCP_PORT, DEFAULT_MCP_PORT),
            )
            if port == 8090:
                port = DEFAULT_MCP_PORT
            shared_settings = {
                CONF_MCP_PORT: port,
                CONF_ALLOWED_IPS: first_profile.options.get(
                    CONF_ALLOWED_IPS,
                    first_profile.data.get(CONF_ALLOWED_IPS, DEFAULT_ALLOWED_IPS)
                ),
                CONF_ENABLE_GAP_FILLING: first_profile.options.get(
                    CONF_ENABLE_GAP_FILLING,
                    first_profile.data.get(CONF_ENABLE_GAP_FILLING, DEFAULT_ENABLE_GAP_FILLING)
                ),
            }
        else:
            # No profiles exist yet (shouldn't happen in normal flow), use defaults
            _LOGGER.info("No existing profiles found, using default shared settings")
            shared_settings = {
                CONF_MCP_PORT: DEFAULT_MCP_PORT,
                CONF_ALLOWED_IPS: DEFAULT_ALLOWED_IPS,
                CONF_ENABLE_GAP_FILLING: DEFAULT_ENABLE_GAP_FILLING,
            }

        # Create system entry with extracted/default settings
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "system"},
            data=shared_settings
        )

        # Get the created entry
        system_entry = get_system_entry(hass)

        if system_entry is None:
            raise ConfigEntryNotReady("Failed to create system entry")

        if pending_tools:
            attach_subentries(hass, system_entry, subentries_for_tools(pending_tools))

        _LOGGER.info(
            "✅ System entry created successfully with settings: mcp_port=%s, tools=%s",
            shared_settings.get(CONF_MCP_PORT),
            len(system_entry.subentries),
        )

    return system_entry


async def _async_release_mcp_server(hass: HomeAssistant) -> None:
    """Decrement the shared MCP server refcount, stopping it at zero.

    Serialized with server_init_lock so a concurrent profile setup cannot
    race the shutdown and hit address-in-use when restarting the server.
    """
    domain_data = hass.data.get(DOMAIN, {})
    lock = domain_data.get("server_init_lock")
    if lock is None or "mcp_refcount" not in domain_data:
        return

    async with lock:
        if "mcp_refcount" not in domain_data:
            return

        domain_data["mcp_refcount"] -= 1
        refcount = domain_data["mcp_refcount"]
        _LOGGER.debug("MCP server refcount after release: %d", refcount)

        if refcount <= 0:
            _LOGGER.info(
                "Last profile released - stopping shared MCP server and index manager"
            )
            mcp_server = domain_data.pop("shared_mcp_server", None)
            if mcp_server:
                await mcp_server.stop()
            index_manager = domain_data.pop("index_manager", None)
            if index_manager:
                await index_manager.async_stop()
            domain_data.pop("mcp_port", None)
            domain_data.pop("mcp_refcount", None)
        else:
            _LOGGER.info("Shared MCP server still in use by %d profile(s)", refcount)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up OpenAssist from a config entry."""
    # Skip setup for system entry (it only stores config, doesn't create entities)
    if entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
        from .tools.registry import async_ensure_tool_types

        await async_ensure_tool_types(hass)
        entry.async_on_unload(entry.add_update_listener(async_update_options))
        _LOGGER.debug("System entry ready")
        return True

    profile_name = entry.data.get("profile_name", "Default")
    _LOGGER.info("Setting up OpenAssist integration - Profile: %s", profile_name)

    # Fold legacy Technical Instructions into System Prompt, then fix the
    # legacy "brave_search" tool name in the result
    _merge_technical_prompt(hass, entry)
    _migrate_brave_search_tool_name(hass, entry)

    hass.data.setdefault(DOMAIN, {})

    # Ensure system entry exists (creates with defaults if not)
    await ensure_system_entry(hass)

    # Create lock for server initialization if it doesn't exist
    if "server_init_lock" not in hass.data[DOMAIN]:
        hass.data[DOMAIN]["server_init_lock"] = asyncio.Lock()

    refcount_acquired = False
    try:
        # Use lock to prevent race condition when multiple profiles load simultaneously
        async with hass.data[DOMAIN]["server_init_lock"]:
            # Handle shared MCP server and index manager
            if "shared_mcp_server" not in hass.data[DOMAIN]:
                # First entry - create shared MCP server and index manager
                # Read MCP port from system entry
                system_entry = get_system_entry(hass)
                mcp_port = system_entry.data.get(CONF_MCP_PORT, DEFAULT_MCP_PORT)
                _LOGGER.info("Creating shared MCP server on port %d (from system entry)", mcp_port)

                # Create and start index manager
                index_manager = IndexManager(hass)
                await index_manager.start()
                hass.data[DOMAIN]["index_manager"] = index_manager

                # Create and start MCP server
                mcp_server = MCPServer(hass, mcp_port, entry)
                try:
                    await mcp_server.start()
                except OSError as e:
                    # Don't strand the started index manager: HA never unloads
                    # a failed entry, and the retry would create a second one
                    index_manager = hass.data[DOMAIN].pop("index_manager", None)
                    if index_manager:
                        await index_manager.async_stop()
                    if "Address already in use" in str(e):
                        _LOGGER.error(
                            "Port %d is already in use. Either change CONF_MCP_PORT in your "
                            "configuration or stop the service using port %d.",
                            mcp_port, mcp_port
                        )
                        raise ConfigEntryNotReady(f"Port {mcp_port} already in use") from e
                    raise

                hass.data[DOMAIN]["shared_mcp_server"] = mcp_server
                hass.data[DOMAIN]["mcp_refcount"] = 0
                hass.data[DOMAIN]["mcp_port"] = mcp_port

                _LOGGER.info("✅ Shared MCP server and index manager created successfully")
            else:
                # Reuse existing MCP server
                mcp_port = hass.data[DOMAIN]["mcp_port"]
                _LOGGER.info("Reusing existing shared MCP server on port %d", mcp_port)

            # Increment reference count
            hass.data[DOMAIN]["mcp_refcount"] += 1
            refcount_acquired = True
            _LOGGER.debug("MCP server refcount: %d", hass.data[DOMAIN]["mcp_refcount"])

        # Store metadata (per entry)
        hass.data[DOMAIN][entry.entry_id] = {
            "profile_name": profile_name,
            "mcp_port": mcp_port
        }

        # Set up OpenClaw WebSocket client if this is an OpenClaw profile
        server_type = entry.data.get(CONF_SERVER_TYPE)
        if server_type == SERVER_TYPE_OPENCLAW:
            from .openclaw_client import (
                OpenClawClient, OpenClawDeviceAuth, DevicePairingRequiredError,
                OpenClawConnectionError, OpenClawAuthError,
            )

            # Get or create shared device auth (one keypair per HA instance)
            if "openclaw_device_auth" not in hass.data[DOMAIN]:
                device_auth = OpenClawDeviceAuth(hass)
                await device_auth.async_load()
                hass.data[DOMAIN]["openclaw_device_auth"] = device_auth

            device_auth = hass.data[DOMAIN]["openclaw_device_auth"]

            client = OpenClawClient(
                host=entry.data.get(CONF_OPENCLAW_HOST, "localhost"),
                port=entry.data.get(CONF_OPENCLAW_PORT, 18789),
                token=entry.data.get(CONF_OPENCLAW_TOKEN, ""),
                use_ssl=entry.data.get(CONF_OPENCLAW_USE_SSL, True),
                device_auth=device_auth,
                timeout=entry.options.get(
                    CONF_TIMEOUT, entry.data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)
                ),
            )

            try:
                await client.connect()
            except DevicePairingRequiredError as err:
                raise ConfigEntryNotReady(
                    f"OpenClaw device not paired. Approve device '{err.device_id}' "
                    "on your OpenClaw server, then reload the integration."
                ) from err
            except OpenClawAuthError as err:
                raise ConfigEntryNotReady(
                    f"OpenClaw authentication failed: {err}"
                ) from err
            except OpenClawConnectionError as err:
                raise ConfigEntryNotReady(
                    f"Could not connect to OpenClaw Gateway: {err}"
                ) from err

            hass.data[DOMAIN][entry.entry_id]["openclaw_client"] = client
            _LOGGER.info("✅ OpenClaw client connected")

        # Forward to platform to create conversation entity
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

        # Register update listener for option changes
        entry.async_on_unload(entry.add_update_listener(async_update_options))

        _LOGGER.info("✅ Profile '%s' setup complete, Entry ID: %s", profile_name, entry.entry_id)

        return True

    except Exception as err:
        _LOGGER.error("Failed to setup OpenAssist profile '%s': %s", profile_name, err)

        # Roll back this entry's footprint. HA never unloads an entry whose
        # setup raised, so without this every failed setup/retry leaks a
        # refcount and the port stays bound after the last profile is removed.
        entry_data = hass.data[DOMAIN].pop(entry.entry_id, None) or {}
        openclaw_client = entry_data.get("openclaw_client")
        if openclaw_client:
            await openclaw_client.disconnect()
        if refcount_acquired:
            await _async_release_mcp_server(hass)

        raise ConfigEntryNotReady(f"Setup failed: {err}") from err


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Upgrade config entries to the tool registry."""
    from .migration import async_migrate_entry as _migrate

    return await _migrate(hass, entry)


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update.

    Tool add/remove refreshes the registry in place. Other profile option
    changes still reload that profile. The system entry has no platforms.
    """
    if entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
        from .migration import prune_disabled_tool_ids

        prune_disabled_tool_ids(hass)
    domain_data = hass.data.setdefault(DOMAIN, {})
    pending = domain_data.get("tools_only_entries")
    scoped = False
    if pending and entry.entry_id in pending:
        pending.discard(entry.entry_id)
        scoped = True
    tools_only = scoped or bool(domain_data.pop("tools_only_update", False))
    registry = hass.data.get(DOMAIN, {}).get("tool_registry")
    if registry is not None:
        await registry.async_reload()
    if tools_only or entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
        _LOGGER.debug("Tool configuration updated for %s", entry.title)
        return
    _LOGGER.debug("Options updated for entry %s, reloading...", entry.entry_id)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    # System entry doesn't need unloading (no platforms)
    if entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
        _LOGGER.debug("System entry unloaded (no cleanup needed)")
        return True

    profile_name = entry.data.get("profile_name", "Default")
    _LOGGER.info("Unloading OpenAssist profile '%s'", profile_name)

    # Unload platforms (this will unregister conversation entity)
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if not unload_ok:
        return False

    # Disconnect OpenClaw client if present
    entry_data = hass.data[DOMAIN].get(entry.entry_id, {})
    openclaw_client = entry_data.get("openclaw_client")
    if openclaw_client:
        await openclaw_client.disconnect()
        _LOGGER.info("OpenClaw client disconnected")

    # Remove entry data
    hass.data[DOMAIN].pop(entry.entry_id, None)

    # Decrement MCP server reference count; stops server + index manager at zero
    await _async_release_mcp_server(hass)

    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle removal of config entry."""
    if entry.unique_id == SYSTEM_ENTRY_UNIQUE_ID:
        # System entry being removed
        _LOGGER.info("Shared MCP Server Settings removed")
    else:
        # Profile entry being removed
        profile_name = entry.data.get("profile_name", "Unknown")
        _LOGGER.info("Removing profile: %s", profile_name)

        # Count remaining profiles (entry is already deleted, so don't need to exclude it)
        remaining_profiles = [
            e for e in hass.config_entries.async_entries(DOMAIN)
            if e.unique_id != SYSTEM_ENTRY_UNIQUE_ID
        ]

        if not remaining_profiles:
            # Last profile - auto-delete system entry
            system_entry = get_system_entry(hass)
            if system_entry:
                _LOGGER.info("Last profile removed - auto-deleting Shared MCP Server Settings")
                await hass.config_entries.async_remove(system_entry.entry_id)


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)