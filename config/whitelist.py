"""
Security whitelists: allowed commands, paths, and patterns.
All automation actions are checked against these before execution.
"""

import os
from pathlib import Path
from typing import FrozenSet, List, Optional, Set

from config.settings import PROJECT_ROOT

# ---------------------------------------------------------------------------
# Allowed terminal / PowerShell commands (lowercase for comparison)
# Add or remove as needed for your environment.
# ---------------------------------------------------------------------------
ALLOWED_COMMANDS: FrozenSet[str] = frozenset({
    "python", "python3", "py",
    "pip", "pip3",
    "node", "npm", "npx",
    "git", "git status", "git log", "git diff", "git branch", "git add", "git commit", "git push", "git pull",
    "dir", "ls", "Get-ChildItem", "Get-Location", "cd", "pwd",
    "echo", "Write-Output",
    "type", "cat", "Get-Content",
    "mkdir", "New-Item", "md",
    "copy", "Copy-Item", "cp",
    "move", "Move-Item", "mv",
    "del", "Remove-Item", "rm",
    "where", "which", "Get-Command",
    "dotnet", "cargo", "go",
    "chcp", "cls", "clear",
})

# Commands that are NEVER allowed (destructive or dangerous)
BLOCKED_COMMANDS: FrozenSet[str] = frozenset({
    "format", "diskpart", "rmdir", "rd", "shutdown", "restart", "reboot",
    "reg", "regedit", "bcdedit", "wmic", "wmic os where",
    "curl", "Invoke-WebRequest", "iwr", "wget",  # Can be enabled in whitelist if needed
})

# ---------------------------------------------------------------------------
# Allowed base paths for file operations (must be under these)
# ---------------------------------------------------------------------------
def _allowed_base_paths() -> List[Path]:
    return [
        PROJECT_ROOT,
        Path.home() / "Desktop",
        Path.home() / "Documents",
        Path.cwd(),
    ]


def is_path_allowed(path: Path) -> bool:
    """Return True if the path is under an allowed base path."""
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        return False
    for base in _allowed_base_paths():
        try:
            base_resolved = base.resolve()
            if resolved == base_resolved or str(resolved).startswith(str(base_resolved) + os.sep):
                return True
        except (OSError, RuntimeError):
            continue
    return False


def is_command_allowed(command_line: str) -> bool:
    """
    Check if a command line is allowed.
    Uses the first token as command (handles 'python -c' etc.).
    """
    if not command_line or not command_line.strip():
        return False
    parts = command_line.strip().split()
    if not parts:
        return False
    cmd = parts[0].lower()
    if cmd in BLOCKED_COMMANDS:
        return False
    if cmd in ALLOWED_COMMANDS:
        return True
    # Allow full line match for compound commands
    line_lower = command_line.strip().lower()
    if line_lower in BLOCKED_COMMANDS:
        return False
    for allowed in ALLOWED_COMMANDS:
        if " " in allowed and line_lower.startswith(allowed):
            return True
    return False


def get_allowed_commands_list() -> List[str]:
    """Return sorted list of allowed commands for display."""
    return sorted(ALLOWED_COMMANDS)
