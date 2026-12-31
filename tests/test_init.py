"""Tests for the Open WebUI integration (config flow, conversation, migration)."""

import pytest

from homeassistant import config_entries
from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.helpers import intent, llm
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.openwebui.const import DEFAULT_PROMPTS, DOMAIN, MAX_TOOL_ITERATIONS

LAN = "http://192.168.1.10:3000"
WAN = "https://chat.example.com/owui"
MODELS = {"data": [{"id": "llama3.1:8b", "name": "Llama 3.1"}]}


def _entry(url=LAN, verify_ssl=True, **options):
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title=f"Open WebUI ({url})",
        data={"url": url, "api_key": "sk-test", "verify_ssl": verify_ssl},
        options={"model": "llama3.1:8b", "temperature": 0.5, "prompt": "Sei kurz.", **options},
    )


async def test_flow_internet_host(hass: HomeAssistant, aioclient_mock) -> None:
    """URL with https, path prefix and trailing slash is normalized and accepted."""
    aioclient_mock.get(f"{WAN}/api/models", json=MODELS)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": f" {WAN}/ ", "api_key": "sk-test", "verify_ssl": True}
    )
    assert result["step_id"] == "model"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"model": "llama3.1:8b", "temperature": 0.7, "prompt": "x"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["url"] == WAN
    assert result["options"]["model"] == "llama3.1:8b"
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer sk-test"


async def test_flow_same_host_twice(hass: HomeAssistant, aioclient_mock) -> None:
    """One host can be added per model; names must differ and define the entity IDs."""
    _entry(LAN).add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/api/models", json=MODELS)
    aioclient_mock.get(f"{LAN}/health", json={"status": True})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": LAN, "api_key": "sk-test", "verify_ssl": True}
    )
    assert result["step_id"] == "model"
    assert result["data_schema"]({})["name"] == f"Open WebUI ({LAN}) 2"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": f"Open WebUI ({LAN})", "model": "qwen", "temperature": 0.1}
    )
    assert result["errors"] == {"name": "name_exists"}
    # The input is kept when the form is shown again.
    assert result["data_schema"]({})["model"] == "qwen"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": " Qwen ", "model": "qwen", "temperature": 0.1}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Qwen"
    assert result["options"]["model"] == "qwen"
    assert "name" not in result["options"]
    assert hass.states.get("conversation.qwen") is not None
    assert hass.states.get("conversation.open_webui_http_192_168_1_10_3000") is not None

    # Each agent uses its own model.
    aioclient_mock.post(
        f"{LAN}/api/chat/completions", json={"choices": [{"message": {"content": "Hi"}}]}
    )
    for agent_id, model in (
        ("conversation.qwen", "qwen"),
        ("conversation.open_webui_http_192_168_1_10_3000", "llama3.1:8b"),
    ):
        await conversation.async_converse(
            hass, "Hi", None, Context(), language="de", agent_id=agent_id
        )
        assert aioclient_mock.mock_calls[-1][2]["model"] == model


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Qwen", "Qwen"),
        (f"Open WebUI ({LAN})", f"Open WebUI ({WAN})"),
        (f"OpenWebUI ({LAN})", f"Open WebUI ({WAN})"),  # default name before 2.2.4
    ],
)
async def test_reconfigure_title(hass: HomeAssistant, aioclient_mock, title, expected) -> None:
    """Changing the URL keeps a custom name and updates the default name."""
    entry = _entry(LAN)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, title=title)
    aioclient_mock.get(f"{WAN}/api/models", json=MODELS)
    aioclient_mock.get(f"{WAN}/health", json={"status": True})
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": WAN, "api_key": "sk-test", "verify_ssl": True}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["url"] == WAN
    assert entry.title == expected


async def test_flow_errors(hass: HomeAssistant, aioclient_mock) -> None:
    """Invalid URL, rejected key and HTML from a reverse proxy produce form errors."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    data = {"api_key": "sk", "verify_ssl": True}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**data, "url": "chat.example.com"}
    )
    assert result["errors"] == {"url": "invalid_url"}

    aioclient_mock.get(f"{LAN}/api/models", status=401)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**data, "url": LAN}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{WAN}/api/models", text="<html>login</html>", headers={"Content-Type": "text/html"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**data, "url": WAN}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_conversation_agent(hass: HomeAssistant, aioclient_mock) -> None:
    """Agent is registered, sends history + system prompt and strips <think>."""
    entry = _entry(WAN)
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{WAN}/health", json={"status": True})
    aioclient_mock.post(
        f"{WAN}/api/chat/completions",
        json={"choices": [{"message": {"content": "<think>hmm</think>Hallo!"}}]},
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    agent_id = "conversation.open_webui_https_chat_example_com_owui"
    assert hass.states.get(agent_id) is not None
    assert hass.states.get("binary_sensor.open_webui_https_chat_example_com_owui_connectivity").state == "on"

    result = await conversation.async_converse(
        hass, "Hi", None, Context(), language="de", agent_id=agent_id
    )
    assert result.response.speech["plain"]["speech"] == "Hallo!"
    result2 = await conversation.async_converse(
        hass, "Und?", result.conversation_id, Context(), language="de", agent_id=agent_id
    )
    sent = aioclient_mock.mock_calls[-1][2]
    assert [m["role"] for m in sent["messages"]] == ["system", "user", "assistant", "user"]
    assert sent["model"] == "llama3.1:8b"
    assert result2.conversation_id == result.conversation_id


async def test_conversation_unreachable(hass: HomeAssistant, aioclient_mock) -> None:
    """Unreachable host yields a spoken error instead of an exception."""
    entry = _entry()
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/health", status=502)
    aioclient_mock.post(f"{LAN}/api/chat/completions", status=502)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await conversation.async_converse(
        hass, "Hi", None, Context(), language="de",
        agent_id="conversation.open_webui_http_192_168_1_10_3000",
    )
    assert result.response.response_type.value == "error"
    assert "nicht erreichbar" in result.response.speech["plain"]["speech"]


@pytest.mark.parametrize(
    ("language", "status", "expected"),
    [
        ("de", 401, "Der API-Schlüssel für Open WebUI wurde abgelehnt."),
        ("de-CH", 500, "Open WebUI ist gerade nicht erreichbar."),
        ("en", 401, "The API key for Open WebUI was rejected."),
        ("en-GB", 500, "Open WebUI is currently not reachable."),
        ("fr", 500, "Open WebUI is currently not reachable."),
    ],
)
async def test_error_language(
    hass: HomeAssistant, aioclient_mock, language, status, expected
) -> None:
    """Errors are spoken in the language of the request, falling back to English."""
    entry = _entry(LAN)
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/health", json={"status": True})
    aioclient_mock.post(f"{LAN}/api/chat/completions", status=status)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await conversation.async_converse(
        hass, "Hi", None, Context(), language=language,
        agent_id="conversation.open_webui_http_192_168_1_10_3000",
    )
    assert result.response.speech["plain"]["speech"] == expected


@pytest.mark.parametrize(
    ("language", "expected"), [("de", "de"), ("de-CH", "de"), ("en", "en"), ("fr", "en")]
)
async def test_default_prompt_language(
    hass: HomeAssistant, aioclient_mock, language, expected
) -> None:
    """The setup dialog suggests a prompt in the language of Home Assistant."""
    hass.config.language = language
    aioclient_mock.get(f"{LAN}/api/models", json=MODELS)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": LAN, "api_key": "sk", "verify_ssl": True}
    )
    defaults = result["data_schema"]({"model": "llama3.1:8b"})
    assert defaults["prompt"] == DEFAULT_PROMPTS[expected]


async def test_migrate_v1(hass: HomeAssistant, aioclient_mock) -> None:
    """Old host/port/protocol entries are migrated to a URL."""
    entry = MockConfigEntry(
        domain=DOMAIN, version=1,
        data={"host": "owui.local", "port": 8080, "protocol": "https", "api_key": "k", "model": "m"},
    )
    entry.add_to_hass(hass)
    aioclient_mock.get("https://owui.local:8080/health", json={"status": True})
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.version == 2
    assert entry.data["url"] == "https://owui.local:8080"
    assert entry.options["model"] == "m"


async def test_control_home_assistant(hass: HomeAssistant, aioclient_mock) -> None:
    """With the Assist API enabled the model gets tools and can switch a light."""
    assert await async_setup_component(hass, "intent", {})
    hass.states.async_set("light.wohnzimmer", "off", {"friendly_name": "Wohnzimmer Licht"})
    async_expose_entity(hass, "conversation", "light.wohnzimmer", True)
    turn_on = async_mock_service(hass, "light", "turn_on")

    entry = _entry(LAN, llm_hass_api=[llm.LLM_API_ASSIST])
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/health", json={"status": True})

    requests = []

    async def chat(method, url, data):
        requests.append(data)
        if len(requests) == 1:
            # Newer Home Assistant versions prefix the tool names, e.g. "intent__HassTurnOn".
            turn_on_tool = next(
                t["function"]["name"] for t in data["tools"]
                if t["function"]["name"].split("__")[-1] == "HassTurnOn"
            )
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": turn_on_tool, "arguments": '{"name": "Wohnzimmer Licht", "area": ""}'},
                }],
            }
        else:
            message = {"role": "assistant", "content": "Das Licht im Wohnzimmer ist an."}
        return AiohttpClientMockResponse(method, url, json={"choices": [{"message": message}]})

    aioclient_mock.post(f"{LAN}/api/chat/completions", side_effect=chat)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await conversation.async_converse(
        hass, "Mach das Licht im Wohnzimmer an", None, Context(), language="de",
        agent_id="conversation.open_webui_http_192_168_1_10_3000",
    )
    assert result.response.speech["plain"]["speech"] == "Das Licht im Wohnzimmer ist an."

    first, second = requests
    tool_names = {t["function"]["name"].split("__")[-1] for t in first["tools"]}
    assert {"HassTurnOn", "HassTurnOff"} <= tool_names
    assert first["messages"][0]["role"] == "system"
    assert "Sei kurz." in first["messages"][0]["content"]
    # Exposed entities are known to the model (static prompt or live-context tool).
    assert "Wohnzimmer Licht" in first["messages"][0]["content"] or "GetLiveContext" in tool_names

    assert len(turn_on) == 1
    assert turn_on[0].data["entity_id"] == ["light.wohnzimmer"]
    # Second round trip contains the tool call and its result.
    assert [m["role"] for m in second["messages"]][-3:] == ["user", "assistant", "tool"]
    assert second["messages"][-2]["tool_calls"][0]["id"] == "call_1"
    assert second["messages"][-1]["tool_call_id"] == "call_1"


async def test_tool_loop_limit(hass: HomeAssistant, aioclient_mock) -> None:
    """A model that never stops calling tools yields a clear spoken error."""
    assert await async_setup_component(hass, "intent", {})
    entry = _entry(LAN, llm_hass_api=["assist"])
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/health", json={"status": True})
    call = {"type": "function", "function": {"name": "HassTurnOn", "arguments": "{}"}}
    aioclient_mock.post(
        f"{LAN}/api/chat/completions",
        json={"choices": [{"message": {"content": "", "tool_calls": [call]}}]},
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await conversation.async_converse(
        hass, "Licht an", None, Context(), language="de",
        agent_id="conversation.open_webui_http_192_168_1_10_3000",
    )
    assert result.response.response_type is intent.IntentResponseType.ERROR
    assert "zu vielen Schritten" in result.response.speech["plain"]["speech"]
    chats = [c for c in aioclient_mock.mock_calls if c[0].upper() == "POST"]
    assert len(chats) == MAX_TOOL_ITERATIONS


async def test_no_tools_without_llm_api(hass: HomeAssistant, aioclient_mock) -> None:
    """Without the option no tools are sent."""
    entry = _entry(LAN)
    entry.add_to_hass(hass)
    aioclient_mock.get(f"{LAN}/health", json={"status": True})
    aioclient_mock.post(
        f"{LAN}/api/chat/completions",
        json={"choices": [{"message": {"content": "Ich habe kein Tool."}}]},
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await conversation.async_converse(
        hass, "Hi", None, Context(), language="de",
        agent_id="conversation.open_webui_http_192_168_1_10_3000",
    )
    assert "tools" not in aioclient_mock.mock_calls[-1][2]


def test_clean_schema_removes_unsupported() -> None:
    """Unconvertible parts are dropped, required keys follow the properties."""
    from custom_components.openwebui import conversation as conv

    class _Unsupported:  # same class name as the markers of voluptuous_openapi and probatio
        pass

    unsupported = conv._UNSUPPORTED or _Unsupported()
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "weird": unsupported},
        "required": ["name", "weird"],
        "anyOf": [{"type": "string"}, unsupported],
    }
    assert conv._clean_schema(schema) == {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
        "anyOf": [{"type": "string"}],
    }


def test_format_tool_skips_unconvertible(monkeypatch) -> None:
    """A tool whose whole schema cannot be converted is skipped instead of breaking the request."""
    from custom_components.openwebui import conversation as conv

    class _Unsupported:  # same class name as in newer voluptuous_openapi
        pass

    class FakeTool(llm.Tool):
        name = "Weird"
        description = "x"

        async def async_call(self, hass, tool_input, llm_context):
            return {}

    monkeypatch.setattr(conv, "_schema_to_json", lambda *a, **kw: _Unsupported())
    assert conv._format_tool(FakeTool(), None) is None

    monkeypatch.setattr(
        conv, "_schema_to_json",
        lambda *a, **kw: {"type": "object", "properties": {"a": _Unsupported()}},
    )
    assert conv._format_tool(FakeTool(), None)["function"]["parameters"] == {
        "type": "object", "properties": {}
    }


def test_format_tool_probatio() -> None:
    """Home Assistant >= 2026.11 tools (probatio schemas) are converted."""
    probatio = pytest.importorskip("probatio")

    from custom_components.openwebui import conversation as conv

    class ProbatioTool(llm.Tool):
        name = "intent__HassTurnOn"
        description = "Turns on a device"
        parameters = probatio.Schema(
            {probatio.Optional("name"): str, probatio.Optional("area"): str}
        )

        async def async_call(self, hass, tool_input, llm_context):
            return {}

    class EmptyTool(ProbatioTool):
        name = "llm__GetDateTime"
        parameters = probatio.Schema({})

    spec = conv._format_tool(ProbatioTool(), None)
    assert spec["function"]["name"] == "intent__HassTurnOn"
    assert spec["function"]["parameters"]["properties"] == {
        "name": {"type": "string"}, "area": {"type": "string"}
    }
    assert conv._format_tool(EmptyTool(), None)["function"]["parameters"]["type"] == "object"
