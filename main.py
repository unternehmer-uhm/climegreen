"""Backward-compatible launcher for the ClimeGreen console interface."""

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from climegreen.cli import run_console

if __name__ == "__main__":
    run_console()
