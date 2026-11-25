"""
Voice assistant component for OpenWebUI integration.
"""
import logging

from homeassistant.components import voice_assistant as va
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant

from . import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant, entry: va.ConfigEntry):
    """Set up OpenWebUI voice assistant from a config entry."""
    _LOGGER.debug("Setting up OpenWebUI voice assistant")
    
    # Create the OpenWebUI voice assistant
    openwebui_assistant = OpenWebUIVoiceAssistant(hass, entry)
    
    # Register the assistant with Home Assistant
    hass.data[DOMAIN]["voice_assistant"] = openwebui_assistant
    
    return True

async def async_unload_entry(hass: HomeAssistant, entry: va.ConfigEntry):
    """Unload OpenWebUI voice assistant."""
    _LOGGER.debug("Unloading OpenWebUI voice assistant")
    
    # Remove the assistant
    if DOMAIN in hass.data and "voice_assistant" in hass.data[DOMAIN]:
        del hass.data[DOMAIN]["voice_assistant"]
    
    return True

class OpenWebUIVoiceAssistant:
    """OpenWebUI voice assistant implementation."""
    
    def __init__(self, hass: HomeAssistant, entry: va.ConfigEntry):
        """Initialize the OpenWebUI voice assistant."""
        self.hass = hass
        self.entry = entry
        self.name = entry.data.get(CONF_NAME, "OpenWebUI Assistant")
        self.host = entry.data.get("host", "localhost")
        self.port = entry.data.get("port", 8080)
        self.api_key = entry.data.get("api_key", "")
        self.model = entry.data.get("model", "gpt-4")
        self.temperature = entry.data.get("temperature", 0.7)
        
        _LOGGER.debug("OpenWebUI voice assistant initialized")