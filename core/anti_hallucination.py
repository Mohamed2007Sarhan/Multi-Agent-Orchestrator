"""
Anti-Hallucination Layer: validates and filters all AI outputs before execution.
Prevents unsafe or nonsensical actions by checking paths, commands, and structure.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.settings import PROJECT_ROOT
from config.whitelist import is_command_allowed, is_path_allowed
from core.logging_config import get_logger

logger = get_logger("anti_hallucination")

# Patterns that suggest hallucination or unsafe content
UNSAFE_PATTERNS = [
    r"\b(rm\s+-rf|format\s+c:|del\s+/s|shutdown|reboot)\b",
    r"(\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b)",  # raw IPs in commands
    r"<(script|iframe|object)\b",
    r"javascript:",
    r"eval\s*\(",
]

# Allowed file extensions for generated code (can be extended)
ALLOWED_EXTENSIONS = {".py", ".js", ".ts", ".json", ".txt", ".md", ".yaml", ".yml", ".html", ".css", ".sh", ".bat", ".ps1"}


def strip_markdown_code_blocks(raw: str) -> str:
    """Remove markdown code fences so we parse actual JSON/code only."""
    if not raw or not raw.strip():
        return ""
    text = raw.strip()
    for pattern in [r"```(?:\w+)?\s*\n", r"```\s*\n"]:
        text = re.sub(pattern, "", text)
    text = text.replace("```", "").strip()
    return text


def validate_no_unsafe_patterns(text: str) -> Tuple[bool, Optional[str]]:
    """Return (True, None) if no unsafe patterns; (False, reason) otherwise."""
    if not text:
        return True, None
    for pat in UNSAFE_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            return False, "Unsafe pattern detected in output"
    return True, None


def validate_file_spec(path: str, content: str) -> Tuple[bool, Optional[str]]:
    """Validate a single file path and content for safety."""
    ok, err = validate_no_unsafe_patterns(content)
    if not ok:
        return False, err
    try:
        p = Path(path)
        if not p.suffix and "." not in p.name:
            p = p.with_suffix(".txt")
        if p.suffix.lower() not in ALLOWED_EXTENSIONS:
            return False, f"Extension not allowed: {p.suffix}"
        resolved = (PROJECT_ROOT / p).resolve() if not p.is_absolute() else p.resolve()
        if not is_path_allowed(resolved):
            return False, f"Path not in whitelist: {resolved}"
        return True, None
    except Exception as e:
        return False, str(e)


def validate_task_spec(spec: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate a single task spec from AI decomposition."""
    if not isinstance(spec, dict):
        return False, "Task spec must be a dict"
    agent = spec.get("agent")
    if agent not in ("coder", "automation", "verifier", "orchestrator"):
        return False, f"Unknown agent: {agent}"
    desc = spec.get("description", "")
    if not desc or len(desc) > 2000:
        return False, "Description missing or too long"
    ok, err = validate_no_unsafe_patterns(desc)
    if not ok:
        return False, err
    return True, None


def validate_coder_output(parsed: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]], Optional[str]]:
    """
    Validate coder AI output. Returns (success, validated_files, error).
    Strips invalid files; returns only safe ones.
    """
    if not isinstance(parsed, dict):
        return False, [], "Output must be a JSON object"
    files = parsed.get("files")
    if not isinstance(files, list):
        return False, [], "Missing or invalid 'files' array"
    validated = []
    for f in files:
        if not isinstance(f, dict):
            continue
        path = f.get("path") or f.get("file_path")
        content = f.get("content", "")
        if not path:
            continue
        ok, err = validate_file_spec(str(path), str(content))
        if ok:
            validated.append({"path": str(path), "content": str(content)})
        else:
            logger.warning("anti_hallucination_rejected_file", path=path, reason=err)
    if not validated and files:
        return False, [], "No files passed validation"
    return True, validated, None


def validate_command_output(command: str) -> Tuple[bool, Optional[str]]:
    """Validate a command string for execution."""
    ok, err = validate_no_unsafe_patterns(command)
    if not ok:
        return False, err
    if not is_command_allowed(command):
        return False, "Command not in whitelist"
    return True, None


def parse_and_validate_json(raw: str, validator=None) -> Tuple[bool, Any, Optional[str]]:
    """
    Parse JSON from AI output and optionally validate.
    Returns (success, data_or_list, error).
    """
    text = strip_markdown_code_blocks(raw)
    ok, err = validate_no_unsafe_patterns(text)
    if not ok:
        return False, None, err
    try:
        # Find first [ or { for JSON
        start = min(
            (text.find(c) for c in "[{" if c in text),
            default=-1,
        )
        if start == -1:
            return False, None, "No JSON structure found"
        end = text.rfind("]") + 1 if "[" in text else text.rfind("}") + 1
        if end <= start:
            return False, None, "Invalid JSON bounds"
        data = json.loads(text[start:end])
    except json.JSONDecodeError as e:
        return False, None, str(e)
    if validator:
        ok, err = validator(data)
        if not ok:
            return False, None, err
    return True, data, None
