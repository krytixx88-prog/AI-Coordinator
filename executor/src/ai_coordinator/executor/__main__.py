"""Point d'entree pour ``python -m ai_coordinator.executor``."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
