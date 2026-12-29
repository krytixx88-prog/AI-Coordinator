import os
"""Permet l'execution via python -m ai_coordinator_gui."""

from __future__ import annotations
import os
os.environ.setdefault('AI_COORDINATOR_LOCAL_FALLBACK', '1')


from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
