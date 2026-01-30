"""
Anthropic Claude API provider.
"""

from typing import Any, Dict, List

from config.settings import ANTHROPIC_API_KEY, ANTHROPIC_MODEL
from integrations.base import BaseAIProvider

try:
    import anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False


class AnthropicProvider(BaseAIProvider):
    """Anthropic Claude API."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self._api_key = api_key or ANTHROPIC_API_KEY
        self._model = model or ANTHROPIC_MODEL

    @property
    def name(self) -> str:
        return "anthropic"

    def is_available(self) -> bool:
        return bool(HAS_ANTHROPIC and self._api_key)

    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> str:
        if not HAS_ANTHROPIC or not self._api_key:
            return ""
        # Convert OpenAI-style messages to Anthropic format (system + user/assistant)
        system = ""
        anthropic_messages: List[Dict[str, str]] = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                system = content
            else:
                anthropic_messages.append({"role": "user" if role == "user" else "assistant", "content": content})
        client = anthropic.AsyncAnthropic(api_key=self._api_key)
        model = kwargs.get("model") or self._model
        resp = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system or None,
            messages=anthropic_messages,
            temperature=temperature,
        )
        text = (resp.content[0].text if resp.content else "") or ""
        return text.strip()
