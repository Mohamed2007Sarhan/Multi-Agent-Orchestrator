"""
Structured logging for the orchestrator.
All actions are logged to file and console with timestamps and context.
"""

import logging
import sys
from pathlib import Path
from typing import Any, Dict

import structlog

from config.settings import LOGS_DIR, ensure_dirs


def setup_logging(log_level: str = "INFO") -> None:
    """Configure structlog and standard logging. Call once at startup."""
    ensure_dirs()
    level = getattr(logging, log_level.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    # File handler for persistent logs
    log_file = LOGS_DIR / "orchestrator.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    logging.getLogger().addHandler(file_handler)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer() if sys.stderr.isatty() else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Return a bound logger for a module."""
    return structlog.get_logger(name)


def log_action(
    action: str,
    agent: str,
    task_id: str,
    details: Dict[str, Any] | None = None,
    success: bool | None = None,
) -> None:
    """Convenience: log an agent action for audit trail."""
    logger = get_logger("audit")
    payload: Dict[str, Any] = {
        "action": action,
        "agent": agent,
        "task_id": task_id,
    }
    if details:
        payload["details"] = details
    if success is not None:
        payload["success"] = success
    logger.info("action", **payload)
