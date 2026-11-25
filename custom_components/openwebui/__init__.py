"""
Custom integration for OpenWebUI voice assistant in Home Assistant.
"""
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

DOMAIN = "openwebui"

async def async_setup(hass: HomeAssistant, config: dict):
    """Set up the OpenWebUI component."""
    hass.data.setdefault(DOMAIN, {})
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up OpenWebUI from a config entry."""
    _LOGGER.debug("Setting up OpenWebUI integration")
    
    # Store config data in hass.data
    hass.data[DOMAIN] = {
        "host": entry.data.get("host"),
        "port": entry.data.get("port"),
        "api_key": entry.data.get("api_key"),
        "model": entry.data.get("model", "gpt-4"),
        "temperature": entry.data.get("temperature", 0.7),
    }
    
    # Setup the voice assistant component
    await hass.async_create_task(
        hass.config_entries.async_forward_entry_setups(entry, ["voice_assistant"])
    )
    
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Unload a config entry."""
    _LOGGER.debug("Unloading OpenWebUI integration")
    return await hass.config_entries.async_forward_entry_unload(entry, "voice_assistant")