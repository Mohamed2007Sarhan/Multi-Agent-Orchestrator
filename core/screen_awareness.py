"""
Screen Awareness: detect screen dimensions, resolution, active windows,
and provide screenshot capture for AI "vision" (optional analysis).
"""

import base64
import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.settings import DATA_DIR, ensure_dirs
from core.logging_config import get_logger

logger = get_logger("screen_awareness")

# Optional dependencies
try:
    import pyautogui
    HAS_PYAUTOGUI = True
except ImportError:
    HAS_PYAUTOGUI = False

try:
    import pygetwindow as gw
    HAS_PYGETWINDOW = True
except ImportError:
    HAS_PYGETWINDOW = False


def get_screen_info() -> Dict[str, Any]:
    """
    On startup: detect screen dimensions and resolution.
    Returns dict with width, height, scale (if available).
    """
    ensure_dirs()
    info: Dict[str, Any] = {"width": 1920, "height": 1080, "scale": 1.0, "available": False}
    if HAS_PYAUTOGUI:
        try:
            w, h = pyautogui.size()
            info["width"] = w
            info["height"] = h
            info["available"] = True
        except Exception as e:
            logger.warning("screen_size_error", error=str(e))
    return info


def get_active_windows() -> List[Dict[str, Any]]:
    """Return list of active windows: title, position, size."""
    windows: List[Dict[str, Any]] = []
    if not HAS_PYGETWINDOW:
        return windows
    try:
        for win in gw.getAllWindows():
            if win.visible and win.title:
                windows.append({
                    "title": win.title[:200],
                    "left": getattr(win, "left", 0) or 0,
                    "top": getattr(win, "top", 0) or 0,
                    "width": getattr(win, "width", 0) or 0,
                    "height": getattr(win, "height", 0) or 0,
                })
    except Exception as e:
        logger.warning("active_windows_error", error=str(e))
    return windows


def capture_screenshot(
    region: Optional[Tuple[int, int, int, int]] = None,
    save_path: Optional[Path] = None,
    return_base64: bool = False,
) -> Optional[Any]:
    """
    Capture screen or region. Returns image path or base64 string for AI vision.
    region: (left, top, width, height) or None for full screen.
    """
    if not HAS_PYAUTOGUI:
        return None
    try:
        if region:
            img = pyautogui.screenshot(region=region)
        else:
            img = pyautogui.screenshot()
        if save_path:
            ensure_dirs()
            path = Path(save_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(path))
        if return_base64:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return base64.b64encode(buf.getvalue()).decode("ascii")
        return None
    except Exception as e:
        logger.warning("screenshot_error", error=str(e))
        return None


def get_screen_context_for_ai() -> str:
    """
    Build a text summary of screen state for AI (no image required).
    Use this when vision API is not available.
    """
    info = get_screen_info()
    windows = get_active_windows()
    lines = [
        f"Screen: {info['width']}x{info['height']}",
        f"Active windows ({len(windows)}):",
    ]
    for w in windows[:15]:
        lines.append(f"  - {w['title']}: pos=({w['left']},{w['top']}) size={w['width']}x{w['height']}")
    return "\n".join(lines)
