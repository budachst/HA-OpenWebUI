"""Conversation agent backed by OpenWebUI, optionally controlling Home Assistant."""

from __future__ import annotations

from collections.abc import Callable
import json
import logging
from typing import Any, Literal

import voluptuous_openapi
from voluptuous_openapi import convert

from homeassistant.components import conversation
from homeassistant.const import CONF_LLM_HASS_API, CONF_URL, MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent, llm
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.json import json_dumps

from . import OpenWebUIConfigEntry
from .api import InvalidAuth, OpenWebUIError
from .const import (
    CONF_MODEL,
    CONF_PROMPT,
    CONF_TEMPERATURE,
    DEFAULT_TEMPERATURE,
    DOMAIN,
    MAX_HISTORY_TURNS,
    MAX_TOOL_ITERATIONS,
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


_UNSUPPORTED = getattr(voluptuous_openapi, "UNSUPPORTED", None)


def _is_unsupported(value: Any) -> bool:
    """Return True for voluptuous_openapi's marker for schemas it cannot convert."""
    return (_UNSUPPORTED is not None and value is _UNSUPPORTED) or type(
        value
    ).__name__ == "_Unsupported"


def _clean_schema(value: Any) -> Any:
    """Recursively drop parts of a converted schema that could not be converted."""
    if isinstance(value, dict):
        cleaned = {k: _clean_schema(v) for k, v in value.items() if not _is_unsupported(v)}
        if isinstance(cleaned.get("properties"), dict) and isinstance(
            cleaned.get("required"), list
        ):
            cleaned["required"] = [
                r for r in cleaned["required"] if r in cleaned["properties"]
            ]
        return cleaned
    if isinstance(value, (list, tuple)):
        return [_clean_schema(v) for v in value if not _is_unsupported(v)]
    return value


def _format_tool(
    tool: llm.Tool, custom_serializer: Callable[[Any], Any] | None
) -> dict[str, Any] | None:
    """Convert a Home Assistant LLM tool to the OpenAI tool format.

    Returns None if the tool's parameters cannot be described as JSON schema.
    """
    try:
        parameters = _clean_schema(
            convert(tool.parameters, custom_serializer=custom_serializer)
        )
        if not isinstance(parameters, dict):
            raise ValueError("parameters are not an object schema")
        json_dumps(parameters)  # make sure the request can be serialized
    except (TypeError, ValueError) as err:
        _LOGGER.warning("Skipping tool %s, its parameters are not supported: %s", tool.name, err)
        return None
    spec: dict[str, Any] = {"name": tool.name, "parameters": parameters}
    if tool.description:
        spec["description"] = tool.description
    return {"type": "function", "function": spec}


def _convert_content(content: conversation.Content) -> dict[str, Any]:
    """Convert chat log content to an OpenAI chat message."""
    if isinstance(content, conversation.ToolResultContent):
        return {
            "role": "tool",
            "tool_call_id": content.tool_call_id,
            "content": json_dumps(content.tool_result),
        }
    if isinstance(content, conversation.AssistantContent):
        message: dict[str, Any] = {"role": "assistant", "content": content.content or ""}
        if content.tool_calls:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.tool_name,
                        "arguments": json_dumps(call.tool_args),
                    },
                }
                for call in content.tool_calls
            ]
        return message
    # SystemContent / UserContent
    return {"role": content.role, "content": content.content}


def _parse_tool_args(raw: Any) -> dict[str, Any]:
    """Parse tool call arguments and drop empty values small models like to send."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            _LOGGER.warning("Model sent invalid tool arguments: %s", raw)
            raw = {}
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if v is not None and v != ""}


def _trim_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep system prompt and the last MAX_HISTORY_TURNS user turns (with their tool calls)."""
    system = messages[:1] if messages and messages[0]["role"] == "system" else []
    rest = messages[len(system):]
    user_idx = [i for i, m in enumerate(rest) if m["role"] == "user"]
    if len(user_idx) > MAX_HISTORY_TURNS + 1:  # +1 = the current request
        rest = rest[user_idx[-(MAX_HISTORY_TURNS + 1)]:]
    return system + rest


class OpenWebUIConversationEntity(conversation.ConversationEntity):
    """OpenWebUI conversation agent, selectable in Assist pipelines."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, entry: OpenWebUIConfigEntry) -> None:
        self.entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = device_info(entry)
        if entry.options.get(CONF_LLM_HASS_API):
            self._attr_supported_features = conversation.ConversationEntityFeature.CONTROL

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        return MATCH_ALL

    async def _async_handle_message(
        self,
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
    ) -> conversation.ConversationResult:
        """Answer the request, letting the model call Home Assistant tools if enabled."""
        options = self.entry.options

        try:
            # Adds the system prompt incl. exposed entities / areas and the tools.
            await chat_log.async_provide_llm_data(
                user_input.as_llm_context(DOMAIN),
                options.get(CONF_LLM_HASS_API) or None,
                options.get(CONF_PROMPT),
                user_input.extra_system_prompt,
            )
        except conversation.ConverseError as err:
            return err.as_conversation_result()

        tools: list[dict[str, Any]] | None = None
        if chat_log.llm_api:
            tools = [
                spec
                for tool in chat_log.llm_api.tools
                if (spec := _format_tool(tool, chat_log.llm_api.custom_serializer))
            ]

        client = self.entry.runtime_data
        for _ in range(MAX_TOOL_ITERATIONS):
            messages = _trim_history([_convert_content(c) for c in chat_log.content])
            _LOGGER.debug(
                "Sending %d messages (%d chars) and %d tools (%d chars) to OpenWebUI",
                len(messages),
                sum(len(m.get("content") or "") for m in messages),
                len(tools or ()),
                len(json_dumps(tools)) if tools else 0,
            )
            try:
                message = await client.async_chat(
                    model=options.get(CONF_MODEL, ""),
                    messages=messages,
                    temperature=options.get(CONF_TEMPERATURE, DEFAULT_TEMPERATURE),
                    tools=tools,
                )
            except OpenWebUIError as err:
                _LOGGER.error("OpenWebUI request failed: %s", err)
                return self._error_result(user_input, chat_log, err)

            tool_calls = [
                llm.ToolInput(
                    tool_name=call["function"]["name"],
                    tool_args=_parse_tool_args(call["function"].get("arguments")),
                    **({"id": call["id"]} if call.get("id") else {}),
                )
                for call in message.get("tool_calls") or ()
                if isinstance(call, dict) and call.get("function", {}).get("name")
            ]
            if tool_calls and not chat_log.llm_api:
                _LOGGER.warning(
                    "Model requested tools although Home Assistant control is disabled"
                )
                tool_calls = []

            # Adds the answer to the log and executes requested tools.
            async for _result in chat_log.async_add_assistant_content(
                conversation.AssistantContent(
                    agent_id=user_input.agent_id,
                    content=message.get("content") or None,
                    tool_calls=tool_calls or None,
                )
            ):
                pass

            if not chat_log.unresponded_tool_results:
                break

        return conversation.async_get_result_from_chat_log(user_input, chat_log)

    @staticmethod
    def _error_result(
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
        err: OpenWebUIError,
    ) -> conversation.ConversationResult:
        message = (
            "Der API-Schlüssel für OpenWebUI wurde abgelehnt."
            if isinstance(err, InvalidAuth)
            else "OpenWebUI ist gerade nicht erreichbar."
        )
        response = intent.IntentResponse(language=user_input.language)
        response.async_set_error(intent.IntentResponseErrorCode.UNKNOWN, message)
        return conversation.ConversationResult(
            response=response, conversation_id=chat_log.conversation_id
        )
