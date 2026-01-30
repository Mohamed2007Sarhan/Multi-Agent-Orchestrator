"""
Multi-Agent AI Orchestrator - Main entry point.
Run with: python main.py "your natural language command"
Or: python main.py --resume  (resume from last saved state)
"""

import asyncio
import sys
from pathlib import Path

# Ensure project root is on path
_project_root = Path(__file__).resolve().parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config.settings import ensure_dirs
from core.logging_config import setup_logging
from core.persistence import init_sqlite, load_state_json, restore_memory_from_json, save_state_json
from core.memory import Memory
from agents.orchestrator_agent import OrchestratorAgent
from integrations.router import AIRouter


def _confirm_destructive(description: str) -> bool:
    """Default confirmation callback for destructive actions. Override for GUI."""
    print(f"\n[CONFIRM] Destructive action: {description[:200]}")
    return input("Proceed? (yes/no): ").strip().lower() == "yes"


async def run_command(command: str, memory: Memory | None = None, confirm_callback=None) -> dict:
    """Run a single natural language command through the orchestrator."""
    ensure_dirs()
    memory = memory or Memory()
    orchestrator = OrchestratorAgent(
        memory=memory,
        ai_router=AIRouter(),
        confirm_callback=confirm_callback or _confirm_destructive,
    )
    return await orchestrator.process_command(command)


async def run_resume(memory: Memory | None = None) -> dict:
    """Resume from last saved state (JSON). Pending/in_progress tasks are re-queued."""
    ensure_dirs()
    state = load_state_json()
    if not state or not state.commands:
        return {"success": False, "error": "No saved state to resume"}
    memory = memory or Memory()
    restore_memory_from_json(memory, state)
    # Re-run the last in-progress command (simplified: run first pending command's parent)
    pending = memory.pending_tasks()
    if not pending:
        return {"success": False, "error": "No pending tasks in saved state"}
    # Run orchestrator with the parent command's raw_input again (full re-run)
    cmd_id = pending[0].parent_command_id
    cmd = memory.get_command(cmd_id) if cmd_id else None
    if not cmd:
        return {"success": False, "error": "Could not find parent command"}
    orchestrator = OrchestratorAgent(memory=memory, ai_router=AIRouter(), confirm_callback=_confirm_destructive)
    return await orchestrator.process_command(cmd.raw_input, command_id=cmd_id)


def main() -> None:
    import click
    setup_logging()
    ensure_dirs()
    init_sqlite()

    @click.command()
    @click.option("--resume", is_flag=True, help="Resume from last saved state")
    @click.option("--command", "-c", default=None, help="Natural language command (or pass as argument)")
    @click.argument("command_text", required=False)
    def cli(resume: bool, command: str | None, command_text: str | None) -> None:
        cmd = command or command_text
        if resume:
            result = asyncio.run(run_resume())
        elif cmd:
            result = asyncio.run(run_command(cmd))
        else:
            click.echo("Usage: python main.py \"your command\"  OR  python main.py --resume")
            click.echo("Example: python main.py \"Create a Python script that prints hello world\"")
            return
        click.echo(f"Result: {result}")

    cli()


if __name__ == "__main__":
    main()
