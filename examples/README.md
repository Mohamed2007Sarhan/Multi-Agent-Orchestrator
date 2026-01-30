# Example Tasks

Run examples to see the Multi-Agent Orchestrator in action.

## Prerequisites

- Python 3.10+
- Dependencies installed: `pip install -r requirements.txt`
- At least one AI provider configured (see project README):
  - **OpenAI**: set `OPENAI_API_KEY`
  - **Ollama**: run Ollama locally and set `OLLAMA_MODEL` (e.g. llama3.2)

## Run Examples

From the project root:

```bash
# Example 1: Create a hello script via natural language (Orchestrator -> Coder -> Automation)
python -m examples.example_tasks

# Or set EXAMPLE number (1-4)
set EXAMPLE=2
python -m examples.example_tasks
```

- **Example 1**: Full flow – "Create a Python script that prints hello..."
- **Example 2**: Coder only – generate factorial function (no file write)
- **Example 3**: Automation only – create a file and run `dir`/`ls`
- **Example 4**: Full flow – create `greet.py` with date

## Multi-Stage Example

Demonstrates write → execute → verify → adjust with progress and screen awareness:

```bash
python -m examples.multi_stage_example
```

## Using the GUI

```bash
python main_gui.py
```

Type a natural language command in the prompt area; progress and AI responses appear in the progress area.

## Using the CLI

```bash
python main.py "Create a Python script that prints hello world"
python main.py --resume
```
