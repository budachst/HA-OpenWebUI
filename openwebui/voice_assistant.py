"""
Voice assistant platform for OpenWebUI integration.
"""

import logging
from homeassistant.components.voice_assistant import (
    VoiceAssistantEntity,
    VoiceAssistantEntityFeature,
)
from homeassistant.helpers.entity import Entity

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
    """Set up OpenWebUI voice assistant from a config entry."""
    async_add_entities([
        OpenWebUIVoiceAssistant(hass, entry)
    ], True)

class OpenWebUIVoiceAssistant(VoiceAssistantEntity):
    """OpenWebUI Voice Assistant Entity."""
    
    def __init__(self, hass, entry):
        """Initialize the voice assistant."""
        self.hass = hass
        self.entry = entry
        self._attr_name = "OpenWebUI Voice Assistant"
        self._attr_unique_id = "openwebui_voice_assistant"
        
    @property
    def supported_features(self) -> VoiceAssistantEntityFeature:
        """Return the supported features."""
        return VoiceAssistantEntityFeature.VOICE_ASSISTANT
    
    async def async_added_to_hass(self):
        """Register for voice assistant events."""
        _LOGGER.debug("OpenWebUI voice assistant added to hass")
        
    async def async_will_remove_from_hass(self):
        """Clean up resources."""
        _LOGGER.debug("OpenWebUI voice assistant removed from hass")