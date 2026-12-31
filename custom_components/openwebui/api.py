"""Minimal async client for the Open WebUI API.

Works for instances in the local network (e.g. http://192.168.1.10:3000) as well as
instances on the internet behind a reverse proxy (e.g. https://chat.example.com or
https://example.com/openwebui).
"""

from __future__ import annotations

import re
from typing import Any

import aiohttp
from yarl import URL

from .const import TIMEOUT_CHAT, TIMEOUT_DEFAULT

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class OpenWebUIError(Exception):
    """Base error."""


class CannotConnect(OpenWebUIError):
    """Host not reachable, timeout or unexpected response."""


class InvalidAuth(OpenWebUIError):
    """API key rejected."""


class SSLError(OpenWebUIError):
    """TLS certificate could not be verified."""


def normalize_url(raw: str) -> str:
    """Validate and normalize a base URL. Raises ValueError if invalid."""
    url = URL(raw.strip())
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError("invalid url")
    # Drop query/fragment and trailing slash, keep an optional path prefix.
    return str(url.with_query(None).with_fragment(None)).rstrip("/")


class OpenWebUIClient:
    """Open WebUI API client."""

    def __init__(self, session: aiohttp.ClientSession, base_url: str, api_key: str) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key

    @property
    def base_url(self) -> str:
        return self._base_url

    async def _request(
        self, method: str, path: str, timeout: int = TIMEOUT_DEFAULT, **kwargs: Any
    ) -> Any:
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        try:
            async with self._session.request(
                method,
                f"{self._base_url}{path}",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
                **kwargs,
            ) as resp:
                if resp.status in (401, 403):
                    raise InvalidAuth(f"HTTP {resp.status}")
                if resp.status >= 400:
                    raise CannotConnect(f"HTTP {resp.status}: {(await resp.text())[:200]}")
                try:
                    return await resp.json()
                except (aiohttp.ContentTypeError, ValueError) as err:
                    # Typical when a reverse proxy / auth portal answers with an HTML page.
                    raise CannotConnect(
                        f"Unexpected non-JSON response (content type {resp.content_type})"
                    ) from err
        except TypeError as err:
            # Payload could not be serialized to JSON.
            raise OpenWebUIError(f"Request could not be encoded: {err}") from err
        except aiohttp.ClientSSLError as err:
            raise SSLError(str(err)) from err
        except TimeoutError as err:
            raise CannotConnect("Timeout") from err
        except aiohttp.ClientError as err:
            raise CannotConnect(str(err)) from err

    async def async_health(self) -> bool:
        """Return True if the instance answers on /health."""
        data = await self._request("GET", "/health")
        return bool(data.get("status", True)) if isinstance(data, dict) else True

    async def async_get_models(self) -> list[dict[str, Any]]:
        """Return the models available to this API key."""
        data = await self._request("GET", "/api/models")
        models = data.get("data", []) if isinstance(data, dict) else data
        return [m for m in models if isinstance(m, dict) and m.get("id")]

    async def async_chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a chat completion request and return the assistant message.

        The returned dict has the OpenAI format: ``content`` (str, may be empty)
        and optionally ``tool_calls``.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        data = await self._request(
            "POST", "/api/chat/completions", timeout=TIMEOUT_CHAT, json=payload
        )
        try:
            message = dict(data["choices"][0]["message"])
        except (KeyError, IndexError, TypeError) as err:
            raise CannotConnect(f"Unexpected response format: {str(data)[:200]}") from err
        # Reasoning models may include their thoughts; they must not be read aloud.
        message["content"] = _THINK_RE.sub("", message.get("content") or "").strip()
        return message
