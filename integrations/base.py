"""
Base interface for AI providers. All providers implement this interface
so the orchestrator can use multiple models interchangeably.
"""

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional


class BaseAIProvider(ABC):
    """Abstract base for AI/LLM providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g. 'openai', 'ollama')."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if API key / endpoint is configured and reachable."""
        pass

    @abstractmethod
    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> str:
        """Send messages and return the assistant reply as text."""
        pass

    async def complete_stream(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Optional: stream tokens. Default implementation uses complete()."""
        result = await self.complete(messages, max_tokens=max_tokens, temperature=temperature, **kwargs)
        yield result
