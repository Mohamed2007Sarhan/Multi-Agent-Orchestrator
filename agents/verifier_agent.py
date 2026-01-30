"""
Verifier Agent: monitors results, logs errors, and retries failed tasks safely.
Uses configurable max retries and optional AI to decide retry strategy.
"""

from typing import Any, Dict, List, Optional

from config.settings import MAX_RETRIES_PER_TASK
from core.memory import Memory, Task, TaskStatus
from core.logging_config import get_logger, log_action
from agents.base_agent import BaseAgent
from integrations.router import AIRouter

logger = get_logger("VerifierAgent")


class VerifierAgent(BaseAgent):
    """Verifies task outcomes and triggers retries when appropriate."""

    def __init__(self, memory: Optional[Memory] = None, ai_router: Optional[AIRouter] = None):
        super().__init__()
        self._memory = memory
        self._ai = ai_router or AIRouter()

    @property
    def agent_type(self) -> str:
        return "verifier"

    async def execute(self, task: Task, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Verifier typically runs after another agent. Context should include:
        - agent_result: result dict from the agent that ran the task
        - task_id, etc.
        """
        self._log_start(task.id, {"description": task.description})
        context = context or {}
        agent_result = context.get("agent_result") or {}
        success = agent_result.get("success", False)
        error = agent_result.get("error")
        output = agent_result.get("output", {})

        if success:
            self._log_end(task.id, True, {"verified": True})
            return {"success": True, "output": {"verified": True, "result": agent_result}, "error": None}

        # Failure: check retry count
        retry_count = task.retry_count
        if retry_count >= MAX_RETRIES_PER_TASK:
            self._log_end(task.id, False, {"reason": "max_retries_exceeded", "retry_count": retry_count})
            return {
                "success": False,
                "output": {"verified": False, "reason": "max_retries_exceeded", "retry_count": retry_count},
                "error": error,
            }

        # Optionally use AI to decide whether to retry
        should_retry = await self._should_retry(task, error, output)
        if not should_retry:
            self._log_end(task.id, False, {"reason": "retry_not_recommended"})
            return {"success": False, "output": {"verified": False, "retry": False}, "error": error}

        # Mark task for retry (orchestrator will re-queue)
        if self._memory:
            self._memory.update_task_status(task.id, TaskStatus.PENDING, error=error)
            t = self._memory.get_task(task.id)
            if t:
                t.retry_count = retry_count + 1
        self._log_end(task.id, True, {"action": "retry_scheduled", "retry_count": retry_count + 1})
        return {
            "success": True,
            "output": {"verified": False, "retry_scheduled": True, "retry_count": retry_count + 1},
            "error": None,
        }

    async def _should_retry(self, task: Task, error: Optional[str], output: Any) -> bool:
        """Decide if we should retry. Can use AI for nuanced decisions."""
        # Default: retry on transient-looking errors
        if not error:
            return False
        transient_keywords = ["timeout", "connection", "temporarily", "retry", "busy", "rate limit"]
        if any(k in error.lower() for k in transient_keywords):
            return True
        # Optional: ask AI
        try:
            messages = [
                {"role": "system", "content": "Answer only YES or NO. Should we retry this failed task?"},
                {"role": "user", "content": f"Task: {task.description}\nError: {error}\nOutput: {output}"},
            ]
            reply = (await self._ai.complete(messages, max_tokens=10, temperature=0)).strip().upper()
            return "YES" in reply
        except Exception:
            return True  # Default to retry on doubt
