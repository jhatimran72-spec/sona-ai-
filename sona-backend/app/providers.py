"""AI providers. The provider key is read on the server only and is never sent to the phone."""
from __future__ import annotations

from typing import Protocol

import httpx

from .config import Settings


class ProviderError(Exception):
    """The AI provider failed. The message is for server logs only, never for the phone."""


class ProviderTimeout(ProviderError):
    pass


class LLMProvider(Protocol):
    model: str

    async def complete(self, system: str, messages: list[dict], max_tokens: int) -> str: ...


class AnthropicProvider:
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self._key = settings.anthropic_api_key
        self.model = settings.model
        self._client = client or httpx.AsyncClient(timeout=settings.request_timeout_seconds)

    async def complete(self, system: str, messages: list[dict], max_tokens: int) -> str:
        try:
            response = await self._client.post(
                self.URL,
                headers={
                    "x-api-key": self._key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={"model": self.model, "max_tokens": max_tokens, "system": system, "messages": messages},
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeout("anthropic timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"anthropic transport error: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise ProviderError(f"anthropic status {response.status_code}")
        blocks = response.json().get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        if not text:
            raise ProviderError("anthropic returned no text")
        return text


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self._key = settings.openai_api_key
        self._base = settings.openai_base_url
        self.model = settings.openai_model
        self._client = client or httpx.AsyncClient(timeout=settings.request_timeout_seconds)

    async def complete(self, system: str, messages: list[dict], max_tokens: int) -> str:
        try:
            response = await self._client.post(
                f"{self._base}/chat/completions",
                headers={"Authorization": f"Bearer {self._key}", "content-type": "application/json"},
                json={
                    "model": self.model,
                    "max_tokens": max_tokens,
                    "messages": [{"role": "system", "content": system}, *messages],
                },
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeout("openai timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"openai transport error: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise ProviderError(f"openai status {response.status_code}")
        choices = response.json().get("choices", [])
        text = (choices[0].get("message", {}).get("content") or "").strip() if choices else ""
        if not text:
            raise ProviderError("openai returned no text")
        return text


def build_provider(settings: Settings) -> LLMProvider:
    if settings.provider == "openai":
        return OpenAICompatibleProvider(settings)
    return AnthropicProvider(settings)
