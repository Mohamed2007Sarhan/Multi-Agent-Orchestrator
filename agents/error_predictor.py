"""
Error Prediction & Recovery: AI reviews the execution plan before running,
predicts possible failures, and suggests alternative approaches.
"""

from typing import Any, Dict, List, Optional

from core.logging_config import get_logger
from integrations.router import AIRouter

logger = get_logger("error_predictor")


class ErrorPredictor:
    """
    Reviews task plan and suggests risks and alternatives.
    Used before execution to reduce failures.
    """

    def __init__(self, ai_router: Optional[AIRouter] = None):
        self._ai = ai_router or AIRouter()

    async def review_plan(
        self,
        raw_command: str,
        tasks_spec: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Ask AI to review the plan and return:
        - risks: list of potential failure points
        - alternatives: suggested alternative approaches
        - reorder: optional suggested task order (indices)
        - proceed: whether to proceed as-is
        """
        if not tasks_spec:
            return {"proceed": False, "risks": [], "alternatives": [], "reorder": None}
        tasks_desc = "\n".join(f"  {i+1}. [{s.get('agent','')}] {s.get('description','')[:100]}" for i, s in enumerate(tasks_spec))
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a risk analyst. Review the following execution plan. "
                    "Output a JSON object with: "
                    '"risks" (list of short strings: potential failure points), '
                    '"alternatives" (list of short strings: alternative approaches if something fails), '
                    '"reorder" (null or list of task indices 0-based if reordering helps), '
                    '"proceed" (true/false: whether to proceed with the plan as-is). '
                    "Be concise. Output only the JSON object, no markdown."
                ),
            },
            {"role": "user", "content": f"Command: {raw_command}\n\nTasks:\n{tasks_desc}"},
        ]
        try:
            raw = await self._ai.complete(messages, max_tokens=512, temperature=0.1)
            import json
            text = raw.strip()
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(text[start:end])
                return {
                    "proceed": data.get("proceed", True),
                    "risks": data.get("risks", []) or [],
                    "alternatives": data.get("alternatives", []) or [],
                    "reorder": data.get("reorder"),
                }
        except Exception as e:
            logger.warning("error_predictor_failed", error=str(e))
        return {"proceed": True, "risks": [], "alternatives": [], "reorder": None}
