"""
Security layer: validates actions before execution, enforces whitelists,
and requires confirmation for destructive operations.
"""

from pathlib import Path
from typing import Callable, Optional

from config.settings import REQUIRE_CONFIRMATION_DESTRUCTIVE
from config.whitelist import is_command_allowed, is_path_allowed
from core.logging_config import get_logger, log_action

logger = get_logger("security")

# Destructive actions that require explicit confirmation
DESTRUCTIVE_ACTIONS = {"delete", "remove", "rm", "unlink", "overwrite", "format", "drop"}


def check_path_safe(path: Path, operation: str = "access") -> tuple[bool, Optional[str]]:
    """
    Return (True, None) if path is allowed; (False, reason) otherwise.
    """
    if not path or not str(path).strip():
        return False, "Empty path"
    try:
        p = Path(path).resolve()
    except (OSError, RuntimeError) as e:
        return False, str(e)
    if not is_path_allowed(p):
        return False, f"Path not in whitelist: {p}"
    return True, None


def check_command_safe(command: str) -> tuple[bool, Optional[str]]:
    """Return (True, None) if command is allowed; (False, reason) otherwise."""
    if not command or not command.strip():
        return False, "Empty command"
    if not is_command_allowed(command):
        return False, f"Command not in whitelist: {command[:100]}"
    return True, None


def is_destructive_description(description: str) -> bool:
    """Heuristic: check if a task description suggests destructive action."""
    lower = description.lower()
    return any(d in lower for d in DESTRUCTIVE_ACTIONS)


def require_confirmation_for_destructive(
    task_id: str,
    description: str,
    confirm_callback: Optional[Callable[[str], bool]] = None,
) -> bool:
    """
    If REQUIRE_CONFIRMATION_DESTRUCTIVE is True and the task looks destructive,
    require confirmation via confirm_callback. Return True if safe to proceed.
    """
    if not REQUIRE_CONFIRMATION_DESTRUCTIVE:
        return True
    if not is_destructive_description(description):
        return True
    if confirm_callback is None:
        # No callback: deny by default when destructive
        log_action("destructive_denied_no_callback", "security", task_id, {"description": description}, success=False)
        return False
    if confirm_callback(description):
        log_action("destructive_confirmed", "security", task_id, {"description": description}, success=True)
        return True
    log_action("destructive_rejected", "security", task_id, {"description": description}, success=False)
    return False
