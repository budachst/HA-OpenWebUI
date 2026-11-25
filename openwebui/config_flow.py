"""
Config flow for OpenWebUI integration.
"""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_PROTOCOL, CONF_API_KEY

DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_HOST, default="localhost"): str,
    vol.Required(CONF_PORT, default=8080): int,
    vol.Required(CONF_PROTOCOL, default="http"): vol.In(["http", "https"]),
    vol.Optional(CONF_API_KEY): str,
})

class OpenWebUIConfigFlow(config_entries.ConfigFlow, domain="openwebui"):
    """Handle a OpenWebUI config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OpenWebUIOptionsFlow(config_entry)

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        errors = {}
        
        if user_input is not None:
            try:
                # Validate the connection
                host = user_input[CONF_HOST]
                port = user_input[CONF_PORT]
                protocol = user_input[CONF_PROTOCOL]
                
                # Simple validation - in a real implementation you'd test the connection
                if not host:
                    errors[CONF_HOST] = "invalid_host"
                elif port < 1 or port > 65535:
                    errors[CONF_PORT] = "invalid_port"
                    
                if not errors:
                    return self.async_create_entry(
                        title=f"{protocol}://{host}:{port}",
                        data=user_input
                    )
            except Exception:  # pylint: disable=broad-except
                errors["base"] = "unknown_error"
        
        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors
        )

class OpenWebUIOptionsFlow(config_entries.OptionsFlow):
    """Handle OpenWebUI options."""

    def __init__(self, config_entry):
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default=self.config_entry.data.get(CONF_HOST, "localhost")): str,
                vol.Required(CONF_PORT, default=self.config_entry.data.get(CONF_PORT, 8080)): int,
                vol.Required(CONF_PROTOCOL, default=self.config_entry.data.get(CONF_PROTOCOL, "http")): vol.In(["http", "https"]),
                vol.Optional(CONF_API_KEY, default=self.config_entry.data.get(CONF_API_KEY, "")): str,
            })
        )