"""
Multi-AI router: selects from available providers and executes requests.
Uses at least two models when configured; can round-robin or choose by task type.
"""

import random
from typing import Any, Dict, List, Optional

from config.settings import AI_PROVIDERS
from integrations.base import BaseAIProvider
from integrations.openai_provider import OpenAIProvider
from integrations.ollama_provider import OllamaProvider
from integrations.anthropic_provider import AnthropicProvider


def _build_providers() -> List[BaseAIProvider]:
    """Build list of providers from config."""
    providers: List[BaseAIProvider] = []
    names = [p.strip().lower() for p in AI_PROVIDERS.split(",") if p.strip()]
    if "openai" in names:
        providers.append(OpenAIProvider())
    if "ollama" in names:
        providers.append(OllamaProvider())
    if "anthropic" in names:
        providers.append(AnthropicProvider())
    return providers


# Task specialization: which provider to prefer for which agent (by name)
TASK_SPECIALIZATION = {
    "coder": None,       # None = use round-robin
    "automation": None,
    "verifier": None,
    "orchestrator": None,
}


def _get_specialization_for_agent(agent_name: str) -> Optional[str]:
    """Return preferred provider name for agent (from env or default)."""
    import os
    key = f"AI_PROVIDER_{agent_name.upper()}"
    return os.getenv(key, TASK_SPECIALIZATION.get(agent_name))


class AIRouter:
    """
    Routes completion requests to one or more AI providers.
    Uses round-robin; can switch by task/agent via provider_name or get_provider_for_task.
    """

    def __init__(self, providers: Optional[List[BaseAIProvider]] = None):
        self._providers = providers or _build_providers()
        self._index = 0

    def available_providers(self) -> List[BaseAIProvider]:
        """Return only providers that are available (key set, endpoint up)."""
        return [p for p in self._providers if p.is_available()]

    def get_next_provider(self) -> Optional[BaseAIProvider]:
        """Round-robin among available providers."""
        available = self.available_providers()
        if not available:
            return None
        self._index = (self._index + 1) % len(available)
        return available[self._index]

    def get_primary(self) -> Optional[BaseAIProvider]:
        """Primary provider (first available)."""
        available = self.available_providers()
        return available[0] if available else None

    def get_provider_for_task(self, agent_type: str) -> Optional[BaseAIProvider]:
        """Dynamic switching: return preferred provider for this agent type."""
        preferred = _get_specialization_for_agent(agent_type)
        if preferred:
            p = next((x for x in self._providers if x.name == preferred and x.is_available()), None)
            if p:
                return p
        return self.get_next_provider() or self.get_primary()

    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2048,
        temperature: float = 0.2,
        provider_name: Optional[str] = None,
        agent_type: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """
        Complete using specified provider, task-specific provider, or next available.
        """
        if provider_name:
            provider = next((p for p in self._providers if p.name == provider_name and p.is_available()), None)
        elif agent_type:
            provider = self.get_provider_for_task(agent_type)
        else:
            provider = self.get_next_provider() or self.get_primary()
        if not provider:
            return ""
        return await provider.complete(messages, max_tokens=max_tokens, temperature=temperature, **kwargs)
