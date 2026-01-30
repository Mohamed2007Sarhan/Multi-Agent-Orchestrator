"""
Persistence layer: SQLite and JSON for storing state across restarts.
Enables resuming long-running tasks after restart.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import STATE_DB, STATE_JSON, ensure_dirs
from core.memory import Command, Memory, Task, TaskStatus
from pydantic import BaseModel

# Optional aiosqlite for async SQLite
try:
    import aiosqlite
    HAS_AIOSQLITE = True
except ImportError:
    HAS_AIOSQLITE = False


class StoredState(BaseModel):
    """Serializable state snapshot."""
    commands: List[Dict[str, Any]] = []
    tasks: List[Dict[str, Any]] = []
    updated_at: str = ""


def _task_to_dict(t: Task) -> Dict[str, Any]:
    return {
        "id": t.id,
        "description": t.description,
        "agent_type": t.agent_type.value,
        "status": t.status.value,
        "parent_command_id": t.parent_command_id,
        "result": t.result,
        "error": t.error,
        "retry_count": t.retry_count,
        "metadata": t.metadata,
    }


def _command_to_dict(c: Command) -> Dict[str, Any]:
    return {
        "id": c.id,
        "raw_input": c.raw_input,
        "tasks": [_task_to_dict(t) for t in c.tasks],
        "status": c.status.value,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }


def save_state_json(memory: Memory) -> None:
    """Save current state to JSON file (sync)."""
    ensure_dirs()
    commands = list(memory.commands.values())
    tasks = list(memory.tasks.values())
    state = StoredState(
        commands=[_command_to_dict(c) for c in commands],
        tasks=[_task_to_dict(t) for t in tasks],
        updated_at=datetime.utcnow().isoformat() + "Z",
    )
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        f.write(state.model_dump_json(indent=2))


def load_state_json() -> Optional[StoredState]:
    """Load state from JSON file if it exists."""
    if not STATE_JSON.exists():
        return None
    try:
        with open(STATE_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        return StoredState.model_validate(data)
    except Exception:
        return None


def restore_memory_from_json(memory: Memory, state: StoredState) -> None:
    """Populate memory from loaded state (only pending/in_progress for resume)."""
    memory.clear()
    for c in state.commands:
        cmd = Command(
            id=c["id"],
            raw_input=c["raw_input"],
            tasks=[],
            status=TaskStatus(c["status"]),
            created_at=c.get("created_at"),
            updated_at=c.get("updated_at"),
        )
        for t in c.get("tasks", []):
            task = Task(
                id=t["id"],
                description=t["description"],
                agent_type=t["agent_type"],
                status=TaskStatus(t["status"]),
                parent_command_id=t.get("parent_command_id"),
                result=t.get("result"),
                error=t.get("error"),
                retry_count=t.get("retry_count", 0),
                metadata=t.get("metadata", {}),
            )
            memory.tasks[task.id] = task
            cmd.tasks.append(task)
        memory.commands[cmd.id] = cmd


# ---------------------------------------------------------------------------
# SQLite persistence (optional, for richer querying)
# ---------------------------------------------------------------------------
def init_sqlite() -> None:
    """Create SQLite schema if using DB."""
    if not HAS_AIOSQLITE:
        return
    ensure_dirs()

    async def _init():
        async with aiosqlite.connect(STATE_DB) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS commands (
                    id TEXT PRIMARY KEY,
                    raw_input TEXT,
                    status TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    command_id TEXT,
                    description TEXT,
                    agent_type TEXT,
                    status TEXT,
                    result TEXT,
                    error TEXT,
                    retry_count INTEGER,
                    metadata TEXT,
                    updated_at TEXT,
                    FOREIGN KEY (command_id) REFERENCES commands(id)
                )
            """)
            await db.commit()

    asyncio.run(_init())


def save_state_sqlite(memory: "Memory") -> None:
    """Persist state to SQLite (sync wrapper)."""
    if not HAS_AIOSQLITE:
        return

    async def _save():
        async with aiosqlite.connect(STATE_DB) as db:
            await db.execute("DELETE FROM tasks")
            await db.execute("DELETE FROM commands")
            now = datetime.utcnow().isoformat() + "Z"
            for c in memory.commands.values():
                await db.execute(
                    "INSERT OR REPLACE INTO commands (id, raw_input, status, created_at, updated_at) VALUES (?,?,?,?,?)",
                    (c.id, c.raw_input, c.status.value, c.created_at or now, c.updated_at or now),
                )
                for t in c.tasks:
                    await db.execute(
                        """INSERT OR REPLACE INTO tasks
                           (id, command_id, description, agent_type, status, result, error, retry_count, metadata, updated_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (
                            t.id,
                            c.id,
                            t.description,
                            t.agent_type.value,
                            t.status.value,
                            json.dumps(t.result) if t.result else None,
                            t.error,
                            t.retry_count,
                            json.dumps(t.metadata),
                            now,
                        ),
                    )
            await db.commit()

    asyncio.run(_save())


def load_state_sqlite() -> Optional[StoredState]:
    """Load state from SQLite."""
    if not HAS_AIOSQLITE or not STATE_DB.exists():
        return None

    async def _load():
        async with aiosqlite.connect(STATE_DB) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT id, raw_input, status, created_at, updated_at FROM commands") as cur:
                rows = await cur.fetchall()
            commands = []
            for r in rows:
                cmd_id = r[0]
                async with db.execute(
                    "SELECT id, description, agent_type, status, result, error, retry_count, metadata FROM tasks WHERE command_id = ?",
                    (cmd_id,),
                ) as tcur:
                    task_rows = await tcur.fetchall()
                tasks = []
                for tr in task_rows:
                    tasks.append({
                        "id": tr[0],
                        "description": tr[1],
                        "agent_type": tr[2],
                        "status": tr[3],
                        "result": json.loads(tr[4]) if tr[4] else None,
                        "error": tr[5],
                        "retry_count": tr[6] or 0,
                        "metadata": json.loads(tr[7]) if tr[7] else {},
                        "parent_command_id": cmd_id,
                    })
                commands.append({
                    "id": cmd_id,
                    "raw_input": r[1],
                    "status": r[2],
                    "created_at": r[3],
                    "updated_at": r[4],
                    "tasks": tasks,
                })
            return StoredState(commands=commands, tasks=[], updated_at=datetime.utcnow().isoformat() + "Z")

    return asyncio.run(_load())
