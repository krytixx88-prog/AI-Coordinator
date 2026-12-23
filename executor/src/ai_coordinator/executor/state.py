"""Persistance atomique de l'etat local pour eviter les tests redondants et gerer la reprise."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import tempfile
from typing import Any


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    """Ecrit un JSON de facon atomique dans le meme repertoire (sure sous Windows et POSIX)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(serialized)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


@dataclass
class ExecutorState:
    """Etat persiste entre deux executions de l'executeur."""

    last_tested_commit: str | None = None
    last_tested_fingerprint: str | None = None
    last_status: str | None = None
    last_report_path: str | None = None
    last_finished_at: str | None = None
    in_progress: dict[str, Any] | None = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "last_tested_commit": self.last_tested_commit,
            "last_tested_fingerprint": self.last_tested_fingerprint,
            "last_status": self.last_status,
            "last_report_path": self.last_report_path,
            "last_finished_at": self.last_finished_at,
            "in_progress": self.in_progress,
            "history": self.history,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecutorState:
        history = data.get("history")
        if not isinstance(history, list):
            history = []
        in_progress = data.get("in_progress")
        if not isinstance(in_progress, dict):
            in_progress = None
        return cls(
            last_tested_commit=(
                data.get("last_tested_commit")
                if isinstance(data.get("last_tested_commit"), str)
                else None
            ),
            last_tested_fingerprint=(
                data.get("last_tested_fingerprint")
                if isinstance(data.get("last_tested_fingerprint"), str)
                else None
            ),
            last_status=(
                data.get("last_status") if isinstance(data.get("last_status"), str) else None
            ),
            last_report_path=(
                data.get("last_report_path")
                if isinstance(data.get("last_report_path"), str)
                else None
            ),
            last_finished_at=(
                data.get("last_finished_at")
                if isinstance(data.get("last_finished_at"), str)
                else None
            ),
            in_progress=in_progress,
            history=[item for item in history if isinstance(item, dict)],
        )

    def already_tested(self, commit: str, fingerprint: str) -> bool:
        """Vrai uniquement si le meme commit et les memes commandes ont deja ete executes."""
        if self.in_progress is not None:
            return False
        if self.last_status not in {"passed", "failed"}:
            return False
        return (
            self.last_tested_commit == commit
            and self.last_tested_fingerprint == fingerprint
        )

    def append_history(self, entry: dict[str, Any], *, max_history: int = 50) -> None:
        self.history.append(entry)
        if len(self.history) > max_history:
            self.history = self.history[-max_history:]


class StateStore:
    """Gestionnaire lecture/ecriture du fichier state.json."""

    def __init__(self, state_path: Path) -> None:
        self.state_path = Path(state_path)

    def load(self) -> tuple[ExecutorState, str | None]:
        """Charge l'etat. Retourne (etat, avertissement eventuel si fichier corrompu)."""
        if not self.state_path.is_file():
            return ExecutorState(), None
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return (
                ExecutorState(),
                f"Etat precedent illisible ({self.state_path.name}): {exc}. Reinitialisation.",
            )
        if not isinstance(raw, dict):
            return ExecutorState(), f"Format invalide dans {self.state_path.name}. Reinitialisation."
        return ExecutorState.from_dict(raw), None

    def save(self, state: ExecutorState) -> None:
        atomic_write_json(self.state_path, state.to_dict())
