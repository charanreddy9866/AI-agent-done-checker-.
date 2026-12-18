"""Provider-independent access to a language model. Add a provider by implementing LLMProvider."""

import json
from typing import Any, Protocol

import httpx

from ..config import Settings

_MAX_RESPONSE = 200_000


class ProviderError(Exception):
    """The provider could not be reached or did not return usable JSON."""


class LLMProvider(Protocol):
    @property
    def model(self) -> str: ...

    def complete_json(self, system: str, user: str) -> dict[str, Any]: ...


class OpenAICompatibleProvider:
    """Works with any service that offers the OpenAI chat completions endpoint."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._timeout = timeout
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        payload = {
            "model": self._model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_object"},
        }
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(self._url, json=payload, headers=self._headers)
                response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            if not isinstance(content, str) or len(content) > _MAX_RESPONSE:
                raise ProviderError("The AI provider returned an unusable answer.")
            result = json.loads(content)
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                f"The AI provider answered with HTTP {error.response.status_code}."
            ) from error
        except httpx.HTTPError as error:
            raise ProviderError("The AI provider could not be reached.") from error
        except (ValueError, KeyError, IndexError, TypeError, RecursionError) as error:
            raise ProviderError("The AI provider returned an unusable answer.") from error
        if not isinstance(result, dict):
            raise ProviderError("The AI provider returned an unusable answer.")
        return result


def build_provider(settings: Settings) -> LLMProvider | None:
    if settings.llm_provider == "none":
        return None
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
    return OpenAICompatibleProvider(
        settings.llm_base_url, settings.llm_model, key, settings.llm_timeout_seconds
    )
