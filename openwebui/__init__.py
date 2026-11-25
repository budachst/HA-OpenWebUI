"""
OpenWebUI Integration for Home Assistant
"""

import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_PROTOCOL, CONF_API_KEY

_LOGGER = logging.getLogger(__name__)

DOMAIN = "openwebui"

async def async_setup(hass: HomeAssistant, config: dict):
    """Set up the OpenWebUI component."""
    hass.data.setdefault(DOMAIN, {})
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up OpenWebUI from a config entry."""
    hass.data[DOMAIN] = {
        CONF_HOST: entry.data.get(CONF_HOST),
        CONF_PORT: entry.data.get(CONF_PORT, 8080),
        CONF_PROTOCOL: entry.data.get(CONF_PROTOCOL, "http"),
        CONF_API_KEY: entry.data.get(CONF_API_KEY),
    }
    
    # Forward the setup to the sensor platform
    await hass.async_create_task(
        hass.config_entries.async_forward_entry_setup(entry, "sensor")
    )
    
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Unload a config entry."""
    hass.data.pop(DOMAIN, None)
    return True