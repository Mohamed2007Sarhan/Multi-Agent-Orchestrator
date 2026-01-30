"""
Ollama local LLM provider. No API key required; runs against local Ollama server.
"""

from typing import Any, Dict, List

import httpx

from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL
from integrations.base import BaseAIProvider


class OllamaProvider(BaseAIProvider):
    """Ollama local API (e.g. llama3, mistral)."""

    def __init__(self, base_url: str | None = None, model: str | None = None):
        self._base_url = (base_url or OLLAMA_BASE_URL).rstrip("/")
        self._model = model or OLLAMA_MODEL

    @property
    def name(self) -> str:
        return "ollama"

    def is_available(self) -> bool:
        try:
            with httpx.Client(timeout=2.0) as client:
                r = client.get(f"{self._base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> str:
        model = kwargs.get("model") or self._model
        # Ollama chat API
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"num_predict": max_tokens, "temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(f"{self._base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        return (data.get("message") or {}).get("content", "").strip()
