"""Permet l'execution via python -m ai_coordinator_gui."""

from __future__ import annotations

import sys

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
