"""Core package: memory, persistence, security, logging, anti-hallucination, discovery, screen awareness."""

from core.logging_config import get_logger, log_action, setup_logging
from core.memory import AgentType, Command, Memory, Task, TaskStatus
from core.persistence import (
    load_state_json,
    restore_memory_from_json,
    save_state_json,
    save_state_sqlite,
    init_sqlite,
    load_state_sqlite,
    StoredState,
)
from core.security import (
    check_command_safe,
    check_path_safe,
    require_confirmation_for_destructive,
)
from core.context_memory import ContextMemory
from core.screen_awareness import get_screen_info, get_active_windows, get_screen_context_for_ai

__all__ = [
    "AgentType",
    "Command",
    "Memory",
    "Task",
    "TaskStatus",
    "StoredState",
    "get_logger",
    "log_action",
    "setup_logging",
    "load_state_json",
    "load_state_sqlite",
    "restore_memory_from_json",
    "save_state_json",
    "save_state_sqlite",
    "init_sqlite",
    "check_command_safe",
    "check_path_safe",
    "require_confirmation_for_destructive",
    "ContextMemory",
    "get_screen_info",
    "get_active_windows",
    "get_screen_context_for_ai",
]
