"""
Launch the Multi-Agent Orchestrator with the floating GUI.
User commands are sent to the Orchestrator; progress is shown in the progress area.
"""

import asyncio
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config.settings import ensure_dirs
from core.logging_config import setup_logging
from core.persistence import init_sqlite
from core.memory import Memory
from agents.orchestrator_agent import OrchestratorAgent
from integrations.router import AIRouter
from gui.app import OrchestratorGUI


def _confirm_destructive(description: str) -> bool:
    """Default: allow destructive when running from GUI (user already submitted)."""
    return True


async def run_command(
    command: str,
    progress_callback=None,
    sandbox: bool = False,
) -> dict:
    """Run a single natural language command; progress_callback(event, data) for GUI updates."""
    ensure_dirs()
    memory = Memory()
    orchestrator = OrchestratorAgent(
        memory=memory,
        ai_router=AIRouter(),
        confirm_callback=_confirm_destructive,
        progress_callback=progress_callback,
    )
    return await orchestrator.process_command(
        command,
        sandbox=sandbox,
        use_error_prediction=True,
        use_discovery_on_fail=True,
    )


def main() -> None:
    setup_logging("INFO")
    ensure_dirs()
    init_sqlite()

    # Create GUI first; on_submit must return a coroutine (GUI runs it via asyncio in a thread).
    app = OrchestratorGUI(
        on_submit=lambda cmd: run_command(
            cmd,
            progress_callback=lambda e, d: app.emit_progress(e, d),
            sandbox=False,
        ),
        title="Multi-Agent Orchestrator",
        width=560,
        height=520,
        alpha=0.97,
        theme="dark",
    )
    app.run()


if __name__ == "__main__":
    main()
