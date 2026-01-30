"""
Coder Agent: writes full programs for tasks, chooses language/framework,
produces modular, testable, and well-documented code.
Uses AI to generate code; output is intended for Automation Agent to write files.
"""

import json
from typing import Any, Dict, Optional

from core.memory import Task
from core.logging_config import get_logger
from core.anti_hallucination import validate_coder_output
from agents.base_agent import BaseAgent
from integrations.router import AIRouter


class CoderAgent(BaseAgent):
    """Generates code and file contents for given task descriptions."""

    def __init__(self, ai_router: Optional[AIRouter] = None):
        super().__init__()
        self._ai = ai_router or AIRouter()
        self._logger = get_logger("CoderAgent")

    @property
    def agent_type(self) -> str:
        return "coder"

    async def execute(self, task: Task, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self._log_start(task.id, {"description": task.description})
        context = context or {}
        try:
            # Build prompt for code generation
            user_content = self._build_prompt(task, context)
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are a senior software engineer. You produce modular, testable, and well-documented code. "
                        "Respond with a JSON object that has exactly these keys: "
                        '"language" (e.g. python, javascript), '
                        '"files" (list of objects with "path" and "content"), '
                        '"instructions" (short string for how to run or test). '
                        "Use only the keys specified; no markdown fences or extra text."
                    ),
                },
                {"role": "user", "content": user_content},
            ]
            raw = await self._ai.complete(messages, max_tokens=4096, temperature=0.2, agent_type="coder")
            parsed = self._parse_response(raw)
            if not parsed:
                self._log_end(task.id, False, {"error": "Failed to parse AI response"})
                return {"success": False, "output": {}, "error": "Failed to parse AI response", "raw": raw}
            # Anti-hallucination: validate and filter files
            ok, validated_files, err = validate_coder_output(parsed)
            if not ok:
                self._log_end(task.id, False, {"error": err})
                return {"success": False, "output": parsed, "error": err or "Validation failed", "files": validated_files}
            parsed["files"] = validated_files
            self._log_end(task.id, True, {"files_count": len(validated_files)})
            return {
                "success": True,
                "output": parsed,
                "files": validated_files,
                "language": parsed.get("language", "python"),
                "instructions": parsed.get("instructions", ""),
            }
        except Exception as e:
            self._logger.exception("CoderAgent execute failed")
            self._log_end(task.id, False, {"error": str(e)})
            return {"success": False, "output": {}, "error": str(e)}

    def _build_prompt(self, task: Task, context: Dict[str, Any]) -> str:
        parts = [f"Task: {task.description}"]
        if context.get("existing_files"):
            parts.append(f"Existing files / context: {context['existing_files']}")
        if context.get("constraints"):
            parts.append(f"Constraints: {context['constraints']}")
        parts.append("\nRespond with a single JSON object (language, files, instructions) only.")
        return "\n".join(parts)

    def _parse_response(self, raw: str) -> Optional[Dict[str, Any]]:
        """Extract JSON from AI response (strip markdown if present)."""
        if not raw or not raw.strip():
            return None
        text = raw.strip()
        # Remove optional markdown code block
        if "```json" in text:
            start = text.index("```json") + 6
            end = text.index("```", start) if "```" in text[start:] else len(text)
            text = text[start:end]
        elif "```" in text:
            start = text.index("```") + 3
            end = text.index("```", start) if "```" in text[start:] else len(text)
            text = text[start:end]
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None
