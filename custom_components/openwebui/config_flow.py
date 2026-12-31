"""Config flow for the Open WebUI integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import (
    CONF_API_KEY,
    CONF_LLM_HASS_API,
    CONF_NAME,
    CONF_URL,
    CONF_VERIFY_SSL,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import llm
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import create_client
from .api import CannotConnect, InvalidAuth, OpenWebUIError, SSLError, normalize_url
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

# Translations must not contain URLs.
URL_EXAMPLES = {
    "lan_url": "http://192.168.1.10:3000",
    "public_url": "https://chat.example.com",
    "path_url": "https://example.com/openwebui",
}


def _default_title(url: str) -> str:
    return f"Open WebUI ({url})"


def _current_title(title: str) -> str:
    """Return a title with the spelling used for default names before 2.2.4 updated."""
    return title.replace("OpenWebUI (", "Open WebUI (", 1)


def _connection_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_URL, default=defaults.get(CONF_URL, "")): TextSelector(
                TextSelectorConfig(type=TextSelectorType.URL)
            ),
            vol.Required(CONF_API_KEY, default=defaults.get(CONF_API_KEY, "")): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            ),
            vol.Required(
                CONF_VERIFY_SSL, default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
            ): bool,
        }
    )


def _options_schema(
    hass: HomeAssistant, models: list[dict[str, Any]], defaults: dict[str, Any]
) -> vol.Schema:
    if models:
        model_selector: Any = SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=m["id"], label=m.get("name") or m["id"])
                    for m in models
                ],
                mode=SelectSelectorMode.DROPDOWN,
                custom_value=True,
                sort=True,
            )
        )
    else:
        model_selector = TextSelector()
    apis = {api.id: api.name for api in llm.async_get_apis(hass)}
    llm_apis = defaults.get(CONF_LLM_HASS_API, [])
    if isinstance(llm_apis, str):
        llm_apis = [llm_apis]
    model_default = defaults.get(CONF_MODEL) or (models[0]["id"] if models else "")
    return vol.Schema(
        {
            vol.Required(CONF_MODEL, default=model_default): model_selector,
            vol.Required(
                CONF_TEMPERATURE,
                default=defaults.get(CONF_TEMPERATURE, DEFAULT_TEMPERATURE),
            ): NumberSelector(
                NumberSelectorConfig(min=0, max=2, step=0.05, mode=NumberSelectorMode.SLIDER)
            ),
            vol.Optional(
                CONF_PROMPT,
                default=defaults.get(CONF_PROMPT, default_prompt(hass.config.language)),
            ): TextSelector(TextSelectorConfig(multiline=True)),
            vol.Optional(
                CONF_LLM_HASS_API,
                description={"suggested_value": [a for a in llm_apis if a in apis]},
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=api_id, label=name)
                        for api_id, name in apis.items()
                    ],
                    multiple=True,
                )
            ),
        }
    )


class OpenWebUIConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Open WebUI."""

    VERSION = 2

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._models: list[dict[str, Any]] = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return OpenWebUIOptionsFlow()

    async def _async_validate(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> dict[str, Any] | None:
        """Validate connection input; fill errors and return normalized data on success."""
        try:
            url = normalize_url(user_input[CONF_URL])
        except ValueError:
            errors[CONF_URL] = "invalid_url"
            return None
        data = {**user_input, CONF_URL: url}
        try:
            self._models = await create_client(self.hass, data).async_get_models()
        except InvalidAuth:
            errors["base"] = "invalid_auth"
        except SSLError:
            errors["base"] = "ssl_error"
        except CannotConnect as err:
            _LOGGER.warning("Cannot connect to Open WebUI at %s: %s", url, err)
            errors["base"] = "cannot_connect"
        except OpenWebUIError:
            errors["base"] = "unknown"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unexpected error validating Open WebUI")
            errors["base"] = "unknown"
        else:
            return data
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: URL, API key, SSL verification."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if (data := await self._async_validate(user_input, errors)) is not None:
                self._data = data
                return await self.async_step_model()
        return self.async_show_form(
            step_id="user",
            data_schema=_connection_schema(user_input or {}),
            errors=errors,
            description_placeholders=URL_EXAMPLES,
        )

    def _suggest_name(self) -> str:
        """Return a name not used by another entry (a host can be added several times)."""
        used = {_current_title(entry.title) for entry in self._async_current_entries()}
        name = base = _default_title(self._data[CONF_URL])
        number = 2
        while name in used:
            name = f"{base} {number}"
            number += 1
        return name

    async def async_step_model(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: choose name, model and behaviour."""
        errors: dict[str, str] = {}
        defaults: dict[str, Any] = {CONF_LLM_HASS_API: [llm.LLM_API_ASSIST]}
        if user_input is not None:
            options = dict(user_input)
            name = options.pop(CONF_NAME).strip() or self._suggest_name()
            if all(entry.title != name for entry in self._async_current_entries()):
                return self.async_create_entry(title=name, data=self._data, options=options)
            errors[CONF_NAME] = "name_exists"
            defaults = user_input
        schema = _options_schema(self.hass, self._models, defaults)
        return self.async_show_form(
            step_id="model",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME, default=defaults.get(CONF_NAME) or self._suggest_name()
                    ): TextSelector(),
                    **schema.schema,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change URL / API key of an existing entry (e.g. host moved to the internet)."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if (data := await self._async_validate(user_input, errors)) is not None:
                # Keep names chosen by the user, only follow the URL for the default name.
                title = entry.title
                if _current_title(title) == _default_title(entry.data[CONF_URL]):
                    title = _default_title(data[CONF_URL])
                return self.async_update_reload_and_abort(entry, title=title, data=data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_connection_schema(user_input or dict(entry.data)),
            errors=errors,
            description_placeholders=URL_EXAMPLES,
        )


class OpenWebUIOptionsFlow(OptionsFlow):
    """Change model, temperature and prompt."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        models: list[dict[str, Any]] = []
        try:
            models = await create_client(
                self.hass, dict(self.config_entry.data)
            ).async_get_models()
        except OpenWebUIError as err:
            _LOGGER.warning("Could not load model list from Open WebUI: %s", err)

        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(
                self.hass, models, dict(self.config_entry.options)
            ),
        )
