# Multi-Agent AI Orchestrator

A **futuristic, production-quality** Python system that runs locally and coordinates multiple AI agents to execute natural language commands with full safety, logging, and transparency. Features a **floating GUI**, **screen awareness**, **anti-hallucination**, **discovery**, **error prediction**, **sandbox mode**, and **multi-AI** integration.

---

## Features

### Multi-Agent Orchestration
| Component | Description |
|-----------|-------------|
| **Orchestrator Agent** | Central brain: receives natural language, decomposes into tasks, assigns to specialized agents |
| **Coder Agent** | Writes full, production-quality programs in multiple languages; modular, testable, documented |
| **Automation Agent** | Safe GUI automation (mouse, keyboard, window focus), file ops, terminal/PowerShell execution |
| **Verifier Agent** | Monitors outcomes, validates correctness, retries failed steps safely |
| **Memory Layer** | Tracks ongoing tasks and state for persistence; optional context memory (read-only for AI) |
| **Anti-Hallucination Layer** | Validates and filters all AI outputs (paths, commands, structure) before execution |
| **Discovery Layer** | When AI hits unknown requirements, searches online or locally and integrates safely |
| **Error Predictor** | Reviews plan before execution, predicts risks, suggests alternatives and reordering |

### Screen Awareness & Interaction
- On startup: detect screen dimensions, resolution, and active windows
- AI can receive **screen context** (text summary of windows) for UI-aware tasks
- Optional screenshot capture for vision APIs
- Multi-stage execution: plan → execute → verify → adjust

### User Interface
- **Sleek, transparent, floating GUI** window (dark/light theme, adjustable transparency)
- **Prompt input area** for natural language commands
- **Submit button** sends command to the Orchestrator
- **Progress tracker**: current task, stage, active agent, AI responses, animated progress bar
- Optional notifications for completed tasks

### Multi-AI Integration
- Supports **at least two AI models** (local and/or cloud)
- Each provider has its own API key and configuration; **task specialization** (e.g. coder → OpenAI, automation → Ollama)
- **Dynamic switching** by task type via `AI_PROVIDER_CODER`, `AI_PROVIDER_ORCHESTRATOR`, etc.
- Agents coordinate to optimize execution and avoid conflicts

### Advanced / “Wow” Features
- **Dynamic GUI feedback**: live updates, progress bar, colored status indicators
- **Error prediction & recovery**: AI predicts failures and suggests alternatives before running
- **Safe automation sandbox**: risky actions can be tested (log-only) before real execution
- **Modular expansion**: easy to add new agents, AI models, or automation capabilities
- **Script generation on the fly**: AI generates helper scripts and configs as needed
- **Self-optimizing workflow**: AI can reorder tasks and adapt execution dynamically

---

## Project Structure

```
ass/
├── config/
│   ├── settings.py
│   ├── whitelist.py
│   ├── ai_models.example.yaml    # Sample multi-AI config
│   └── ai_models.example.json
├── core/
│   ├── memory.py
│   ├── persistence.py
│   ├── security.py
│   ├── logging_config.py
│   ├── anti_hallucination.py     # Validate AI outputs
│   ├── discovery.py              # Web/local search for unknown requirements
│   ├── screen_awareness.py        # Screen size, windows, screenshot
│   └── context_memory.py         # Optional read-only context for AI
├── integrations/
│   ├── base.py
│   ├── openai_provider.py
│   ├── ollama_provider.py
│   ├── anthropic_provider.py
│   └── router.py                 # Multi-AI router + task specialization
├── agents/
│   ├── base_agent.py
│   ├── orchestrator_agent.py
│   ├── coder_agent.py
│   ├── automation_agent.py
│   ├── verifier_agent.py
│   └── error_predictor.py        # Risk review before execution
├── gui/
│   └── app.py                    # Floating window + progress tracker
├── examples/
│   ├── example_tasks.py
│   ├── multi_stage_example.py    # Write program + execute + track + handle errors
│   └── README.md
├── data/                         # State DB, JSON (created at runtime)
├── logs/                         # orchestrator.log (created at runtime)
├── main.py                       # CLI entry
├── main_gui.py                   # Launch floating GUI
├── run.py
├── requirements.txt
└── README.md
```

---

## Installation

### 1. Python 3.10+

```bash
cd ass
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/macOS
```

### 2. Dependencies

```bash
pip install -r requirements.txt
```

Optional for GUI automation: `pyautogui`, `pygetwindow`, `pyperclip` (included in requirements).

### 3. Configuration

Copy `.env.example` to `.env` and set at least one AI provider (for multi-AI use two or more):

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
AI_PROVIDERS=openai,ollama
# Task specialization (optional):
AI_PROVIDER_CODER=openai
AI_PROVIDER_ORCHESTRATOR=ollama
```

Sample multi-AI configs: `config/ai_models.example.yaml` and `config/ai_models.example.json`.

---

## Usage

### Floating GUI (recommended)

```bash
python main_gui.py
```

- Type your command in the prompt area (e.g. *Create a Python script that prints hello and the date*).
- Click **Submit**. Progress shows current stage, agent, and task count.
- Toggle **Dark / Light** theme as needed.

### CLI

```bash
python main.py "Create a Python script named hello.py that prints Hello World"
python main.py --resume
```

### Examples

```bash
# Example 1: Full flow (create hello script)
python -m examples.example_tasks

# Example 2: Coder only (generate code, no file write)
set EXAMPLE=2
python -m examples.example_tasks

# Example 3: Automation only (file + terminal)
set EXAMPLE=3
python -m examples.example_tasks

# Multi-stage: write program, execute, track progress, handle errors
python -m examples.multi_stage_example
```

### Sandbox mode

When calling the orchestrator programmatically, pass `sandbox=True` to log automation actions without executing them (file writes, terminal, GUI become no-ops with `[SANDBOX]` in output).

---

## Security & Safety

- **Whitelists**: Only allowed commands and paths (see `config/whitelist.py`) are permitted.
- **Logging**: All actions are logged to `logs/orchestrator.log`.
- **Destructive actions**: Configurable confirmation (`REQUIRE_CONFIRMATION_DESTRUCTIVE`); default callback can be replaced.
- **Anti-hallucination**: File paths, commands, and task specs are validated before execution.
- **Sandbox**: Test risky flows without writing files or running commands.

---

## Multi-AI and Task Specialization

- **AIRouter** uses `AI_PROVIDERS` (e.g. `openai,ollama`) and round-robins by default.
- Set `AI_PROVIDER_CODER=openai`, `AI_PROVIDER_ORCHESTRATOR=ollama`, etc., to pin agents to specific models.
- Each provider has its own API key and model in `.env` or in the sample YAML/JSON configs.

---

## Persistence and Resume

- State is saved to `data/orchestrator_state.json` (and optional SQLite) after each step.
- Use `python main.py --resume` to reload and re-run the last command.

---

## License and Extensibility

This is production-style, modular code. You can add new agents, new AI providers (implement `BaseAIProvider`), and new automation capabilities by extending the existing modules. Adjust whitelists and confirmation behavior to match your environment and policies.
