"""
Context Memory Layer (optional): stores facts and context for AI without
influencing decision-making. Read-only injection into prompts for consistency.
"""

from collections import deque
from typing import Any, Dict, List, Optional

from core.logging_config import get_logger

logger = get_logger("context_memory")

# Max items to keep (FIFO)
CONTEXT_MEMORY_MAX_ITEMS = int(__import__("os").environ.get("CONTEXT_MEMORY_MAX_ITEMS", "50"))


class ContextMemory:
    """
    Optional memory that tracks facts and context (e.g. user preferences,
    discovered info) and is injected read-only into AI prompts.
    Does not override agent decisions; only adds context.
    """

    def __init__(self, max_items: int = CONTEXT_MEMORY_MAX_ITEMS):
        self._items: deque = deque(maxlen=max_items)
        self._max_items = max_items

    def add(self, key: str, value: Any, source: str = "system") -> None:
        """Add a fact or context item."""
        self._items.append({"key": key, "value": value, "source": source})

    def get_recent(self, n: int = 20) -> List[Dict[str, Any]]:
        """Return the n most recent items (for prompt injection)."""
        return list(self._items)[-n:]

    def format_for_prompt(self, max_chars: int = 1500) -> str:
        """Format recent context as a string for AI prompt."""
        recent = self.get_recent()
        if not recent:
            return ""
        parts = ["Context (read-only, do not override decisions):"]
        total = len("Context (read-only):\n")
        for item in reversed(recent):
            line = f"  - {item['key']}: {str(item['value'])[:200]}"
            if total + len(line) > max_chars:
                break
            parts.append(line)
            total += len(line)
        return "\n".join(parts)

    def clear(self) -> None:
        """Clear all stored context."""
        self._items.clear()
