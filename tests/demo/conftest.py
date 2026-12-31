"""`demo` is an application, not an installed package: make it importable from the repository."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
