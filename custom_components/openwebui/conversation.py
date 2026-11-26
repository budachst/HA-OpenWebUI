"""Conversation agent backed by OpenWebUI."""

from __future__ import annotations

import logging
from typing import Literal

from homeassistant.components import conversation
from homeassistant.const import CONF_URL, MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import ulid

from . import OpenWebUIConfigEntry
from .api import InvalidAuth, OpenWebUIError
from .const import (
    CONF_MODEL,
    CONF_PROMPT,
    CONF_TEMPERATURE,
    DEFAULT_TEMPERATURE,
    DOMAIN,
    MAX_CONVERSATIONS,
    MAX_HISTORY_MESSAGES,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenWebUIConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([OpenWebUIConversationEntity(entry)])


def device_info(entry: OpenWebUIConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Open WebUI",
        model=entry.options.get(CONF_MODEL),
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=entry.data[CONF_URL],
    )


class OpenWebUIConversationEntity(conversation.ConversationEntity):
    """OpenWebUI conversation agent, selectable in Assist pipelines."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, entry: OpenWebUIConfigEntry) -> None:
        self.entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = device_info(entry)
        self._history: dict[str, list[dict[str, str]]] = {}

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        return MATCH_ALL

    async def async_process(
        self, user_input: conversation.ConversationInput
    ) -> conversation.ConversationResult:
        """Send the user's text to OpenWebUI and return the answer."""
        options = self.entry.options
        conversation_id = user_input.conversation_id or ulid.ulid_now()

        history = self._history.pop(conversation_id, None)
        if history is None:
            prompt = (options.get(CONF_PROMPT) or "").strip()
            history = [{"role": "system", "content": prompt}] if prompt else []
        messages = [*history, {"role": "user", "content": user_input.text}]

        response = intent.IntentResponse(language=user_input.language)
        try:
            answer = await self.entry.runtime_data.async_chat(
                model=options.get(CONF_MODEL, ""),
                messages=messages,
                temperature=options.get(CONF_TEMPERATURE, DEFAULT_TEMPERATURE),
            )
        except OpenWebUIError as err:
            _LOGGER.error("OpenWebUI request failed: %s", err)
            message = (
                "Der API-Schlüssel für OpenWebUI wurde abgelehnt."
                if isinstance(err, InvalidAuth)
                else "OpenWebUI ist gerade nicht erreichbar."
            )
            response.async_set_error(intent.IntentResponseErrorCode.UNKNOWN, message)
            return conversation.ConversationResult(
                response=response, conversation_id=conversation_id
            )

        self._store_history(
            conversation_id, [*messages, {"role": "assistant", "content": answer}]
        )

        response.async_set_speech(answer)
        return conversation.ConversationResult(
            response=response, conversation_id=conversation_id
        )

    def _store_history(self, conversation_id: str, messages: list[dict[str, str]]) -> None:
        """Keep a bounded history: system prompt + last N messages, last M conversations."""
        system = [m for m in messages[:1] if m["role"] == "system"]
        rest = messages[len(system):][-MAX_HISTORY_MESSAGES:]
        self._history[conversation_id] = system + rest
        while len(self._history) > MAX_CONVERSATIONS:
            self._history.pop(next(iter(self._history)))
