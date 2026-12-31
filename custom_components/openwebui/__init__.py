"""Open WebUI conversation agent integration for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OpenWebUIClient
from .const import (
    CONF_MODEL,
    CONF_PROMPT,
    CONF_TEMPERATURE,
    DEFAULT_TEMPERATURE,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    default_prompt,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.CONVERSATION, Platform.BINARY_SENSOR]

# Configuration only via the UI.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type OpenWebUIConfigEntry = ConfigEntry[OpenWebUIClient]


def create_client(hass: HomeAssistant, data: dict) -> OpenWebUIClient:
    """Create an API client from config entry data."""
    session = async_get_clientsession(
        hass, verify_ssl=data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
    )
    return OpenWebUIClient(session, data[CONF_URL], data.get(CONF_API_KEY, ""))


async def async_setup_entry(hass: HomeAssistant, entry: OpenWebUIConfigEntry) -> bool:
    """Set up Open WebUI from a config entry."""
    entry.runtime_data = create_client(hass, dict(entry.data))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: OpenWebUIConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: OpenWebUIConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate v1 entries (host/port/protocol) to v2 (url)."""
    if entry.version == 1:
        old = dict(entry.data)
        protocol = old.get("protocol", "http")
        url = f"{protocol}://{old.get('host', 'localhost')}:{old.get('port', 8080)}"
        hass.config_entries.async_update_entry(
            entry,
            data={
                CONF_URL: url,
                CONF_API_KEY: old.get(CONF_API_KEY, ""),
                CONF_VERIFY_SSL: DEFAULT_VERIFY_SSL,
            },
            options={
                CONF_MODEL: old.get(CONF_MODEL, ""),
                CONF_TEMPERATURE: old.get(CONF_TEMPERATURE, DEFAULT_TEMPERATURE),
                CONF_PROMPT: default_prompt(hass.config.language),
                **entry.options,
            },
            version=2,
        )
        _LOGGER.info("Migrated Open WebUI config entry to version 2 (%s)", url)
    return True
