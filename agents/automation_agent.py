"""
Automation Agent: executes tasks on the local machine.
- File creation, modification, deletion (safely, with whitelist)
- Optional GUI automation (mouse, keyboard, window focus)
- Terminal / PowerShell commands (whitelisted)
Uses safe defaults and verifies actions; logs everything.
"""

import asyncio
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import ALLOW_GUI_AUTOMATION, ALLOW_TERMINAL_COMMANDS, PROJECT_ROOT
from config.whitelist import is_command_allowed, is_path_allowed
from core.logging_config import get_logger, log_action
from core.security import check_command_safe, check_path_safe, require_confirmation_for_destructive
from core.memory import Task
from agents.base_agent import BaseAgent

logger = get_logger("AutomationAgent")

# Optional GUI
try:
    import pyautogui
    HAS_PYAUTOGUI = True
except ImportError:
    HAS_PYAUTOGUI = False


class AutomationAgent(BaseAgent):
    """Executes file and shell operations; optional GUI automation."""

    def __init__(self, confirm_callback=None):
        super().__init__()
        self._confirm_callback = confirm_callback
        if HAS_PYAUTOGUI:
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.5

    @property
    def agent_type(self) -> str:
        return "automation"

    async def execute(self, task: Task, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self._log_start(task.id, {"description": task.description})
        context = context or {}
        kind = (task.metadata or {}).get("action_type") or "file_write"

        try:
            if kind == "file_write" and context.get("files"):
                result = await self._execute_file_writes(task, context["files"])
            elif kind == "terminal" and context.get("command"):
                result = await self._execute_terminal(task, context["command"], context.get("cwd"), sandbox=sandbox)
            elif kind == "gui" and context.get("gui_action"):
                result = await self._execute_gui(task, context["gui_action"], sandbox=sandbox)
            elif kind == "file_delete" and context.get("path"):
                result = await self._execute_file_delete(task, context["path"], sandbox=sandbox)
            else:
                # Generic: treat task description as instruction and try file_write from context
                if context.get("files"):
                    result = await self._execute_file_writes(task, context["files"], sandbox=sandbox)
                else:
                    result = {"success": False, "output": {}, "error": "No files or command in context"}
            self._log_end(task.id, result.get("success", False), result)
            return result
        except Exception as e:
            logger.exception("Automation execute failed")
            self._log_end(task.id, False, {"error": str(e)})
            return {"success": False, "output": {}, "error": str(e)}

    async def _execute_file_writes(self, task: Task, files: List[Dict[str, Any]], sandbox: bool = False) -> Dict[str, Any]:
        """Write multiple files. Each item: {path, content}. If sandbox=True, only log planned actions."""
        written = []
        errors = []
        for f in files:
            path_str = f.get("path") or f.get("file_path")
            content = f.get("content", "")
            if not path_str:
                errors.append("Missing path in file spec")
                continue
            path = Path(path_str)
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            ok, err = check_path_safe(path, "write")
            if not ok:
                errors.append(err or "Path not allowed")
                continue
            if sandbox:
                written.append(f"[SANDBOX] would write: {path} ({len(content)} chars)")
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                path.write_text(content, encoding="utf-8")
                written.append(str(path))
            except Exception as e:
                errors.append(f"{path}: {e}")
        success = len(errors) == 0
        return {"success": success, "output": {"written": written, "errors": errors, "sandbox": sandbox}, "error": "; ".join(errors) if errors else None}

    async def _execute_file_delete(self, task: Task, path_str: str, sandbox: bool = False) -> Dict[str, Any]:
        """Delete a single file if allowed and confirmed. If sandbox=True, only log."""
        if sandbox:
            return {"success": True, "output": {"deleted": f"[SANDBOX] would delete: {path_str}", "sandbox": True}, "error": None}
        if not require_confirmation_for_destructive(task.id, task.description, self._confirm_callback):
            return {"success": False, "output": {}, "error": "Destructive action not confirmed"}
        path = Path(path_str)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        ok, err = check_path_safe(path, "delete")
        if not ok:
            return {"success": False, "output": {}, "error": err or "Path not allowed"}
        if not path.is_file():
            return {"success": False, "output": {}, "error": "Not a file or does not exist"}
        try:
            path.unlink()
            return {"success": True, "output": {"deleted": str(path)}, "error": None}
        except Exception as e:
            return {"success": False, "output": {}, "error": str(e)}

    async def _execute_terminal(self, task: Task, command: str, cwd: Optional[str] = None) -> Dict[str, Any]:
        """Run a single terminal/PowerShell command (whitelisted)."""
        if not ALLOW_TERMINAL_COMMANDS:
            return {"success": False, "output": {}, "error": "Terminal commands disabled in config"}
        ok, err = check_command_safe(command)
        if not ok:
            return {"success": False, "output": {}, "error": err or "Command not allowed"}
        work_dir = Path(cwd) if cwd else PROJECT_ROOT
        if not work_dir.is_absolute():
            work_dir = PROJECT_ROOT / work_dir
        ok, _ = check_path_safe(work_dir, "execute")
        if not ok:
            work_dir = PROJECT_ROOT
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(work_dir),
            )
            stdout, stderr = await proc.communicate()
            out_str = (stdout or b"").decode("utf-8", errors="replace")
            err_str = (stderr or b"").decode("utf-8", errors="replace")
            success = proc.returncode == 0
            return {
                "success": success,
                "output": {"stdout": out_str, "stderr": err_str, "returncode": proc.returncode},
                "error": None if success else err_str or f"Exit code {proc.returncode}",
            }
        except Exception as e:
            return {"success": False, "output": {}, "error": str(e)}

    async def _execute_gui(self, task: Task, gui_action: Dict[str, Any], sandbox: bool = False) -> Dict[str, Any]:
        """Perform GUI action (click, type, etc.) if allowed. If sandbox=True, only log."""
        if not ALLOW_GUI_AUTOMATION or not HAS_PYAUTOGUI:
            return {"success": False, "output": {}, "error": "GUI automation disabled or pyautogui not installed"}
        action = gui_action.get("action", "")
        if sandbox:
            return {"success": True, "output": {"action": f"[SANDBOX] would {action}", "sandbox": True}, "error": None}
        try:
            if action == "click":
                x, y = gui_action.get("x", 0), gui_action.get("y", 0)
                pyautogui.click(x, y)
                return {"success": True, "output": {"action": "click", "x": x, "y": y}, "error": None}
            if action == "type":
                text = gui_action.get("text", "")
                pyautogui.write(text)
                return {"success": True, "output": {"action": "type", "length": len(text)}, "error": None}
            return {"success": False, "output": {}, "error": f"Unknown GUI action: {action}"}
        except Exception as e:
            return {"success": False, "output": {}, "error": str(e)}
