"""
In-memory state for the current session: tasks, assignments, and context.
Used alongside persistence for fast access during execution.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentType(str, Enum):
    ORCHESTRATOR = "orchestrator"
    CODER = "coder"
    AUTOMATION = "automation"
    VERIFIER = "verifier"


class Task(BaseModel):
    """A single unit of work assigned to an agent."""
    id: str
    description: str
    agent_type: AgentType
    status: TaskStatus = TaskStatus.PENDING
    parent_command_id: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    retry_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Command(BaseModel):
    """A user command that may spawn multiple tasks."""
    id: str
    raw_input: str
    tasks: List[Task] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@dataclass
class Memory:
    """
    In-memory store for current run.
    Tracks commands, tasks, and allows lookup by id.
    """
    commands: Dict[str, Command] = field(default_factory=dict)
    tasks: Dict[str, Task] = field(default_factory=dict)

    def add_command(self, cmd: Command) -> None:
        self.commands[cmd.id] = cmd
        for t in cmd.tasks:
            self.tasks[t.id] = t

    def add_task(self, task: Task, command_id: Optional[str] = None) -> None:
        self.tasks[task.id] = task
        if command_id and command_id in self.commands:
            self.commands[command_id].tasks.append(task)

    def get_task(self, task_id: str) -> Optional[Task]:
        return self.tasks.get(task_id)

    def get_command(self, command_id: str) -> Optional[Command]:
        return self.commands.get(command_id)

    def update_task_status(self, task_id: str, status: TaskStatus, result: Optional[Dict] = None, error: Optional[str] = None) -> None:
        t = self.tasks.get(task_id)
        if t:
            t.status = status
            if result is not None:
                t.result = result
            if error is not None:
                t.error = error

    def pending_tasks(self) -> List[Task]:
        return [t for t in self.tasks.values() if t.status == TaskStatus.PENDING]

    def clear(self) -> None:
        self.commands.clear()
        self.tasks.clear()
