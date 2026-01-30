"""
Orchestrator Agent: central brain that receives natural language commands,
breaks them into tasks, and assigns tasks to Coder, Automation, and Verifier agents.
Uses AI to decide task decomposition and assignment.
"""

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from config.settings import MAX_RETRIES_PER_TASK
from core.memory import AgentType, Command, Memory, Task, TaskStatus
from core.logging_config import get_logger, log_action
from core.persistence import save_state_json, save_state_sqlite
from core.anti_hallucination import validate_task_spec
from core.discovery import discover
from core.screen_awareness import get_screen_context_for_ai
from agents.base_agent import BaseAgent
from agents.coder_agent import CoderAgent
from agents.automation_agent import AutomationAgent
from agents.verifier_agent import VerifierAgent
from agents.error_predictor import ErrorPredictor
from integrations.router import AIRouter

logger = get_logger("OrchestratorAgent")


class OrchestratorAgent(BaseAgent):
    """
    Central orchestrator: parses user command, creates tasks via AI,
    dispatches to Coder/Automation/Verifier, and persists state.
    """

    def __init__(
        self,
        memory: Optional[Memory] = None,
        ai_router: Optional[AIRouter] = None,
        confirm_callback=None,
        progress_callback=None,
    ):
        super().__init__()
        self._memory = memory or Memory()
        self._ai = ai_router or AIRouter()
        self._coder = CoderAgent(ai_router=self._ai)
        self._automation = AutomationAgent(confirm_callback=confirm_callback)
        self._verifier = VerifierAgent(memory=self._memory, ai_router=self._ai)
        self._error_predictor = ErrorPredictor(ai_router=self._ai)
        self._progress_callback = progress_callback
        self._agent_map = {
            AgentType.CODER: self._coder,
            AgentType.AUTOMATION: self._automation,
            AgentType.VERIFIER: self._verifier,
        }

    @property
    def agent_type(self) -> str:
        return "orchestrator"

    @property
    def memory(self) -> Memory:
        return self._memory

    async def execute(self, task: Task, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Orchestrator typically runs as the entry; single 'task' is the user command."""
        # This is used when orchestrator is invoked as an agent; normally we use process_command.
        return await self.process_command(task.description, command_id=task.id)

    def _emit_progress(self, event: str, data: Optional[Dict[str, Any]] = None) -> None:
        if self._progress_callback:
            try:
                self._progress_callback(event, data or {})
            except Exception:
                pass

    async def process_command(
        self,
        raw_input: str,
        command_id: Optional[str] = None,
        confirm_callback=None,
        sandbox: bool = False,
        use_error_prediction: bool = True,
        use_discovery_on_fail: bool = True,
    ) -> Dict[str, Any]:
        """
        Main entry: receive natural language command, break into tasks, assign and run.
        Returns summary with command_id, tasks created, and final status.
        """
        command_id = command_id or f"cmd_{uuid.uuid4().hex[:12]}"
        log_action("command_received", self.agent_type, command_id, {"raw_input": raw_input[:200]})
        self._emit_progress("stage", {"stage": "Decomposing command..."})

        # Optional: add screen context for UI-aware tasks
        screen_ctx = get_screen_context_for_ai()
        tasks_spec = await self._decompose_command(raw_input, extra_context=screen_ctx)
        if not tasks_spec and use_discovery_on_fail:
            self._emit_progress("stage", {"stage": "Discovery: searching for context..."})
            discovery_result = await discover(raw_input[:200], use_web=True, use_local=True)
            if discovery_result.get("formatted_context"):
                tasks_spec = await self._decompose_command(raw_input, extra_context=discovery_result["formatted_context"])
        if not tasks_spec:
            log_action("command_failed", self.agent_type, command_id, {"reason": "decompose_failed"}, success=False)
            self._emit_progress("error", {"message": "Failed to decompose command"})
            return {"success": False, "command_id": command_id, "error": "Failed to decompose command", "tasks": []}
        # Anti-hallucination: validate each task spec
        validated_specs = []
        for spec in tasks_spec:
            ok, err = validate_task_spec(spec)
            if ok:
                validated_specs.append(spec)
            else:
                logger.warning("task_spec_rejected", spec=spec, reason=err)
        tasks_spec = validated_specs if validated_specs else tasks_spec
        # Error prediction (optional)
        if use_error_prediction and tasks_spec:
            self._emit_progress("stage", {"stage": "Reviewing plan for risks..."})
            review = await self._error_predictor.review_plan(raw_input, tasks_spec)
            if review.get("risks"):
                self._emit_progress("ai_response", {"text": "Risks: " + "; ".join(review["risks"][:3])})
            if review.get("reorder") and isinstance(review["reorder"], list) and len(review["reorder"]) == len(tasks_spec):
                tasks_spec = [tasks_spec[i] for i in review["reorder"] if 0 <= i < len(tasks_spec)]

        now = datetime.utcnow().isoformat() + "Z"
        command = Command(
            id=command_id,
            raw_input=raw_input,
            tasks=[],
            status=TaskStatus.IN_PROGRESS,
            created_at=now,
            updated_at=now,
        )
        task_models: List[Task] = []
        for i, spec in enumerate(tasks_spec):
            task_id = f"{command_id}_task_{i}_{uuid.uuid4().hex[:6]}"
            try:
                agent_type = AgentType(spec.get("agent", "automation"))
            except ValueError:
                agent_type = AgentType.AUTOMATION
            t = Task(
                id=task_id,
                description=spec.get("description", ""),
                agent_type=agent_type,
                status=TaskStatus.PENDING,
                parent_command_id=command_id,
                metadata=spec,
            )
            task_models.append(t)
            command.tasks.append(t)
            self._memory.add_task(t, command_id)
        self._memory.add_command(command)
        save_state_json(self._memory)
        try:
            save_state_sqlite(self._memory)
        except Exception:
            pass

        # Execute tasks in order; pass context between them (e.g. coder output -> automation)
        context: Dict[str, Any] = {"sandbox": sandbox}
        total_tasks = len(task_models)
        self._emit_progress("task_progress", {"total": total_tasks, "completed": 0})
        for idx, task in enumerate(task_models):
            self._emit_progress("agent", {"agent": task.agent_type.value})
            self._emit_progress("stage", {"stage": task.description[:80] + "..." if len(task.description) > 80 else task.description})
            agent = self._agent_map.get(task.agent_type)
            if not agent:
                self._memory.update_task_status(task.id, TaskStatus.FAILED, error="Unknown agent type")
                continue
            result = None
            for attempt in range(MAX_RETRIES_PER_TASK + 1):
                self._memory.update_task_status(task.id, TaskStatus.IN_PROGRESS)
                save_state_json(self._memory)
                result = await agent.execute(task, context=context)
                context["agent_result"] = result
                context["last_task_id"] = task.id
                if result.get("files"):
                    context["files"] = result["files"]
                if result.get("output") and isinstance(result["output"], dict) and result["output"].get("files"):
                    context["files"] = result["output"]["files"]
                if result.get("success"):
                    self._memory.update_task_status(task.id, TaskStatus.COMPLETED, result=result)
                    completed_so_far = sum(1 for t in task_models if self._memory.get_task(t.id) and self._memory.get_task(t.id).status == TaskStatus.COMPLETED)
                    self._emit_progress("task_progress", {"total": total_tasks, "completed": completed_so_far})
                    break
                self._memory.update_task_status(task.id, TaskStatus.FAILED, error=result.get("error", "Unknown error"))
                verifier_result = await self._verifier.execute(task, context={"agent_result": result})
                if not verifier_result.get("output", {}).get("retry_scheduled") or attempt >= MAX_RETRIES_PER_TASK - 1:
                    break
                # Retry: verifier already incremented retry_count and set status to PENDING
            save_state_json(self._memory)
            try:
                save_state_sqlite(self._memory)
            except Exception:
                pass

        # Final status
        completed = sum(1 for t in task_models if self._memory.get_task(t.id) and self._memory.get_task(t.id).status == TaskStatus.COMPLETED)
        failed = sum(1 for t in task_models if self._memory.get_task(t.id) and self._memory.get_task(t.id).status == TaskStatus.FAILED)
        command.status = TaskStatus.COMPLETED if failed == 0 else TaskStatus.FAILED
        command.updated_at = datetime.utcnow().isoformat() + "Z"
        save_state_json(self._memory)
        try:
            save_state_sqlite(self._memory)
        except Exception:
            pass

        log_action("command_finished", self.agent_type, command_id, {"completed": completed, "failed": failed}, success=(failed == 0))
        return {
            "success": failed == 0,
            "command_id": command_id,
            "tasks": [{"id": t.id, "status": self._memory.get_task(t.id).status.value if self._memory.get_task(t.id) else "unknown"} for t in task_models],
            "completed": completed,
            "failed": failed,
        }

    async def _decompose_command(self, raw_input: str, extra_context: str = "") -> List[Dict[str, Any]]:
        """Use AI to break command into a list of task specs: [{agent, description}, ...]."""
        user_content = raw_input
        if extra_context:
            user_content = raw_input + "\n\nContext (optional):\n" + extra_context[:1500]
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a task planner. Given a user command, output a JSON array of tasks. "
                    "Each task is an object with: \"agent\" (one of: coder, automation, verifier), "
                    "\"description\" (clear instruction). "
                    "Use 'coder' when the user wants code written or files generated. "
                    "Use 'automation' when the user wants files created/modified/deleted or commands run. "
                    "Use 'verifier' only when you need to verify something after another task. "
                    "Order: typically coder first (to generate content), then automation (to write files/run commands). "
                    "Output only the JSON array, no markdown or extra text."
                ),
            },
            {"role": "user", "content": user_content},
        ]
        raw = await self._ai.complete(messages, max_tokens=1024, temperature=0.1, agent_type="orchestrator")
        return self._parse_tasks_json(raw)

    def _parse_tasks_json(self, raw: str) -> List[Dict[str, Any]]:
        """Parse AI response into list of task specs."""
        if not raw or not raw.strip():
            return []
        text = raw.strip()
        if "```" in text:
            start = text.find("[")
            end = text.rfind("]") + 1
            if start >= 0 and end > start:
                text = text[start:end]
        try:
            data = json.loads(text)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and "tasks" in data:
                return data["tasks"]
            return []
        except json.JSONDecodeError:
            return []
