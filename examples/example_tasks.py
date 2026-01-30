"""
Example tasks demonstrating the Multi-Agent Orchestrator.
Run with: python -m examples.example_tasks
Or call run_example() from your code.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config.settings import ensure_dirs
from core.logging_config import setup_logging
from core.memory import Memory
from core.persistence import init_sqlite
from agents.orchestrator_agent import OrchestratorAgent
from integrations.router import AIRouter


def _no_confirm(_description: str) -> bool:
    """Skip confirmation for non-destructive examples."""
    return True


async def run_example_1_hello_script() -> dict:
    """
    Example 1: Ask the orchestrator to create a simple Python script.
    Expected flow: Orchestrator -> Coder (generate code) -> Automation (write files).
    """
    ensure_dirs()
    setup_logging("INFO")
    memory = Memory()
    orchestrator = OrchestratorAgent(
        memory=memory,
        ai_router=AIRouter(),
        confirm_callback=_no_confirm,
    )
    command = "Create a Python script named hello_example.py that prints 'Hello from the orchestrator' and add a docstring."
    print(f"Command: {command}\n")
    result = await orchestrator.process_command(command)
    print(f"Result: {result}")
    return result


async def run_example_2_coder_only() -> dict:
    """
    Example 2: Generate code without writing files (Coder only).
    """
    from agents.coder_agent import CoderAgent
    from core.memory import Task, AgentType
    ensure_dirs()
    setup_logging("INFO")
    coder = CoderAgent(ai_router=AIRouter())
    task = Task(
        id="example_coder_1",
        description="Write a small Python function that computes the factorial of n with type hints and docstring.",
        agent_type=AgentType.CODER,
    )
    result = await coder.execute(task)
    print("Coder result (no file write):", result.get("output"))
    return result


async def run_example_3_automation_file_and_shell() -> dict:
    """
    Example 3: Automation agent - create a file and run a safe command.
    """
    from agents.automation_agent import AutomationAgent
    from core.memory import Task, AgentType
    ensure_dirs()
    setup_logging("INFO")
    automation = AutomationAgent(confirm_callback=_no_confirm)
    # Task 1: write files
    task = Task(
        id="example_auto_1",
        description="Write example files",
        agent_type=AgentType.AUTOMATION,
        metadata={"action_type": "file_write"},
    )
    context = {
        "files": [
            {"path": str(_project_root / "data" / "example_greeting.txt"), "content": "Hello, this file was created by the Automation Agent.\n"},
        ],
    }
    result = await automation.execute(task, context=context)
    print("Automation (file write) result:", result)
    # Task 2: run allowed command (e.g. dir / Get-ChildItem)
    task2 = Task(
        id="example_auto_2",
        description="List current directory",
        agent_type=AgentType.AUTOMATION,
        metadata={"action_type": "terminal"},
    )
    context2 = {"command": "dir" if sys.platform == "win32" else "ls", "cwd": str(_project_root)}
    result2 = await automation.execute(task2, context=context2)
    print("Automation (terminal) result:", result2)
    return result2


async def run_example_4_full_orchestrator() -> dict:
    """
    Example 4: Full flow - natural language command that creates a utility script.
    """
    ensure_dirs()
    setup_logging("INFO")
    init_sqlite()
    memory = Memory()
    orchestrator = OrchestratorAgent(
        memory=memory,
        ai_router=AIRouter(),
        confirm_callback=_no_confirm,
    )
    command = "Create a Python script in the project root called greet.py that prints a greeting and the current date. Use well-documented code."
    print(f"Command: {command}\n")
    result = await orchestrator.process_command(command)
    print(f"Result: {result}")
    return result


def main() -> None:
    """Run the first example by default."""
    import os
    which = os.environ.get("EXAMPLE", "1")
    if which == "1":
        asyncio.run(run_example_1_hello_script())
    elif which == "2":
        asyncio.run(run_example_2_coder_only())
    elif which == "3":
        asyncio.run(run_example_3_automation_file_and_shell())
    elif which == "4":
        asyncio.run(run_example_4_full_orchestrator())
    else:
        asyncio.run(run_example_1_hello_script())


if __name__ == "__main__":
    main()
