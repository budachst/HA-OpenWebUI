"""
Config flow for OpenWebUI integration.
"""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
import logging

from . import DOMAIN

_LOGGER = logging.getLogger(__name__)

class OpenWebUIConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for OpenWebUI."""

    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_POLL

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}
        
        if user_input is not None:
            try:
                # Validate the configuration
                host = user_input["host"]
                port = user_input["port"]
                
                # Test connection
                if await self._test_connection(host, port):
                    return self.async_create_entry(
                        title=f"OpenWebUI at {host}:{port}",
                        data=user_input
                    )
                else:
                    errors["base"] = "connection_failed"
                    
            except Exception as e:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception during configuration")
                errors["base"] = "unknown"
        
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required("host", default="localhost"): str,
                vol.Required("port", default=8080): int,
                vol.Optional("api_key"): str,
                vol.Optional("model", default="gpt-4"): str,
                vol.Optional("temperature", default=0.7): float,
            }),
            errors=errors
        )

    async def _test_connection(self, host: str, port: int) -> bool:
        """Test the connection to OpenWebUI."""
        # In a real implementation, this would test the actual API connection
        # For now, we'll just return True to allow configuration
        return True