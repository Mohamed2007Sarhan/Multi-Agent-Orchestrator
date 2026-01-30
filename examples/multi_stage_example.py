"""
Multi-stage example: write a program, execute automation, track progress, handle errors.
Demonstrates the AI's ability to plan → execute → verify → adjust.
"""

import asyncio
import os
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config.settings import ensure_dirs
from core.logging_config import setup_logging
from core.memory import Memory
from core.persistence import init_sqlite
from core.screen_awareness import get_screen_info, get_active_windows
from agents.orchestrator_agent import OrchestratorAgent
from integrations.router import AIRouter


def _no_confirm(_):
    return True


def progress_print(event: str, data: dict) -> None:
    """Print progress to console (simulates GUI progress area)."""
    if event == "stage":
        print(f"  [Stage] {data.get('stage', '')}")
    elif event == "agent":
        print(f"  [Agent] {data.get('agent', '')}")
    elif event == "task_progress":
        t, c = data.get("total", 0), data.get("completed", 0)
        print(f"  [Progress] {c}/{t} tasks")
    elif event == "ai_response":
        print(f"  [AI] {str(data.get('text', ''))[:120]}...")
    elif event == "error":
        print(f"  [Error] {data.get('message', '')}")


async def run_multi_stage() -> None:
    """
    Multi-stage flow:
    1. Screen awareness on startup
    2. Orchestrator receives command: write a script + run it
    3. Progress and errors are reported
    4. Verifier and retries handle failures
    """
    setup_logging("INFO")
    ensure_dirs()
    init_sqlite()

    # 1. Screen awareness (on startup)
    info = get_screen_info()
    windows = get_active_windows()
    print("Screen:", info.get("width"), "x", info.get("height"))
    print("Active windows:", len(windows))
    for w in windows[:3]:
        print("  -", w.get("title", "")[:50])

    # 2. Run a multi-step command
    memory = Memory()
    orchestrator = OrchestratorAgent(
        memory=memory,
        ai_router=AIRouter(),
        confirm_callback=_no_confirm,
        progress_callback=progress_print,
    )

    command = (
        "Create a Python script named data/hello_multi.py that prints 'Multi-stage demo' and the current date. "
        "Then list the contents of the data folder."
    )
    print("\nCommand:", command)
    print("---")

    result = await orchestrator.process_command(
        command,
        sandbox=False,
        use_error_prediction=True,
        use_discovery_on_fail=True,
    )

    print("---")
    print("Result:", result)
    print("Success:", result.get("success"))
    if result.get("tasks"):
        for t in result["tasks"]:
            print("  Task:", t.get("id", ""), t.get("status", ""))


def main() -> None:
    asyncio.run(run_multi_stage())


if __name__ == "__main__":
    main()
