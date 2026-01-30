"""
Base class for all agents. Provides common interface and logging.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from core.memory import Task, TaskStatus
from core.logging_config import get_logger, log_action


class BaseAgent(ABC):
    """Abstract base for Orchestrator, Coder, Automation, Verifier."""

    def __init__(self):
        self._logger = get_logger(self.__class__.__name__)

    @property
    @abstractmethod
    def agent_type(self) -> str:
        """Agent type identifier."""
        pass

    @abstractmethod
    async def execute(self, task: Task, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Execute the given task. Return a result dict with at least:
        - success: bool
        - output: str or dict
        - error: optional str
        """
        pass

    def _log_start(self, task_id: str, details: Optional[Dict] = None) -> None:
        log_action("task_start", self.agent_type, task_id, details, success=None)

    def _log_end(self, task_id: str, success: bool, details: Optional[Dict] = None) -> None:
        log_action("task_end", self.agent_type, task_id, details, success=success)
