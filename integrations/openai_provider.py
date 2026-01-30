"""
OpenAI-compatible API provider (OpenAI, Azure, or local endpoints like LiteLLM).
"""

from typing import Any, Dict, List

import httpx

from config.settings import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL
from integrations.base import BaseAIProvider


class OpenAIProvider(BaseAIProvider):
    """OpenAI or OpenAI-compatible API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        self._api_key = api_key or OPENAI_API_KEY
        self._base_url = base_url or OPENAI_BASE_URL  # None means default OpenAI URL
        self._model = model or OPENAI_MODEL

    @property
    def name(self) -> str:
        return "openai"

    def is_available(self) -> bool:
        return bool(self._api_key)

    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> str:
        if not self._api_key:
            return ""
        url = (self._base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        payload: Dict[str, Any] = {
            "model": kwargs.get("model") or self._model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data.get("choices", [{}])[0]
        return (choice.get("message") or {}).get("content", "").strip()
