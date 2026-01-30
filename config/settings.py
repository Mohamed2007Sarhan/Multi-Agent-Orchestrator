"""
Application settings and configuration.
Loads from environment and .env; provides typed access to all config.
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
STATE_DB = DATA_DIR / "orchestrator_state.db"
STATE_JSON = DATA_DIR / "orchestrator_state.json"

# ---------------------------------------------------------------------------
# AI Providers (at least two for multi-AI integration)
# ---------------------------------------------------------------------------
OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL: Optional[str] = os.getenv("OPENAI_BASE_URL")  # For local/compatible endpoints
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

# Local Ollama (no API key needed)
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2")

# Which providers to use (comma-separated: openai, anthropic, ollama)
AI_PROVIDERS: str = os.getenv("AI_PROVIDERS", "openai,ollama")

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
REQUIRE_CONFIRMATION_DESTRUCTIVE: bool = os.getenv("REQUIRE_CONFIRMATION_DESTRUCTIVE", "true").lower() == "true"
MAX_RETRIES_PER_TASK: int = int(os.getenv("MAX_RETRIES_PER_TASK", "3"))
TASK_TIMEOUT_SECONDS: int = int(os.getenv("TASK_TIMEOUT_SECONDS", "300"))

# ---------------------------------------------------------------------------
# Automation
# ---------------------------------------------------------------------------
ALLOW_GUI_AUTOMATION: bool = os.getenv("ALLOW_GUI_AUTOMATION", "false").lower() == "true"
ALLOW_TERMINAL_COMMANDS: bool = os.getenv("ALLOW_TERMINAL_COMMANDS", "true").lower() == "true"

def ensure_dirs() -> None:
    """Create data and logs directories if they do not exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
