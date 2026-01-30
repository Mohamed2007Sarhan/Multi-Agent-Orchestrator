"""
Floating GUI: sleek, transparent window with prompt input, submit, and progress tracker.
Supports dark/light theme, adjustable transparency, and live updates.
"""

import asyncio
import queue
import threading
import tkinter as tk
from tkinter import font as tkfont
from tkinter import scrolledtext, ttk
from typing import Any, Callable, Dict, Optional

from core.logging_config import get_logger
from core.screen_awareness import get_screen_info

logger = get_logger("gui")

# Theme colors (futuristic dark default)
THEMES = {
    "dark": {
        "bg": "#0d1117",
        "fg": "#e6edf3",
        "accent": "#58a6ff",
        "success": "#3fb950",
        "warning": "#d29922",
        "error": "#f85149",
        "input_bg": "#161b22",
        "border": "#30363d",
    },
    "light": {
        "bg": "#ffffff",
        "fg": "#1f2328",
        "accent": "#0969da",
        "success": "#1a7f37",
        "warning": "#9a6700",
        "error": "#cf222e",
        "input_bg": "#f6f8fa",
        "border": "#d0d7de",
    },
}


class ProgressQueue:
    """Thread-safe queue for progress updates from async orchestrator to GUI."""

    def __init__(self):
        self._queue: queue.Queue = queue.Queue()

    def put(self, event: str, data: Optional[Dict[str, Any]] = None) -> None:
        self._queue.put((event, data or {}))

    def get_nowait(self) -> Optional[tuple]:
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            return None


def _run_async(coro):
    """Run coroutine in a new event loop (for background thread)."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class OrchestratorGUI:
    """
    Sleek floating window: prompt input, submit, progress area with live updates,
    theme toggle, and optional transparency.
    """

    def __init__(
        self,
        on_submit: Callable[[str], Any],
        title: str = "Multi-Agent Orchestrator",
        width: int = 520,
        height: int = 480,
        alpha: float = 0.96,
        theme: str = "dark",
    ):
        self._on_submit = on_submit
        self._title = title
        self._width = width
        self._height = height
        self._alpha = max(0.5, min(1.0, alpha))
        self._theme_name = theme
        self._theme = THEMES.get(theme, THEMES["dark"])
        self._progress_queue = ProgressQueue()
        self._root: Optional[tk.Tk] = None
        self._running = True
        self._current_stage = ""
        self._current_agent = ""
        self._total_tasks = 0
        self._completed_tasks = 0

    def _create_window(self) -> tk.Tk:
        root = tk.Tk()
        root.title(self._title)
        root.geometry(f"{self._width}x{self._height}")
        root.configure(bg=self._theme["bg"])
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", self._alpha)
        except Exception:
            pass
        # Center on screen
        info = get_screen_info()
        x = (info.get("width", 1920) - self._width) // 2
        y = (info.get("height", 1080) - self._height) // 2
        root.geometry(f"+{x}+{y}")
        return root

    def _create_widgets(self, parent: tk.Widget) -> None:
        t = self._theme
        # Header
        header = tk.Frame(parent, bg=t["bg"], pady=8)
        header.pack(fill=tk.X)
        title_font = tkfont.Font(family="Segoe UI", size=14, weight="bold")
        tk.Label(header, text=self._title, font=title_font, fg=t["accent"], bg=t["bg"]).pack()

        # Prompt area
        prompt_frame = tk.LabelFrame(parent, text=" Command ", fg=t["accent"], bg=t["bg"], font=(None, 10))
        prompt_frame.pack(fill=tk.X, padx=10, pady=6)
        self._prompt_text = tk.Text(prompt_frame, height=3, wrap=tk.WORD, bg=t["input_bg"], fg=t["fg"], insertbackground=t["fg"], relief=tk.FLAT, padx=8, pady=6, font=(None, 10))
        self._prompt_text.pack(fill=tk.X, padx=6, pady=6)
        self._prompt_text.insert("1.0", "e.g. Create a Python script that prints hello and the current date")
        self._prompt_text.config(fg="#6e7681")

        def on_focus_in(_):
            if "e.g." in self._prompt_text.get("1.0", "end"):
                self._prompt_text.delete("1.0", "end")
                self._prompt_text.config(fg=t["fg"])

        def on_focus_out(_):
            if not self._prompt_text.get("1.0", "end").strip():
                self._prompt_text.insert("1.0", "e.g. Create a Python script that prints hello and the current date")
                self._prompt_text.config(fg="#6e7681")

        self._prompt_text.bind("<FocusIn>", on_focus_in)
        self._prompt_text.bind("<FocusOut>", on_focus_out)

        # Submit and theme
        btn_frame = tk.Frame(parent, bg=t["bg"])
        btn_frame.pack(fill=tk.X, padx=10, pady=4)
        self._submit_btn = tk.Button(btn_frame, text=" Submit ", command=self._on_submit_click, bg=t["accent"], fg=t["bg"], relief=tk.FLAT, padx=16, pady=4, font=(None, 10), cursor="hand2")
        self._submit_btn.pack(side=tk.LEFT, padx=(0, 8))
        self._theme_btn = tk.Button(btn_frame, text=" Dark / Light ", command=self._toggle_theme, bg=t["border"], fg=t["fg"], relief=tk.FLAT, padx=8, pady=4, font=(None, 9), cursor="hand2")
        self._theme_btn.pack(side=tk.LEFT)

        # Progress area
        progress_frame = tk.LabelFrame(parent, text=" Progress ", fg=t["accent"], bg=t["bg"], font=(None, 10))
        progress_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        # Status line
        self._status_var = tk.StringVar(value="Idle")
        tk.Label(progress_frame, textvariable=self._status_var, fg=t["fg"], bg=t["bg"], font=(None, 9)).pack(anchor=tk.W)
        # Progress bar
        self._progress_var = tk.DoubleVar(value=0.0)
        self._progress_bar = ttk.Progressbar(progress_frame, variable=self._progress_var, maximum=100, mode="determinate")
        self._progress_bar.pack(fill=tk.X, padx=6, pady=4)
        # Log / AI responses
        self._log_text = scrolledtext.ScrolledText(progress_frame, height=12, wrap=tk.WORD, bg=t["input_bg"], fg=t["fg"], insertbackground=t["fg"], relief=tk.FLAT, font=("Consolas", 9))
        self._log_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self._log_text.config(state=tk.DISABLED)

    def _on_submit_click(self) -> None:
        text = self._prompt_text.get("1.0", "end").strip()
        if "e.g." in text or not text:
            return
        self._submit_btn.config(state=tk.DISABLED, text="Running...")
        self._append_log("Command: " + text[:200] + ("..." if len(text) > 200 else ""), "accent")
        self._progress_var.set(0)
        self._status_var.set("Starting...")
        self._root.update()
        # Run submit in thread so GUI stays responsive
        def run():
            try:
                result = _run_async(self._on_submit(text))
                self._root.after(0, lambda: self._on_done(result))
            except Exception as e:
                self._root.after(0, lambda: self._on_done({"success": False, "error": str(e)}))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, result: Any) -> None:
        if not isinstance(result, dict):
            result = {"success": False, "error": str(result)}
        self._submit_btn.config(state=tk.NORMAL, text=" Submit ")
        self._progress_var.set(100)
        if result.get("success"):
            self._status_var.set("Completed")
            self._append_log("Result: " + str(result), "success")
        else:
            self._status_var.set("Failed")
            self._append_log("Error: " + result.get("error", str(result)), "error")

    def _append_log(self, line: str, tag: str = "normal") -> None:
        if not self._log_text:
            return
        self._log_text.config(state=tk.NORMAL)
        self._log_text.insert(tk.END, line + "\n", tag)
        self._log_text.see(tk.END)
        self._log_text.config(state=tk.DISABLED)

    def _toggle_theme(self) -> None:
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        self._theme = THEMES[self._theme_name]
        self._apply_theme()

    def _apply_theme(self) -> None:
        t = self._theme
        if self._root:
            self._root.configure(bg=t["bg"])
        for w in (self._theme_btn,):
            try:
                w.config(bg=t["border"], fg=t["fg"])
            except Exception:
                pass
        try:
            self._submit_btn.config(bg=t["accent"], fg=t["bg"])
        except Exception:
            pass

    def emit_progress(self, event: str, data: Optional[Dict[str, Any]] = None) -> None:
        """Call from orchestrator to push progress updates (thread-safe)."""
        self._progress_queue.put(event, data)

    def _poll_progress(self) -> None:
        if not self._running or not self._root:
            return
        item = self._progress_queue.get_nowait()
        if item:
            event, data = item
            self._root.after(0, lambda e=event, d=data: self._handle_progress(e, d))
        self._root.after(200, self._poll_progress)

    def _handle_progress(self, event: str, data: Dict[str, Any]) -> None:
        if event == "stage":
            self._current_stage = data.get("stage", "")
            self._status_var.set(self._current_stage)
        elif event == "agent":
            self._current_agent = data.get("agent", "")
            self._status_var.set(f"{self._current_agent}: {self._current_stage}")
            self._append_log(f"[{self._current_agent}] {self._current_stage}", "accent")
        elif event == "task_progress":
            total = data.get("total", 1)
            done = data.get("completed", 0)
            self._progress_var.set(100.0 * done / total if total else 0)
            self._status_var.set(f"Task {done}/{total}")
        elif event == "ai_response":
            self._append_log(data.get("text", "")[:500], "normal")
        elif event == "error":
            self._append_log("Error: " + data.get("message", ""), "error")

    def run(self) -> None:
        """Start the GUI main loop."""
        self._root = self._create_window()
        self._create_widgets(self._root)
        # Tags for colored log
        t = self._theme
        self._log_text.tag_configure("normal", foreground=t["fg"])
        self._log_text.tag_configure("accent", foreground=t["accent"])
        self._log_text.tag_configure("success", foreground=t["success"])
        self._log_text.tag_configure("error", foreground=t["error"])
        self._log_text.tag_configure("warning", foreground=t["warning"])
        # Poll progress
        def poll():
            if self._running and self._root:
                self._poll_progress()
                self._root.after(200, poll)

        self._root.after(200, poll)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._root.mainloop()

    def _on_close(self) -> None:
        self._running = False
        if self._root:
            self._root.destroy()


def run_gui(on_submit: Callable[[str], Any], **kwargs) -> None:
    """Launch the floating orchestrator GUI. on_submit is async (str -> result dict)."""
    app = OrchestratorGUI(on_submit=on_submit, **kwargs)
    app.run()
