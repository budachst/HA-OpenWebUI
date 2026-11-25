"""
Conversation component for OpenWebUI integration.
"""
import logging
from typing import Any, Dict, Optional

from homeassistant.components.conversation import (
    ConversationInput,
    ConversationResult,
    AbstractConversationAgent,
)
from homeassistant.core import HomeAssistant

from . import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant, entry):
    """Set up OpenWebUI conversation from a config entry."""
    _LOGGER.debug("Setting up OpenWebUI conversation")
    
    # Register the conversation agent
    hass.data[DOMAIN]["conversation_agent"] = OpenWebUIConversationAgent(hass, entry)
    
    return True

class OpenWebUIConversationAgent(AbstractConversationAgent):
    """OpenWebUI conversation agent implementation."""
    
    def __init__(self, hass: HomeAssistant, entry):
        """Initialize the OpenWebUI conversation agent."""
        self.hass = hass
        self.entry = entry
        self.name = "OpenWebUI Assistant"
        
        _LOGGER.debug("OpenWebUI conversation agent initialized")
    
    async def async_process(self, conversation_input: ConversationInput) -> ConversationResult:
        """Process a conversation input."""
        _LOGGER.debug("Processing conversation input: %s", conversation_input.text)
        
        # Get the OpenWebUI assistant instance
        if DOMAIN in self.hass.data and "voice_assistant" in self.hass.data[DOMAIN]:
            voice_assistant = self.hass.data[DOMAIN]["voice_assistant"]
            
            # Handle the conversation with OpenWebUI
            result = await voice_assistant.handle_conversation(
                conversation_id=conversation_input.conversation_id,
                text=conversation_input.text,
                language=conversation_input.language
            )
            
            return ConversationResult(
                conversation_id=conversation_input.conversation_id,
                response=result["response"],
                intent_output=None
            )
        
        # Fallback if no voice assistant is available
        return ConversationResult(
            conversation_id=conversation_input.conversation_id,
            response="OpenWebUI nicht verfügbar.",
            intent_output=None
        )