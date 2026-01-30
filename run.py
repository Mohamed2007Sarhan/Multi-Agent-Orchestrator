"""
Convenience entry point: python run.py "your command"
Delegates to main.py CLI.
"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# Import after path fix
from main import main

if __name__ == "__main__":
    main()
